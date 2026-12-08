"""Read-only live graph inputs from the signed benchmark-data snapshot.

The public snapshot supplies the canonical manifest and compatible metrics.
Private checks require a separately signed, content-addressed attestation
bundle. Missing or incompatible evidence never becomes a completed fact.
"""
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from benchmarks.assembler_bench import branch_data
from benchmarks.evidence_resolution import RESOLUTION_REASONS
from benchmarks.performance_tag import TaggedVersion
from benchmarks.qualification_dsl import METRIC_KEYS, Panel, ROSTER, rational

SCHEMA = "ivanka.work-evidence.v1"
ARTIFACT_SCHEMA = "ivanka.work-evidence.artifact.v1"
DEFAULT_ROOT = Path("/workspace/ivanka-work-evidence")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
REMOTE = branch_data.REMOTE
PX_TOOLS = ("skesa", "idba-ud", "minia", "ray", "unicycler", "tadpole",
            "soapdenovo2", "fermi-lite", "penguin", "savage-denovo", "micall-remap")

# These public values have an explicit uncovered-stage identity. Exact coverage,
# clipping and hardware-specific instruction comparability require additional
# stage/counter provenance; never map a generic metric just by its name.
PUBLIC_DIAGNOSTICS = {
    "likelihood": "uncovered_exact_mean_pair_nll",
    "continuity": "uncovered_longest_supported_segment_nt",
    "kmer_precision": "uncovered_molecule_kmer_precision",
    "kmer_recall": "uncovered_molecule_kmer_recall",
    "unmapped_to_covered_fraction": "unmapped_to_covered_fraction",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_json(raw):
    return json.loads(raw, parse_float=Decimal)


def manifest(report):
    runs = {}
    for run in report["runs"]:
        if run.get("archive") or run.get("cohort") not in ("real", "synthetic"):
            continue
        cohort = run["cohort"]
        require(cohort not in runs, "ambiguous canonical cohort")
        prefix, count = ("R", 198) if cohort == "real" else ("H", 464)
        aliases = [row["alias"] for row in run["samples"]]
        require(len(aliases) == count and
                set(aliases) == {f"{prefix}{i:03d}" for i in range(1, count + 1)}
                and run.get("expected_sample_count") == count
                and SHA64.fullmatch(run.get("source_manifest_sha256", "")),
                "canonical cohort manifest unavailable or changed")
        require(set(ROSTER) <= set(run["tools"]), "private roster absent")
        runs[cohort] = run
    require(set(runs) == {"real", "synthetic"}, "canonical cohorts missing")
    return runs


def published_px_progress(report):
    """A conservative terminal-outcome readback of signed public PX results."""
    runs = manifest(report)
    terminal = 0
    expected = 0
    for run in runs.values():
        for row in run["samples"]:
            for tool in PX_TOOLS:
                expected += 1
                if tool in run["tools"] and (tool in row.get("failures", [])
                        or row.get("score", {}).get(tool) is not None):
                    terminal += 1
    return {"terminal": terminal, "expected": expected,
            "complete": terminal == expected}


def select_version(evidence, identity=None):
    versions = [v for v in evidence.get("image_versions", [])
                if v.get("tool") == "ivanka" and v.get("kind") == "image"
                and v.get("identity") == v.get("container_image_id")
                and SHA64.fullmatch(v.get("identity", ""))
                and SHA40.fullmatch(v.get("source_commit", ""))]
    if identity is not None:
        selected = [v for v in versions if v["identity"] == identity]
    else:
        choices = [v for v in versions if v.get("preferred") is True]
        epoch = max((v.get("source_epoch", 0) for v in choices), default=None)
        selected = [v for v in choices if v.get("source_epoch", 0) == epoch]
    require(len(selected) == 1, "no unique preferred coherent integrated Ivanka image; specify an exact identity")
    return selected[0]


def _public_metrics(ds):
    metrics = {key: ds[name] for key, name in PUBLIC_DIAGNOSTICS.items()
               if ds.get(name) is not None}
    if ds.get("peak_ram_observed_mib") is not None:
        peak = rational(ds["peak_ram_observed_mib"]) * 1048576
        # Do not manufacture an exact byte count from a rounded display.
        if peak.denominator == 1 and peak > 0:
            metrics["peak_ram"] = peak
    return metrics


def ram_repeat_spans(version):
    """Observed same-image/input replicate ranges, not assumed noise."""
    groups = {}
    for case in version.get("cases", []) + version.get("other_attempts", []):
        if case.get("outcome") != "success" or case.get("input_variant"):
            continue
        peak = _public_metrics(case.get("diagnostics", {})).get("peak_ram")
        if peak is None:
            continue
        key = (case["canonical_alias"], case["input_sha256"])
        measurements = groups.setdefault(key, {})
        pin = case["evidence_sha256"]
        require(pin not in measurements or measurements[pin] == peak,
                "same repeat receipt changed its RAM measurement")
        measurements[pin] = peak
    spans = {}
    for (sample, _), measurements in groups.items():
        if len(measurements) >= 2:
            span = max(measurements.values()) - min(measurements.values())
            spans[sample] = max(span, spans.get(sample, 0))
    return spans


def _raw_base(row, tool, registry):
    ev = (row.get("unmapped_to_covered_evidence", {}).get(tool)
          or row.get("measurement_evidence", {}).get(tool) or {})
    image = ev.get("image_sha256")
    output = ev.get("conseq_sha256") or ev.get("output_sha256")
    if not image or not output:
        return None
    item = registry.get("base", {}).get(":".join((row["alias"], tool, image, output)))
    if item is not None:
        require(item.get("alias") == row["alias"] and item.get("tool") == tool
                and item.get("image_sha256") == image and item.get("covered_sha256") == output
                and (not ev.get("conseq_sha256") or item.get("input_sha256") == ev.get("input_sha256")),
                "raw base input binding differs")
    return (item or {}).get("score")


def _raw_version(case, version, registry):
    item = registry.get("versions", {}).get(case["evidence_sha256"])
    if item is None:
        return None
    require(item.get("identity") == version["identity"]
            and item.get("tool") == "ivanka"
            and item.get("alias") == case["canonical_alias"]
            and item.get("input_sha256") == case["input_sha256"]
            and item.get("evidence_sha256") == case["evidence_sha256"],
            "raw version binding differs")
    return item.get("score")


def _put(metrics, key, value):
    if value is not None:
        metrics[key] = value


def panel_from_snapshot(report, evidence, version):
    """Project only exact selected version and original rival measurements."""
    from benchmarks.raw_multitruth_alignment import FAMILIES

    runs = manifest(report)
    registry = evidence.get("raw_alignment", {})
    if registry.get("revision") != "hybrid_raw_multitruth_final_v1":
        registry = {}
    cases = {}
    for c in version.get("cases", []):
        if c.get("input_variant"):
            continue  # a replacement input cannot alias an original case
        key = (c["cohort"], c["canonical_alias"])
        require(key not in cases, "duplicate version case")
        cases[key] = c
    data = {"physical": [], "synthetic": [], "rows": []}
    for cohort, run in runs.items():
        scope = "physical" if cohort == "real" else "synthetic"
        for row in run["samples"]:
            alias = row["alias"]
            data[scope].append(alias)
            arms = {}
            multi = cohort == "synthetic" and row.get("family") in FAMILIES
            for tool in ROSTER:
                if tool == "ivanka":
                    c = cases.get((cohort, alias))
                    if c is None:
                        continue
                    if c["outcome"] == "failure":
                        arms[tool] = {"status": "failed"}
                        continue
                    require(c["outcome"] == "success", "invalid candidate outcome")
                    # The signed version publication has already bound the
                    # canonical alias to original input; require its pins.
                    candidate_input = c.get("input_sha256")
                    require(isinstance(candidate_input, str) and SHA64.fullmatch(candidate_input)
                            and SHA64.fullmatch(c.get("evidence_sha256", "")),
                            "version case evidence pin missing")

                    ds = c.get("diagnostics", {})
                    metrics = _public_metrics(ds)
                    covered = c.get("covered_score")
                    _put(metrics, "covered_alignment" if scope == "physical" else "hybrid_alignment",
                         _raw_version(c, version, registry) if multi else covered)
                else:
                    if tool in row.get("failures", []):
                        arms[tool] = {"status": "failed"}
                        continue
                    ds = row.get("diagnostics", {}).get(tool, {})
                    covered = ds.get("covered_alignment_score")
                    if covered is None and row.get("score", {}).get(tool) is None:
                        continue
                    metrics = _public_metrics(ds)
                    if run.get("alignment_revision") == "uncovered_whole_seed_max_v1":
                        _put(metrics, "covered_alignment" if scope == "physical" else "hybrid_alignment",
                             _raw_base(row, tool, registry) if multi else covered)
                arms[tool] = {"status": "success", "metrics": metrics}
            data["rows"].append({"id": alias, "arms": arms})
    return Panel.parse(data)


def _refs():
    rows = subprocess.check_output(
        ["git", "ls-remote", REMOTE, "refs/heads/main", branch_data.REF], text=True)
    refs = dict((ref, sha) for sha, ref in (line.split() for line in rows.splitlines()))
    require(set(refs) == {"refs/heads/main", branch_data.REF}
            and all(SHA40.fullmatch(sha) for sha in refs.values()),
            "canonical refs unavailable")
    return refs


def verify_signature(raw, signature, *, signer=branch_data.SIGNER):
    """Verify detached signatures on immutable bytes, using pinned signer."""
    with tempfile.TemporaryDirectory(prefix="ivanka-work-signature-") as folder:
        path = Path(folder)
        (path / "document").write_bytes(raw)
        (path / "signature").write_bytes(signature)
        proc = subprocess.run(["gpg", "--batch", "--no-auto-key-retrieve", "--status-fd", "1",
                               "--verify", str(path / "signature"), str(path / "document")],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    require(any(line.split()[2:3] == [signer.encode()]
                for line in proc.stdout.splitlines() if line.startswith(b"[GNUPG:] VALIDSIG ")),
            "unexpected work evidence signer")


def _artifact(root, pin):
    require(isinstance(pin, str) and SHA64.fullmatch(pin), "invalid evidence digest")
    path = root / "objects" / (pin + ".json")
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            "missing or unsafe evidence artifact")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin, "evidence artifact digest differs")
    return read_json(raw)


