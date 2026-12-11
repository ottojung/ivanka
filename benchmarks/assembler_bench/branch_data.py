"""Lossless atomic benchmark snapshot on the dedicated benchmark-data branch.

Only this module writes that branch. Source commits and benchmark worktrees
remain independent. Each update is a signed root commit with a single gzip
bundle; an exact-ref lease protects competing writers.

Transport staging: the v1 frame stores every asset literally. The v2 frame
keeps the same logical assets but may store the combined run's sample list as
references to the physical/synthetic source rows, which remain the sole
stored copies. A combined row is exactly its source row with the cohort
prefix (R-/S-) on the alias and the family defaulted to physical. Readers
expand references back to the canonical bytes and verify the logical digest;
old readers reject the unknown schema and a newer stage fails closed.
An unknown schema, stage or encoding raises UnsupportedSnapshot (a
ValueError) so a long-running consumer can distinguish retryable version
skew from corruption without weakening the fail-closed default.
"""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import run_storage

REF = "refs/heads/benchmark-data"
REMOTE = "git@github.com:ottojung/ivanka.git"
FILENAME = "snapshot.gz"
SCHEMA = "ivanka.assembler-bench.branch-snapshot.v1"
SCHEMA_V2 = "ivanka.assembler-bench.branch-snapshot.v2"
TRANSPORT_STAGE = 1
COMBINED_ENCODING = "combined-samples-reference-v1"
SIGNER = "08AF2726387BD4A4C87DF1821BEDDF96D7B1BA2B"
MAX_COMPRESSED = 90 * 1024 * 1024
MAX_DECODED = 512 * 1024 * 1024
ASSETS = (
    "runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json",
)


class UnsupportedSnapshot(ValueError):
    """A valid frame that needs a newer transport reader than this checkout.

    Long-running consumers treat this as retryable version skew, not as
    corruption: the publisher may legitimately be ahead of them. It remains
    a ``ValueError`` so old callers still fail closed.
    """


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def canonical(document):
    """The exact compact encoding of the public run report."""
    return (json.dumps(document, sort_keys=True, separators=(",", ":"))
            + "\n").encode()


def source_rows(runs, *, fail):
    """Map prefixed aliases to the one literal physical/synthetic source row."""
    source = {}
    for run in runs:
        if not isinstance(run, dict):
            raise fail("invalid transported run")
        cohort = run.get("cohort")
        if cohort not in ("real", "synthetic"):
            continue
        prefix = "R-" if cohort == "real" else "S-"
        samples = run.get("samples")
        if not isinstance(samples, list):
            raise fail("invalid transported source samples")
        for sample in samples:
            if not isinstance(sample, dict) or not isinstance(sample.get("alias"), str):
                raise fail("invalid transported source sample")
            alias = prefix + sample["alias"]
            if alias in source:
                raise fail("duplicate transported source alias")
            source[alias] = sample
    return source


def expand_runs(document):
    """Rebuild combined sample rows from their source rows in place."""
    def fail(message):
        return ValueError(message)

    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        raise fail("invalid transported runs")
    runs = document["runs"]
    source = source_rows(runs, fail=fail)
    for run in runs:
        if not isinstance(run, dict) or run.get("cohort") != "combined":
            continue
        samples = run.get("samples")
        if not isinstance(samples, list):
            raise fail("invalid transported combined samples")
        expanded = []
        for item in samples:
            if isinstance(item, str):
                origin = source.get(item)
                if origin is None:
                    raise fail("unknown combined sample reference")
                expanded.append({**origin, "alias": item,
                                 "family": origin.get("family", "physical")})
            elif isinstance(item, dict):
                # A literal row is retained when it is not exactly derivable.
                expanded.append(item)
            else:
                raise fail("invalid combined sample entry")
        run["samples"] = expanded
    return document


