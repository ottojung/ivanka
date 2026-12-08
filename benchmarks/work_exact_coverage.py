"""Recover uncovered exact coverage only when the measured sequence is identical.

Original frozen rivals only. The signed snapshot authenticates the existing
exact coverage sidecar. Independently rebind its original inputs, covered
table and retained uncovered table; preserve the first-longest eligible
whole-seed selection and do not substitute covered coverage on changed
sequences. Emit ordinary proposed work-evidence records, not shared state.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from benchmarks import uncovered_consensus
from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import exact_likelihood_worker as worker
from benchmarks.assembler_bench import read_metrics_archive_publication as archive_pub
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
from benchmarks.assembler_bench.public_case_metrics import validate_exact_profiles
from benchmarks.produce_exact_coverage import longest_max_conseq
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_evidence import integrated_versions, manifest


def longest_uncovered(raw, pin):
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("uncovered stage digest differs")
    rows = uncovered_consensus.whole_seed_rows(raw, uncovered=True)
    sequences = [seq for (_, seed, _), (_, seq) in rows.items()
                 if "unknown" not in seed.lower()]
    return max(sequences, key=len, default=None)


def same_sequence_coverage(profile, metrics, covered, uncovered):
    """Compute exact breadth from original full-span counts, not rounded floats."""
    if (profile["implementation_sha256"] != SOURCE_SHA256
            or hashlib.sha256(covered.encode()).hexdigest() !=
                profile["selected_sequence_sha256"]
            or len(covered) != profile["selected_length"]):
        raise ValueError("covered exact-coverage sequence or implementation differs")
    n = profile["selected_length"]
    zero = metrics["exact_coverage_zero_count"]
    if type(zero) is not int or type(n) is not int or not 0 <= zero <= n or n <= 0:
        raise ValueError("invalid exact coverage denominator")
    if uncovered is None:
        return {"status": "no_eligible_uncovered_sequence"}
    if covered != uncovered:
        return {"status": "different_uncovered_sequence", "uncovered_length": len(uncovered)}
    return {"status": "recovered", "value": str(Fraction(n - zero, n)),
            "selected_sequence_sha256": profile["selected_sequence_sha256"],
            "length": n, "covered_bases": n - zero, "zero_bases": zero,
            "coverage_csv_sha256": profile["coverage_csv_sha256"],
            "implementation_sha256": SOURCE_SHA256}


def recover(run, row, tool, sources):
    profile = row.get("exact_profiles", {}).get(tool)
    base = row.get(archive_pub.KEY, {}).get(tool)
    if profile is None or base is None:
        return {"status": "no_bound_prior_profile"}
    archive_pub.validate_row(run, row, tool, base)
    validate_exact_profiles(row, run["tools"])
    old = base["stages"]["uncovered"]
    if old["status"] != "measured":
        return {"status": "uncovered_stage_not_verified"}
    ar = sources.archive_for(base)
    archive_pub.verify_sources(base, ar)
    actual, evidence, _, covered, uncovered, pin, provenance = ar.sources(row["alias"], tool)
    if (actual != base["source"] or evidence != base["archive"] or uncovered is None
            or old["source_sha256"] != {"conseq_all.csv": pin}
            or old["provenance"] != provenance):
        raise ValueError("source binding differs")
    _, selected = longest_max_conseq(covered)
    if core.sha(covered) != actual["covered_sha256"]:
        raise ValueError("covered stage digest differs")
    new = longest_uncovered(Path(uncovered).read_bytes(), pin)
    result = same_sequence_coverage(profile, row["diagnostics"][tool], selected, new)
    archive_pub.verify_sources(base, ar)
    return {**result, "source": actual, "uncovered_sha256": pin,
            "uncovered_provenance": provenance}


def audit(report, sources, *, aliases=(), limit=None):
    records = []
    for run in manifest(report).values():
        for row in run["samples"]:
            if aliases and row["alias"] not in aliases:
                continue
            for tool in RIVALS:
                if tool in row.get("failures", []):
                    continue
                if (row.get("score", {}).get(tool) is None and
                        row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score") is None):
                    continue
                if limit is not None and len(records) >= limit:
                    return records
                try:
                    result = recover(run, row, tool, sources)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    # The arm is not resolved; preserve a distinct diagnostic error.
                    result = {"status": "source_unavailable_or_inconsistent",
                              "reason": type(exc).__name__ + ": " + str(exc)[:160]}
                records.append({"sample": row["alias"], "tool": tool, **result})
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    core.arguments(p)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--candidate-identity", required=True)
    p.add_argument("--aliases", nargs="+")
    p.add_argument("--limit", type=int)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--registry-versions", type=Path)
    a = vars(p.parse_args())
    repo, sha, candidate, aliases, limit, out, versions = (
        a.pop(k) for k in ("snapshot_repository", "snapshot", "candidate_identity",
                           "aliases", "limit", "out", "registry_versions"))
    if limit is not None and limit < 1:
        p.error("positive limit required")
    data = branch_data.unpack(branch_data.read_local_commit(repo, sha))
    report = json.loads(data["runs.json"])
    evidence = json.loads(data["assembler-evidence.json"])
    selected = [v for v in integrated_versions(evidence) if v["identity"] == candidate]
    if len(selected) != 1:
        p.error("candidate must be a unique integrated image in the snapshot")
    # No PX source is needed for the original-six scope.
    sources = worker.Sources(a, a["remap_root"] or a["real_root"], versions_dir=versions)
    records = audit(report, sources, aliases=aliases or (), limit=limit)
    output = {"snapshot": sha, "source": selected[0]["source_commit"], "identity": candidate,
              "scope": "original_six_rivals", "qualification_claim": False,
              "counts": dict(Counter(r["status"] for r in records)), "observations": records}
    output["proposed_records"] = [
        {"kind": "metric", "sample": r["sample"], "tool": r["tool"],
         "metric": "exact_coverage", "value": r["value"], "evidence": str(out.resolve())}
        for r in records if r["status"] == "recovered"]
    with out.open("x") as f:
        json.dump(output, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps(output["counts"], sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