def load_bundle(root, refs, version, panel, *, verifier=verify_signature):
    """Load only signer-approved, live-source-bound facts/resolutions.

    Signature authenticates the attestation issuer, not the truth of arbitrary
    statements. The issuer must run the relevant independent receipt/check
    verifier before signing; agents cannot set a fact merely via --fact here.
    """
    from benchmarks.workplan import FACTS
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(),
            "invalid private work evidence root")
    raw = (root / "current.json").read_bytes()
    verifier(raw, (root / "current.json.sig").read_bytes())
    doc = read_json(raw)
    binding = {"main_head": refs["refs/heads/main"],
               "snapshot": refs[branch_data.REF], "source": version["source_commit"],
               "identity": version["identity"]}
    require(doc.get("schema") == SCHEMA
            and all(doc.get(k) == v for k, v in binding.items()),
            "stale or incompatible signed work evidence")
    facts, resolutions, noise, supplemental = set(), {}, {}, {}
    baseline_tag = None
    seen = set()
    rows = {r.id: r for r in panel.rows}
    for pin in doc.get("artifacts", []):
        require(pin not in seen, "duplicate evidence artifact")
        seen.add(pin)
        artifact = _artifact(root, pin)
        require(artifact.get("schema") == ARTIFACT_SCHEMA
                and all(artifact.get(k) == v for k, v in binding.items())
                and isinstance(artifact.get("verification"), dict)
                and SHA64.fullmatch(artifact["verification"].get("receipt_sha256", "")),
                "artifact verification/source binding missing")
        receipt_pin = artifact["verification"]["receipt_sha256"]
        receipt = root / "receipts" / (receipt_pin + ".json")
        require(receipt.is_file() and not receipt.is_symlink() and receipt.resolve() == receipt
                and hashlib.sha256(receipt.read_bytes()).hexdigest() == receipt_pin,
                "verification receipt missing or digest differs")
        kind = artifact.get("kind")
        if kind == "fact":
            name = artifact.get("name")
            require(name in FACTS and name not in facts and artifact.get("verified") is True,
                    "invalid or duplicate attested fact")
            facts.add(name)
        elif kind == "resolution":
            sample, tool, metric = (artifact.get(k) for k in ("sample", "tool", "metric"))
            key = (sample, tool, metric)
            reason = artifact.get("reason")
            require(sample in rows and tool in ROSTER and
                    (metric == "execution" or metric in METRIC_KEYS)
                    and reason in RESOLUTION_REASONS and key not in resolutions,
                    "invalid attested resolution")
            resolutions[key] = reason
        elif kind == "metric":
            sample, tool, metric = (artifact.get(k) for k in ("sample", "tool", "metric"))
            key = (sample, tool, metric)
            value = rational(artifact["value"])
            require(sample in rows and tool in ROSTER and metric in METRIC_KEYS
                    and rows[sample].success(tool) and key not in supplemental
                    and (rows[sample].value(metric, tool) is None
                         or rows[sample].value(metric, tool) == value),
                    "supplemental metric conflicts with signed observation")
            supplemental[key] = value
        elif kind == "tag_baseline":
            require(baseline_tag is None and isinstance(artifact.get("tag"), str),
                    "invalid or duplicate tag baseline")
            baseline_tag = artifact["tag"]
        elif kind == "repeat_noise":
            axis, sample = artifact.get("axis"), artifact.get("sample")
            span = rational(artifact["span"])
            require(axis in ("ram", "instructions") and sample in rows and span >= 0
                    and sample not in noise.get(axis, {}),
                    "invalid attested repeat noise")
            noise.setdefault(axis, {})[sample] = span
        else:
            raise ValueError("unsupported work evidence artifact")
    # Re-validate all numeric domains after adding only missing metrics.
    if supplemental:
        data = {"physical": [], "synthetic": [], "rows": []}
        for row in panel.rows:
            data[row.scope.value].append(row.id)
            arms = {tool: {"status": arm["status"], "metrics": dict(arm["metrics"])}
                    for tool, arm in row.arms.items()}
            for (sample, tool, metric), value in supplemental.items():
                if sample == row.id:
                    arms[tool]["metrics"][metric] = value
            data["rows"].append({"id": row.id, "arms": arms})
        panel = Panel.parse(data)
    return facts, resolutions, noise, panel, baseline_tag


