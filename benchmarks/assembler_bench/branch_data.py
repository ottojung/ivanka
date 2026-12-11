"""Lossless atomic benchmark snapshot on the dedicated benchmark-data branch.

Only this module writes that branch. Source commits and benchmark worktrees
remain independent. Each update is a signed root commit with a single gzip
bundle; an exact-ref lease protects competing writers.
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
SIGNER = "08AF2726387BD4A4C87DF1821BEDDF96D7B1BA2B"
MAX_COMPRESSED = 90 * 1024 * 1024
MAX_DECODED = 512 * 1024 * 1024
ASSETS = (
    "runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json",
)


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def pack(files):
    if set(files) != set(ASSETS):
        raise ValueError("incomplete public assets")
    entries = {}
    for name in ASSETS:
        value = files[name]
        if not isinstance(value, bytes) or not value:
            raise ValueError("invalid asset bytes: " + name)
        json.loads(value.decode("utf-8"))
        entries[name] = {"bytes": len(value), "sha256": digest(value)}
    header = json.dumps({"schema": SCHEMA, "assets": entries},
                        separators=(",", ":")).encode() + b"\n"
    if len(header) + sum(entries[name]["bytes"] for name in ASSETS) > MAX_DECODED:
        raise ValueError("benchmark snapshot exceeds decoded limit")
    # Compress the already validated assets in order without allocating a
    # second copy of the entire logical snapshot.
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", compresslevel=4, mtime=0) as stream:
        stream.write(header)
        for name in ASSETS:
            stream.write(files[name])
    frame = output.getvalue()
    if len(frame) > MAX_COMPRESSED:
        raise ValueError("snapshot exceeds GitHub raw file size budget")
    return frame


def unpack(frame):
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
        doc = json.loads(line[:-1])
        entries = doc["assets"]
        if doc["schema"] != SCHEMA or set(entries) != set(ASSETS):
            raise ValueError("invalid snapshot schema or assets")
        result = {}
        remaining = MAX_DECODED - len(line)
        for name in ASSETS:
            entry = entries[name]
            count = entry["bytes"]
            if type(count) is not int or count <= 0:
                raise ValueError("invalid asset length: " + name)
            if count > remaining:
                raise ValueError("invalid decoded snapshot size")
            value = stream.read(count)
            if len(value) != count:
                raise ValueError("invalid asset length: " + name)
            if digest(value) != entry["sha256"]:
                raise ValueError("asset digest mismatch: " + name)
            json.loads(value.decode("utf-8"))
            result[name] = value
            remaining -= count
        if stream.read(1):
            if not remaining:
                raise ValueError("invalid decoded snapshot size")
            raise ValueError("unexpected trailing snapshot bytes")
    return result


def prepare(site):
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
    return pack(files)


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

    def publish(self, frame, expected):
        if self.tip() != expected:
            raise ValueError("data branch advanced; refuse stale publication")
        old = self.read(expected)
        if old is not None and unpack(old) == unpack(frame):
            return expected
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
    report=json.loads(unpack(frame)["runs.json"])
    coverage=summarize(report)
    support=summarize_support(report)
    sha=branch.publish(frame,expected)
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
            publish_with_coverage(branch,prepare(args.site),expected)


if __name__ == "__main__":
    main()
