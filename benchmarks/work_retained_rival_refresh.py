"""Refresh only previously adopted original-rival observations.

A new publication may add unrelated data without changing the sources of
these retained observations. Revalidate the actual cited reports against
the new snapshot and preserve exactly the adopted records. Never silently
carry a different source, add a new observation, or rewrite shared state.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.evidence_resolution import resolve
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_evidence import (
    SCHEMA,
    integrated_versions,
    load_bundle,
    manifest,
    panel_from_snapshot,
    read_json,
    require,
)
from benchmarks.work_rival_coverage_bundle import proposals as coverage_proposals
from benchmarks.work_rival_softclip_bundle import proposals as clipping_proposals


def historical_counter_records(public, report, reference):
    """Rebind already-reviewed historical noncapture, not a numeric counter."""
    require(report.get("scope") == "original_six_successful_frozen_rivals"
            and report.get("qualification_claim") is False
            and report.get("resource_observer_counter_fields") == 0,
            "unexpected historical counter report")
    rows = {row["alias"]: (run, row) for run in manifest(public).values()
            for row in run["samples"]}
    seen = set()
    for obs in report["observations"]:
        key = obs["sample"], obs["tool"]
        require(key not in seen and key[1] in RIVALS,
                "duplicate or non-rival historical counter member")
        seen.add(key)
        run, row = rows[key[0]]
        base = row[archive.KEY][key[1]]
        archive.validate_row(run, row, key[1], base)
        require(base["source"] == obs["source"] and base["archive"] == obs["archive"]
                and base["source"]["receipt_file_sha256"] == obs["terminal_receipt_sha256"]
                and obs["status"] == "historical_no_counter_capture" and not obs["counter_fields"]
                and row["score"][key[1]] is not None and key[1] not in row.get("failures", []),
                "historical counter source or noncapture differs")
    proposed = report["proposed_records"]
    require(len(proposed) == 1, "expected one historical counter resolution batch")
    record = proposed[0]
    require(record["kind"] == "resolution_batch"
            and record["metric"] == "retired_instructions"
            and record["reason"] == "historical_unrecoverable"
            and record["evidence"] == reference
            and {(m["sample"], m["tool"]) for m in record["members"]} == seen
            and len(record["members"]) == len(seen),
            "historical counter resolution roster differs")
    return proposed


def revalidate_records(public, records, *, aligner_sha, aligner_version, reader=None):
    """Every existing record must be justified by its own cited report."""
    reader = reader or (lambda ref: json.loads(Path(ref).read_bytes()))
    grouped = defaultdict(list)
    for record in records:
        kind, metric = record["kind"], record.get("metric")
        require((kind, metric) in {("metric", "exact_coverage"), ("metric", "soft_clip_count"),
                                   ("resolution_batch", "retired_instructions")},
                "unrelated record needs separate reconciliation: " + str((kind, metric)))
        grouped[(kind, metric, record["evidence"])].append(record)
    counts = defaultdict(int)
    for (kind, metric, reference), old in grouped.items():
        report = reader(reference)
        if kind == "resolution_batch":
            fresh = historical_counter_records(public, report, reference)
            require(old == fresh, "historical counter resolution changed")
            counts[metric] += len(old[0]["members"])
            continue
        if metric == "exact_coverage":
            fresh, _ = coverage_proposals(public, report, reference)
        else:
            fresh, _, _ = clipping_proposals(
                public, [(reference, report)], aligner_sha=aligner_sha,
                aligner_version=aligner_version)
        by_arm = {(r["sample"], r["tool"]): r for r in fresh}
        require(len(by_arm) == len(fresh), "duplicate regenerated arm")
        for record in old:
            key = record["sample"], record["tool"]
            require(by_arm.get(key) == record, "adopted source/value differs: " + repr(key))
        counts[metric] += len(old)
    return dict(counts)


def prepare(report, evidence, public, *, snapshot, existing_root, out,
            aligner_sha, aligner_version):
    path = Path(existing_root)/"current.json"
    raw = path.read_bytes()
    old = json.loads(raw)
    require(old["schema"] == SCHEMA, "unsupported work evidence schema")
    version = [v for v in integrated_versions(evidence)
               if v["identity"] == old["identity"] and v["source_commit"] == old["source"]]
    require(len(version) == 1, "candidate identity no longer integrated")
    version = version[0]
    counts = revalidate_records(public, old["records"], aligner_sha=aligner_sha,
                               aligner_version=aligner_version)
    panel = panel_from_snapshot(report, evidence, version)
    before = resolve(panel, {}, defer_candidate_execution=True)["pending_count"]
    new = {**old, "snapshot": snapshot}
    out.mkdir()
    with (out/"current.json").open("x") as f:
        json.dump(new, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    _, resolutions, _, observed, _ = load_bundle(
        out, {branch_data.REF: snapshot}, version, panel)
    after = resolve(observed, resolutions, defer_candidate_execution=True)["pending_count"]
    require(path.read_bytes() == raw, "existing bundle changed during refresh")
    result = {"old_snapshot": old["snapshot"], "snapshot": snapshot,
              "old_sha256": hashlib.sha256(raw).hexdigest(),
              "proposed_sha256": hashlib.sha256((out/"current.json").read_bytes()).hexdigest(),
              "revalidated": counts, "record_count": len(old["records"]),
              "pending_without_bundle": before, "pending_after": after,
              "qualification_claim": False}
    with (out/"readback.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "existing-root", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    for name in ("snapshot", "aligner-sha", "aligner-version"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    result = prepare(read_json(assets["runs.json"]), read_json(assets["assembler-evidence.json"]),
                     json.loads(assets["runs.json"]), snapshot=a.snapshot,
                     existing_root=a.existing_root, out=a.out,
                     aligner_sha=a.aligner_sha, aligner_version=a.aligner_version)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