def encode_runs(value, document):
    """Return a deduplicated runs payload with byte-identical expansion.

    None means the frame must stay literal (v1): the original bytes are not
    canonical, a combined row is not exactly derivable, or the order is not
    the documented lexicographic one.
    """
    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        return None
    runs = document["runs"]
    try:
        source = source_rows(runs, fail=ValueError)
    except ValueError:
        return None
    changed = False
    for run in runs:
        if run.get("cohort") != "combined":
            continue
        samples = run.get("samples")
        if not isinstance(samples, list):
            return None
        aliases = [sample.get("alias") if isinstance(sample, dict) else None
                   for sample in samples]
        if (any(not isinstance(alias, str) for alias in aliases)
                or aliases != sorted(aliases) or len(set(aliases)) != len(aliases)):
            continue
        refs = []
        for sample, alias in zip(samples, aliases):
            origin = source.get(alias)
            if origin is None or {**origin, "alias": alias,
                                  "family": origin.get("family", "physical")} != sample:
                break
            refs.append(alias)
        else:
            run["samples"] = refs
            changed = True
    if not changed:
        return None
    transport = canonical(document)
    # Expanding the same document in place proves the exact inverse: the
    # final canonical bytes must equal the original payload.
    if canonical(expand_runs(document)) != value:
        return None
    return transport


def _validate_assets(files, *, retain_runs=False):
    if set(files) != set(ASSETS):
        raise ValueError("incomplete public assets")
    entries = {}
    runs = None
    for name in ASSETS:
        value = files[name]
        if not isinstance(value, bytes) or not value:
            raise ValueError("invalid asset bytes: " + name)
        parsed = json.loads(value.decode("utf-8"))
        if retain_runs and name == "runs.json":
            runs = parsed
        del parsed
        entries[name] = {"bytes": len(value), "sha256": digest(value)}
    return entries, runs


def pack(files, *, stage=0):
    """Build one deterministic gzip frame.

    stage 0 is the literal v1 transport. stage 1 stores combined samples as
    references when exact expansion is proven; otherwise it safely falls back
    to the literal v1 form.
    """
    if stage not in (0, TRANSPORT_STAGE):
        raise ValueError("unsupported transport stage")
    entries, document = _validate_assets(files, retain_runs=stage == TRANSPORT_STAGE)
    payloads, transport = files, None
    if stage == TRANSPORT_STAGE:
        transport = encode_runs(files["runs.json"], document)
        del document
        if transport is not None:
            if any(entry["bytes"] > MAX_DECODED for entry in entries.values()):
                raise ValueError("benchmark snapshot exceeds logical asset limit")
            entries["runs.json"].update(
                {"transport_bytes": len(transport),
                 "transport_sha256": digest(transport),
                 "encoding": COMBINED_ENCODING})
            payloads = {name: transport if name == "runs.json" else files[name]
                        for name in ASSETS}
    header_document = ({"schema": SCHEMA, "assets": entries} if transport is None else
                       {"schema": SCHEMA_V2, "stage": TRANSPORT_STAGE,
                        "assets": entries})
    header = json.dumps(header_document, separators=(",", ":")).encode() + b"\n"
    if len(header) + sum(len(payloads[name]) for name in ASSETS) > MAX_DECODED:
        raise ValueError("benchmark snapshot exceeds decoded limit")
    # Compress the already validated assets in order without allocating a
    # second copy of the entire logical snapshot.
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", compresslevel=4, mtime=0) as stream:
        stream.write(header)
        for name in ASSETS:
            stream.write(payloads[name])
    frame = output.getvalue()
    if len(frame) > MAX_COMPRESSED:
        raise ValueError("snapshot exceeds GitHub raw file size budget")
    return frame


def _read(stream, count, remaining, name):
    if type(count) is not int or count <= 0:
        raise ValueError("invalid asset length: " + name)
    if count > remaining:
        raise ValueError("invalid decoded snapshot size")
    value = stream.read(count)
    if len(value) != count:
        raise ValueError("invalid asset length: " + name)
    return value


def _finish(stream, remaining):
    if stream.read(1):
        if not remaining:
            raise ValueError("invalid decoded snapshot size")
        raise ValueError("unexpected trailing snapshot bytes")


def _unpack_v1(stream, document, header_bytes, inspect_runs, retain_assets):
    entries = document["assets"]
    if document.get("schema") != SCHEMA or set(entries) != set(ASSETS):
        raise ValueError("invalid snapshot schema or assets")
    result = {}
    remaining = MAX_DECODED - header_bytes
    for name in ASSETS:
        entry = entries[name]
        count = entry["bytes"]
        value = _read(stream, count, remaining, name)
        if digest(value) != entry["sha256"]:
            raise ValueError("asset digest mismatch: " + name)
        parsed = json.loads(value.decode("utf-8"))
        if name == "runs.json" and inspect_runs is not None:
            inspect_runs(parsed)
        del parsed
        if retain_assets:
            result[name] = value
        del value
        remaining -= count
    _finish(stream, remaining)
    return result


