"""Prepare an additive same-snapshot candidate diagnostic proposal.

The coordinator adopts the ordinary JSON file separately. Reuse the signed
case/report binder and never substitute another candidate's observations.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.evidence_resolution import resolve
from benchmarks.work_candidate_synthetic_diagnostics import records
from benchmarks.work_evidence import (
    SCHEMA, integrated_versions, load_bundle, panel_from_snapshot, read_json, require,
)
from benchmarks.work_rival_coverage_bundle import combine


def prepare(report, evidence, *, snapshot, identity, existing_root, reports,
            aligner_sha, aligner_version, out):
    versions = [v for v in integrated_versions(evidence) if v["identity"] == identity]
    require(len(versions) == 1, "candidate must identify one current integrated image")
    version = versions[0]
    source = version["source_commit"]
    current = Path(existing_root) / "current.json"
    raw = current.read_bytes()
    old = json.loads(raw)
    binding = {"schema": SCHEMA, "snapshot": snapshot, "source": source, "identity": identity}
    require(all(old.get(k) == v for k, v in binding.items()),
            "existing bundle is stale or incompatible; reconcile separately")
    panel = panel_from_snapshot(report, evidence, version)
    refs = {branch_data.REF: snapshot}
    _, resolutions, _, observed, _ = load_bundle(existing_root, refs, version, panel)
    before = resolve(observed, resolutions, defer_candidate_execution=True)["pending_count"]
    paths = sorted({Path(path).resolve() for path in reports})
    require(bool(paths), "no diagnostic reports")
    fresh = []
    for path in paths:
        fresh.extend(records(version, json.loads(path.read_bytes()), str(path),
                             aligner_sha=aligner_sha, aligner_version=aligner_version))
    merged = combine(old["records"], fresh)
    doc = {**old, "records": merged}
    out = Path(out)
    out.mkdir()
    proposed = out / "current.json"
    with proposed.open("x") as stream:
        json.dump(doc, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    _, new_resolutions, _, new_panel, _ = load_bundle(out, refs, version, panel)
    require(new_resolutions == resolutions, "unrelated resolutions changed")
    after = resolve(new_panel, new_resolutions, defer_candidate_execution=True)["pending_count"]
    added = merged[len(old["records"]):]
    result = {**binding, "report_count": len(paths),
              "accepted_metrics": dict(sorted(Counter(r["metric"] for r in fresh).items())),
              "new_metrics": dict(sorted(Counter(r["metric"] for r in added).items())),
              "old_record_count": len(old["records"]), "record_count": len(merged),
              "existing_sha256": hashlib.sha256(raw).hexdigest(),
              "proposal_sha256": hashlib.sha256(proposed.read_bytes()).hexdigest(),
              "pending_before": before, "pending_after": after,
              "qualification_claim": False}
    require(current.read_bytes() == raw, "existing bundle changed during preparation")
    with (out / "readback.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "existing-root", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("snapshot", "candidate-identity", "aligner-sha", "aligner-version"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--report", type=Path, nargs="+", required=True)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    result = prepare(read_json(assets["runs.json"]), read_json(assets["assembler-evidence.json"]),
                     snapshot=a.snapshot, identity=a.candidate_identity,
                     existing_root=a.existing_root, reports=a.report, out=a.out,
                     aligner_sha=a.aligner_sha, aligner_version=a.aligner_version)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
