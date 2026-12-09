"""Refresh ordinary work-evidence proposals from retained rival coverage.

The exact original rival arm, reads and uncovered stage must still match
the current signed snapshot. No candidate metric is carried between images.
An old private bundle is not silently rebased: unrelated evidence must be
reconciled by its producer. This command writes a proposal, not shared state.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
from benchmarks.assembler_bench.public_case_metrics import validate_exact_profiles
from benchmarks.qualification_dsl import RIVALS, rational
from benchmarks.work_evidence import (SCHEMA, integrated_versions, load_bundle,
                                      manifest, obligations, panel_from_snapshot, read_json,
                                      require, SHA64)
from benchmarks.work_uncovered_coverage_backfill import SCHEMA as COVERAGE_SCHEMA


def validate_counts(obs):
    n, zero, covered = (obs[k] for k in ("length", "zero_bases", "covered_bases"))
    require(all(type(x) is int for x in (n, zero, covered))
            and n > 0 and 0 <= zero <= n and covered == n-zero
            and rational(obs["value"]) == Fraction(covered, n)
            and obs["implementation_sha256"] == SOURCE_SHA256
            and SHA64.fullmatch(obs["selected_sequence_sha256"]),
            "invalid coverage count or target")
    return Fraction(covered, n)


def validate_calculated_tracks(obs, value):
    require(obs["overlap_size"] == 70, "coverage margin differs")
    tracks = obs["tracks"]
    digests = obs["track_sha256"]
    require(set(tracks) == set(digests) == {"exact_coverage", "exact_coverage_overlapped"}
            and all(SHA64.fullmatch(d) for d in digests.values()),
            "calculation track evidence missing")
    full, inner = (tracks[k] for k in ("exact_coverage", "exact_coverage_overlapped"))
    require(full["length"] == inner["length"] == obs["length"]
            and full["zero_count"] == obs["zero_bases"]
            and full["zero_count"] <= inner["zero_count"] <= obs["length"]
            and math.isclose(full["breadth_ge_1"], float(value),
                             rel_tol=1e-12, abs_tol=1e-12),
            "calculation track count disagrees")


def current_arm(run, row, tool, obs):
    base = row.get(archive.KEY, {}).get(tool)
    require(base is not None and tool not in row.get("failures", []),
            "no current successful original arm")
    archive.validate_row(run, row, tool, base)
    stage = base["stages"]["uncovered"]
    require(base["source"] == obs["source"]
            and stage["status"] == "measured"
            and stage["source_sha256"] == {"conseq_all.csv": obs["uncovered_sha256"]}
            and stage["provenance"] == obs["uncovered_provenance"],
            "current original arm or uncovered stage differs")
    value = validate_counts(obs)
    if obs["status"] == "recovered":
        validate_exact_profiles(row, run["tools"])
        profile = row.get("exact_profiles", {}).get(tool)
        require(profile is not None
                and profile["implementation_sha256"] == SOURCE_SHA256
                and profile["selected_sequence_sha256"] == obs["selected_sequence_sha256"]
                and profile["selected_length"] == obs["length"]
                and profile["coverage_csv_sha256"] == obs["coverage_csv_sha256"]
                and row["diagnostics"][tool]["exact_coverage_zero_count"] == obs["zero_bases"],
                "current reused coverage profile differs")
    elif obs["status"] == "calculated":
        validate_calculated_tracks(obs, value)
    else:
        raise ValueError("coverage observation is not measured")
    return value


def proposals(report, coverage, reference):
    """Rebind measured records; changed/missing arms are not carried forward."""
    require(coverage.get("schema") == COVERAGE_SCHEMA
            and coverage.get("scope") == "original_six_rivals"
            and coverage.get("qualification_claim") is False
            and coverage.get("implementation_sha256") == SOURCE_SHA256,
            "unexpected coverage report")
    rows = {r["alias"]: (run, r) for run in manifest(report).values()
            for r in run["samples"]}
    records, refused = [], []
    seen = set()
    for obs in coverage["observations"]:
        sample, tool = obs["sample"], obs["tool"]
        key = (sample, tool)
        require(tool in RIVALS and key not in seen, "duplicate or non-rival coverage observation")
        seen.add(key)
        if obs["status"] not in ("calculated", "recovered"):
            refused.append({"sample": sample, "tool": tool, "reason": obs["status"]})
            continue
        try:
            run, row = rows[sample]
            value = current_arm(run, row, tool, obs)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            refused.append({"sample": sample, "tool": tool, "reason": str(exc)[:160]})
            continue
        records.append({"kind": "metric", "sample": sample, "tool": tool,
                        "metric": "exact_coverage", "value": str(value), "evidence": reference})
    return records, refused


def combine(existing, fresh):
    """Preserve existing same-snapshot records; no duplicate or silent conflict."""
    result = list(existing)
    known = {}
    resolved = set()
    for r in existing:
        if r["kind"] == "metric":
            k = (r["sample"], r["tool"], r["metric"])
            require(k not in known, "duplicate existing metric")
            known[k] = rational(r["value"])
        elif r["kind"] == "resolution":
            resolved.add((r["sample"], r["tool"], r["metric"]))
        elif r["kind"] == "resolution_batch":
            resolved.update((m["sample"], m["tool"], r["metric"]) for m in r["members"])
    for r in fresh:
        k = (r["sample"], r["tool"], r["metric"])
        require(k not in resolved, "new measurement conflicts with existing resolution; reconcile")
        if k in known:
            require(known[k] == rational(r["value"]), "conflicting existing metric")
            continue
        known[k] = rational(r["value"])
        result.append(r)
    return result


def prepare(report, evidence, version, coverage, *, snapshot, reference, out, existing=None, public=None):
    binding = {"schema": SCHEMA, "snapshot": snapshot,
               "source": version["source_commit"], "identity": version["identity"]}
    if existing is not None:
        require(all(existing.get(k) == v for k,v in binding.items()),
                "existing bundle is stale or incompatible; reconcile separately")
    panel = panel_from_snapshot(report, evidence, version)
    fresh, refused = proposals(public if public is not None else report, coverage, reference)
    doc = {**binding, "records": combine(existing["records"] if existing else [], fresh)}
    out.mkdir()
    with (out / "current.json").open("x") as f:
        json.dump(doc, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    facts, resolutions, noise, observed, tag = load_bundle(
        out, {branch_data.REF: snapshot}, version, panel)
    before, after = dict(obligations(panel)), dict(obligations(observed))
    result = {"source_snapshot": coverage["snapshot"], "snapshot": snapshot,
              "source": version["source_commit"], "identity": version["identity"],
              "accepted_coverage": len(fresh), "refused": refused,
              "pending_before": len(before), "pending_after_metrics": len(after),
              "record_count": len(doc["records"]), "qualification_claim": False}
    with (out / "readback.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--candidate-identity", required=True)
    p.add_argument("--coverage-report", type=Path, required=True)
    p.add_argument("--existing-bundle", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    report = read_json(assets["runs.json"])
    evidence = read_json(assets["assembler-evidence.json"])
    selected = [v for v in integrated_versions(evidence) if v["identity"] == a.candidate_identity]
    require(len(selected) == 1, "candidate must identify one current integrated image")
    coverage = json.loads(a.coverage_report.read_bytes())
    existing = json.loads(a.existing_bundle.read_bytes()) if a.existing_bundle else None
    # Archive proof validators expect ordinary JSON numeric types. Preserve
    # exact decimal public values in the panel and use the same bytes for
    # source identity readback with standard JSON.
    public = json.loads(assets["runs.json"])
    result = prepare(report, evidence, selected[0], coverage, snapshot=a.snapshot,
                     reference=str(a.coverage_report.resolve()), out=a.out, existing=existing, public=public)
    print(json.dumps({k:v for k,v in result.items() if k != "refused"}), flush=True)


if __name__ == "__main__":
    main()