def _unpack_v2(stream, document, header_bytes, inspect_runs, retain_assets):
    stage = document.get("stage")
    if type(stage) is not int:
        raise ValueError("invalid snapshot transport stage")
    if stage != TRANSPORT_STAGE:
        raise UnsupportedSnapshot("unsupported snapshot transport stage")
    entries = document.get("assets")
    if not isinstance(entries, dict) or set(entries) != set(ASSETS):
        raise ValueError("invalid snapshot schema or assets")
    # The decoded budget bounds the transported bytes, exactly as it bounds
    # the literal v1 frame. The reconstructed logical asset is bounded
    # separately by its own length and digest below.
    result = {}
    remaining = MAX_DECODED - header_bytes
    for name in ASSETS:
        entry = entries[name]
        if not isinstance(entry, dict):
            raise ValueError("invalid asset entry: " + name)
        logical = entry.get("bytes")
        if type(logical) is not int or logical <= 0 or logical > MAX_DECODED:
            raise ValueError("invalid asset length: " + name)
        if name == "runs.json":
            encoding = entry.get("encoding")
            if not isinstance(encoding, str):
                raise ValueError("invalid snapshot transport encoding")
            if encoding != COMBINED_ENCODING:
                raise UnsupportedSnapshot("unsupported snapshot transport encoding")
            stored = entry.get("transport_bytes")
            value = _read(stream, stored, remaining, name)
            if digest(value) != entry.get("transport_sha256"):
                raise ValueError("asset digest mismatch: " + name)
            parsed = expand_runs(json.loads(value.decode("utf-8")))
            value = canonical(parsed)
            if len(value) != logical or digest(value) != entry.get("sha256"):
                raise ValueError("asset digest mismatch: " + name)
            if inspect_runs is not None:
                inspect_runs(parsed)
            del parsed
            remaining -= stored
        else:
            value = _read(stream, logical, remaining, name)
            if digest(value) != entry.get("sha256"):
                raise ValueError("asset digest mismatch: " + name)
            json.loads(value.decode("utf-8"))
            remaining -= logical
        if retain_assets:
            result[name] = value
        del value
    _finish(stream, remaining)
    return result


def _unpack(frame, *, inspect_runs, retain_assets):
    if not 0 < len(frame) <= MAX_COMPRESSED:
        raise ValueError("invalid compressed snapshot size")
    # Validate and retain one asset at a time, rather than copying the whole
    # decoded snapshot into a second body buffer before parsing its assets.
    with gzip.GzipFile(fileobj=io.BytesIO(frame)) as stream:
        line = stream.readline(min(16385, MAX_DECODED + 1))
        if len(line) > MAX_DECODED:
            raise ValueError("invalid decoded snapshot size")
        if not line.endswith(b"\n"):
            raise ValueError("invalid snapshot header")
        document = json.loads(line[:-1])
        if not isinstance(document, dict):
            raise ValueError("invalid snapshot header")
        schema = document.get("schema")
        if schema == SCHEMA:
            assets = _unpack_v1(stream, document, len(line), inspect_runs, retain_assets)
        elif schema == SCHEMA_V2:
            assets = _unpack_v2(stream, document, len(line), inspect_runs, retain_assets)
        elif not isinstance(schema, str):
            raise ValueError("invalid snapshot schema")
        else:
            raise UnsupportedSnapshot("unsupported snapshot schema")
        # These lengths and digests have been checked against every logical
        # asset, including expanded v2 runs and the end of the frame.
        identity = tuple((name, document["assets"][name]["bytes"],
                          document["assets"][name]["sha256"]) for name in ASSETS)
        return assets, identity


def unpack(frame, *, inspect_runs=None):
    """Validate assets and optionally inspect the already parsed run report.

    The callback is read-only; its observations are not a verified snapshot
    until the complete frame has been validated and read back.
    """
    return _unpack(frame, inspect_runs=inspect_runs, retain_assets=True)[0]


def verified_asset_identity(frame, *, inspect_runs=None):
    """Validate the complete frame without retaining its decoded assets."""
    return _unpack(frame, inspect_runs=inspect_runs, retain_assets=False)[1]