def latest_tag():
    """The latest annotated semantic version tag, not a Git date guess."""
    lines = subprocess.check_output(["git", "ls-remote", "--tags", REMOTE], text=True)
    pattern = re.compile(r"refs/tags/(v(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?)\^\{\}\Z")
    order = {"alpha": 0, "beta": 1, "rc": 2, None: 3}
    choices = []
    for line in lines.splitlines():
        _, ref = line.split()
        match = pattern.fullmatch(ref)
        if match:
            tag, major, minor, patch, stage, number = match.groups()
            choices.append(((int(major), int(minor), int(patch), order[stage],
                             int(number or 0)), tag))
    return max(choices)[1] if choices else None


def _tag_source(tag):
    require(isinstance(tag, str) and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.]+)?", tag),
            "invalid performance tag")
    ref = "refs/tags/" + tag
    lines = subprocess.check_output(["git", "ls-remote", REMOTE, ref, ref + "^{}"],
                                    text=True).splitlines()
    refs = dict((name, sha) for sha, name in (line.split() for line in lines))
    require(ref in refs and ref + "^{}" in refs, "annotated performance tag required")
    # Read only the exact annotated tag, require the same pinned signer as
    # the benchmark publisher, and reject a tag changing during the query.
    with tempfile.TemporaryDirectory(prefix="ivanka-work-tag-") as directory:
        git = lambda *args: subprocess.check_output(["git", "-C", directory, *args])
        git("init", "--bare", "--quiet")
        # Fetch an explicit local tag ref: FETCH_HEAD may be peeled by Git.
        git("fetch", "--quiet", "--depth=1", "--no-tags", REMOTE,
            ref + ":" + ref)
        fetched = git("rev-parse", ref).decode().strip()
        require(fetched == refs[ref], "tag changed during fetch")
        proc = subprocess.run(["git", "-C", directory, "verify-tag", "--raw", fetched],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        require(any(line.split()[2:3] == [branch_data.SIGNER.encode()]
                    for line in proc.stderr.splitlines()
                    if line.startswith(b"[GNUPG:] VALIDSIG ")), "unexpected tag signer")
        source = git("rev-parse", fetched + "^{}").decode().strip()
        require(source == refs[ref + "^{}"], "tag source binding differs")
        return source


def baseline_from_snapshot(report, evidence, tag):
    """An exact tagged source must resolve to one measured integrated image."""
    source = _tag_source(tag)
    require(source is not None and SHA40.fullmatch(source), "performance tag missing")
    versions = [v for v in evidence.get("image_versions", [])
                if v.get("tool") == "ivanka" and v.get("kind") == "image"
                and v.get("source_commit") == source]
    require(len(versions) == 1, "tag has no unique integrated measured image")
    version = select_version(evidence, versions[0]["identity"])
    return TaggedVersion(tag, source, panel_from_snapshot(report, evidence, version))


def live_context(*, root=None, identity=None, tag=None, repository=None):
    """Read current live refs and the trusted snapshot; never write Git state."""
    from benchmarks.workplan import Context
    root = Path(root or os.environ.get("IVANKA_WORK_EVIDENCE", DEFAULT_ROOT))
    refs = _refs()
    sha = refs[branch_data.REF]
    if repository is None:
        with tempfile.TemporaryDirectory(prefix="ivanka-work-snapshot-") as folder:
            branch = branch_data.Branch(folder)
            frame = branch.read(sha)
    else:
        frame = branch_data.read_local_commit(Path(repository).resolve(), sha)
    assets = branch_data.unpack(frame)
    report = read_json(assets["runs.json"])
    evidence = read_json(assets["assembler-evidence.json"])
    version = select_version(evidence, identity)
    panel = panel_from_snapshot(report, evidence, version)
    facts, resolutions, noise = set(), {}, {}
    errors = []
    repeat_spans = ram_repeat_spans(version)
    # Manifest identities are derived from the verified signed snapshot, not
    # accepted from CLI assertions. Cohort admission is a distinct proof.
    facts.add("canonical_manifest_verified")
    px = published_px_progress(report)
    if px["complete"]:
        facts.add("px_and_remap_complete")
    if (root / "current.json").exists():
        try:
            verified, resolutions, noise, panel, attested_tag = load_bundle(root, refs, version, panel)
            facts.update(verified)
            if tag is None:
                tag = attested_tag
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            errors.append("work evidence bundle: " + str(exc))
    else:
        errors.append("signed private work evidence bundle unavailable")
    synthetic = [r for r in panel.rows if r.scope.value == "synthetic"]
    reliability = {
        "measured": sum(r.weight is not None for r in synthetic),
        "expected": len(synthetic),
        "below_or_equal_0_9": [r.id for r in synthetic
                               if r.weight is not None and r.weight <= rational("0.9")],
    }
    if reliability["measured"] == reliability["expected"] and synthetic:
        facts.add("synthetic_reliability_audited")
    baseline = None
    if tag is None:
        try:
            tag = latest_tag()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            errors.append("tag discovery: " + str(exc))
    if tag is not None:
        try:
            baseline = baseline_from_snapshot(report, evidence, tag)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            errors.append("performance tag baseline: " + str(exc))
    else:
        errors.append("verified performance tag baseline not selected")
    # Preserve known variability even when only a subset of pairs has repeats.
    for sample, span in repeat_spans.items():
        if sample in {r.id for r in panel.rows}:
            noise.setdefault("ram", {})[sample] = max(
                span, noise.get("ram", {}).get(sample, 0))
    require(_refs() == refs, "canonical refs advanced during query; retry")
    return Context(panel, frozenset(facts), version["source_commit"], baseline,
                   resolutions, noise), {
        "snapshot": sha, "main_head": refs["refs/heads/main"],
        "source": version["source_commit"], "identity": version["identity"],
        "verified_facts": sorted(facts), "errors": errors,
        "performance_tag": tag, "observed_candidate_ram_repeat_spans": len(repeat_spans),
        "published_px_progress": px, "synthetic_reliability": reliability,
        "qualification_claim": False,
    }