def unpack_report(frame):
    """Return the parsed run report after validating every asset in the frame.

    For read-only consumers: v2 combined rows can share nested values with
    their source rows. Do not mutate the report. Avoid retaining decoded asset
    bytes or parsing runs.json a second time. No result escapes a failed frame.
    """
    report = []
    _unpack(frame, inspect_runs=report.append, retain_assets=False)
    return report[0]


def prepare(site, *, stage=0):
    from .site_build import validate_public_site
    from .public_vocabulary import scan_tree
    site = Path(site)
    validate_public_site(site)
    if scan_tree(site):
        raise ValueError("public vocabulary validation failed")
    files = {"runs.json": run_storage.read_bytes(site)}
    for name in ASSETS[1:]:
        path = site / "data" / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("unsafe public asset path")
        files[name] = path.read_bytes()
    return pack(files, stage=stage)


def restore(frame, site):
    files = unpack(frame)
    data = Path(site) / "data"
    data.mkdir(exist_ok=False)
    for name, value in files.items():
        if name == "runs.json":
            (data / "runs.json.gz").write_bytes(gzip.compress(value, compresslevel=4, mtime=0))
        else:
            (data / name).write_bytes(value)


def verify_commit(directory, sha, git):
    """Validate an exact signed parentless snapshot without changing refs."""
    p = subprocess.run(["git", "-C", str(directory), "verify-commit", "--raw", sha],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    if not any(line.split()[2:3] == [SIGNER.encode()]
               for line in p.stderr.splitlines()
               if line.startswith(b"[GNUPG:] VALIDSIG ")):
        raise ValueError("unexpected benchmark data signer")
    if any(line.startswith(b"parent ") for line in git("cat-file", "commit", sha).split(b"\n\n",1)[0].splitlines()):
        raise ValueError("data branch must be a root commit")
    rows = git("ls-tree", "-z", sha).split(b"\0")
    if len(rows) != 2 or rows[1] or not rows[0].startswith(b"100644 blob ") or not rows[0].endswith(b"\t"+FILENAME.encode()):
        raise ValueError("unexpected data branch tree")


def read_local_commit(directory, sha):
    """Read a pinned signed commit from an existing local Git repository."""
    directory = Path(directory)
    if (not directory.is_absolute() or directory.resolve() != directory
            or not directory.is_dir() or len(sha) != 40
            or any(c not in "0123456789abcdef" for c in sha)):
        raise ValueError("invalid local snapshot repository or commit")

    def git(*args):
        return subprocess.run(["git", "-C", str(directory), *args],
                              stdout=subprocess.PIPE, check=True).stdout

    verify_commit(directory, sha, git)
    return git("show", sha + ":" + FILENAME)


class Branch:
    """A disposable bare repository, isolated from all source refs."""
    def __init__(self, directory, remote=REMOTE):
        self.directory = Path(directory)
        self.remote = remote
        self.git("init", "--bare", "--quiet")

    def git(self, *args, data=None):
        return subprocess.run(["git", "-C", str(self.directory), *args],
                              input=data, stdout=subprocess.PIPE, check=True).stdout

    def tip(self):
        rows = self.git("ls-remote", "--refs", self.remote, REF).decode().splitlines()
        if not rows:
            return None
        if len(rows) != 1:
            raise ValueError("ambiguous data branch")
        sha, ref = rows[0].split("\t")
        if ref != REF or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("invalid data branch tip")
        return sha

    def verify(self, sha):
        verify_commit(self.directory, sha, self.git)

    def read(self, sha):
        if sha is None:
            return None
        self.git("fetch", "--quiet", "--depth=1", "--no-tags", self.remote, REF)
        actual = self.git("rev-parse", "FETCH_HEAD").decode().strip()
        if actual != sha:
            raise ValueError("data branch advanced; retry from fresh snapshot")
        self.verify(sha)
        return self.git("show", sha+":"+FILENAME)

    def publish(self, frame, expected, *, inspect_runs=None):
        if self.tip() != expected:
            raise ValueError("data branch advanced; refuse stale publication")
        old = self.read(expected)
        current = verified_asset_identity(frame, inspect_runs=inspect_runs)
        # A byte-identical frame needs no second decode. Otherwise compare
        # verified logical lengths and digests, not compressed framing or
        # unverified header claims. Do not hold decoded assets across frames.
        if old is not None and (old == frame or verified_asset_identity(old) == current):
            return expected
        del current, old
        blob = self.git("hash-object", "-w", "--stdin", data=frame).decode().strip()
        tree = self.git("mktree", data=f"100644 blob {blob}\t{FILENAME}\n".encode()).decode().strip()
        message = ("Publish validated Assembler Bench data snapshot\n\n"
                   "Co-authored-by: Ivanka Benchmark Publisher <ivanka-bench-publisher@marceline-dev>\n")
        sha = self.git("-c", "user.name=Otto Jung", "-c", "user.email=otto.jung@vauplace.com",
                       "-c", "user.signingkey="+SIGNER+"!", "commit-tree", "-S", tree,
                       data=message.encode()).decode().strip()
        self.verify(sha)
        self.git("push", "--force-with-lease="+REF+":"+(expected or ""), self.remote, sha+":"+REF)
        if self.tip() != sha or self.read(sha) != frame:
            raise ValueError("data branch readback differs")
        return sha


def stage(branch, source, destination, prior):
    from .site_build import validate_public_site
    source, destination, prior = Path(source), Path(destination), Path(prior)
    if destination.exists() or prior.exists():
        raise ValueError("staging destination already exists")
    sha = branch.tip()
    frame = branch.read(sha)
    if frame is None:
        raise ValueError("data branch absent; explicit validated bootstrap required")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("data"))
    restore(frame, destination)
    validate_public_site(destination)
    # The restored signed view is valid for the prior snapshot only. A
    # disposable staging transaction regenerates it after all joins.
    evidence_path=destination/"data/assembler-evidence.json"
    evidence=json.loads(evidence_path.read_bytes())
    if isinstance(evidence.get("mixture_alignment"),dict) and "canonical" in evidence["mixture_alignment"]:
        del evidence["mixture_alignment"]["canonical"]
        from .version_publication import encode
        run_storage.atomic_write(evidence_path,encode(evidence))
    if isinstance(evidence.get("raw_alignment"),dict) and "canonical" in evidence["raw_alignment"]:
        del evidence["raw_alignment"]["canonical"]
        from .version_publication import encode
        run_storage.atomic_write(evidence_path,encode(evidence))
    prior.write_text((sha or "absent")+"\n")


def publish_with_coverage(branch,frame,expected):
    """Log counts only after the exact signed frame has been read back."""
    from .likelihood_coverage import summarize
    from .read_support_coverage import summarize as summarize_support
    coverage, support = None, None

    def inspect(report):
        nonlocal coverage, support
        coverage = summarize(report)
        support = summarize_support(report)

    sha=branch.publish(frame,expected,inspect_runs=inspect)
    print("VERIFIED_BENCHMARK_DATA_BRANCH",sha,flush=True)
    print("VERIFIED_LIKELIHOOD_COVERAGE",json.dumps(
        {"snapshot_commit":sha,**coverage},sort_keys=True),flush=True)
    print("VERIFIED_READ_SUPPORT_COVERAGE",json.dumps(
        {"snapshot_commit":sha,**support},sort_keys=True),flush=True)
    return sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "publish"))
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--transport-stage", type=int, choices=(0, TRANSPORT_STAGE),
                        default=0, help="0 keeps the literal v1 transport")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ivanka-benchmark-data-") as directory:
        branch = Branch(directory)
        if args.action == "stage":
            if args.stage is None:
                parser.error("stage requires --stage")
            stage(branch, args.site, args.stage, args.prior)
        else:
            expected = args.prior.read_text().strip()
            if expected == "absent":
                expected = None
            from .version_publication import DEFAULT, apply
            if DEFAULT.is_dir():
                apply(args.site, DEFAULT)
            evidence=json.loads((args.site/"data/assembler-evidence.json").read_bytes())
            if (DEFAULT/"mixture-base.json").is_file() or "mixture_alignment" in evidence:
                from .mixture_publication import apply as apply_mixtures
                apply_mixtures(args.site, DEFAULT, DEFAULT/"mixture-base.json",canonical=False)
            from .raw_publication import apply as apply_raw
            apply_raw(args.site, DEFAULT, DEFAULT/"raw-base.json")
            publish_with_coverage(branch,prepare(args.site,stage=args.transport_stage),expected)


if __name__ == "__main__":
    main()
