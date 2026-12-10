"""Case-level original raw multi-truth deficit evidence for one exact version.

Only the original six qualifying rivals, identical input/truth bindings,
and separately identified alternative Ivanka versions are compared. This
does not select an image, adopt a cohort or evaluate P1 qualification.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

from . import branch_data, raw_multitruth_audit as audit
from . import likelihood_comparison as lc
from . import version_publication as version_registry

SCHEMA = "ivanka.original-raw-multitruth-deficits.v1"
RIVALS = tuple(t for t in audit.ROSTER if t != "ivanka")
FLOOR = .9


def public_arm(arm):
    """No reads, input/truth hashes, source paths or sequence bytes."""
    result = {"state": arm["state"]}
    if arm.get("original_input_unverified"):
        result["original_input_unverified"] = True
    if audit.measured(arm):
        if arm.get("source_commit"):
            result["source_commit"] = arm["source_commit"]
        result.update({k: arm[k] for k in ("score", "weak_truth", "strong_truth",
                                          "unmatched", "image")})
    return result


def compatibility(candidate, other):
    if not audit.measured(candidate):
        return "candidate_unavailable"
    if not audit.measured(other):
        return "rival_unavailable"
    if candidate["input_identity"] != other["input_identity"]:
        return "incompatible_input"
    return "matched"


def compare_case(candidate, base):
    rivals = {}
    matched = {}
    for tool in RIVALS:
        other = base[tool]
        status = compatibility(candidate, other)
        rivals[tool] = {**public_arm(other), "comparison_status": status}
        if status == "matched":
            matched[tool] = other
    result = {"candidate": public_arm(candidate), "rivals": rivals,
              "matched_rivals": len(matched), "all_six_matched": len(matched) == len(RIVALS),
              "best_observed_score": None, "best_observed_rivals": [],
              "observed_floor": None, "raw_score_regret": None,
              "floor_shortfall": None, "weak_truth_gap": None,
              "below_observed_floor": None}
    if matched:
        best = max(a["score"] for a in matched.values())
        threshold = FLOOR * best
        result.update(best_observed_score=best,
                      best_observed_rivals=sorted(t for t,a in matched.items() if a["score"] == best),
                      observed_floor=threshold, raw_score_regret=best-candidate["score"],
                      floor_shortfall=max(0., threshold-candidate["score"]),
                      weak_truth_gap=max(a["weak_truth"] for a in matched.values())-candidate["weak_truth"],
                      below_observed_floor=candidate["score"] < threshold)
    return result


def version_metadata(v, arms):
    return {"identity": v["identity"], "source_commit": v.get("source_commit"),
            "kind": v["kind"], "preferred": v.get("preferred") is True,
            "measured_source_commits": sorted({a["source_commit"] for a in arms.values()
                                               if audit.measured(a) and a.get("source_commit")})}


def panel(source_rows, bases, observed, version_identity):
    """Build a single-version report and exact alternative observations."""
    audit.publication.require(version_identity in observed,
                              "requested version not separately represented in original raw view")
    version, candidate, excluded, unverified = observed[version_identity]
    rows = [{"alias": alias, "family": row["family"], **compare_case(candidate[alias], bases[alias])}
            for alias,row in sorted(source_rows.items())]
    deficits = sorted((r for r in rows if r["below_observed_floor"] is True),
                      key=lambda r: (-r["floor_shortfall"], r["alias"]))
    alternative_rows = {r["alias"]: [] for r in deficits}
    per_version = []
    for identity, (v, arms, v_excluded, v_unverified) in sorted(observed.items()):
        if identity == version_identity:
            continue
        missing = incompatible = 0
        comparisons = []
        for row in deficits:
            alias = row["alias"]
            a, b = candidate[alias], arms[alias]
            status = compatibility(a, b)
            if status == "incompatible_input":
                incompatible += 1
            elif status != "matched":
                missing += 1
            else:
                item = {**version_metadata(v, arms), **public_arm(b),
                        "difference_from_selected": b["score"]-a["score"],
                        "meets_same_observed_floor": b["score"] >= row["observed_floor"]}
                alternative_rows[alias].append(item)
                comparisons.append(item)
        differences = [r["difference_from_selected"] for r in comparisons]
        per_version.append({**version_metadata(v, arms), "eligible_deficits": len(deficits),
                            "matched": len(comparisons), "missing": missing,
                            "incompatible": incompatible, "excluded_variant_or_nonoriginal_cases": v_excluded,
                            "original_input_unverified": v_unverified,
                            "meets_same_observed_floor": sum(r["meets_same_observed_floor"] for r in comparisons),
                            "both_assigned": sum(r["unmatched"] == 0 for r in comparisons),
                            "wins": sum(lc.sign(d) == 1 for d in differences),
                            "ties": sum(lc.sign(d) == 0 for d in differences),
                            "losses": sum(lc.sign(d) == -1 for d in differences),
                            "difference_from_selected": lc.stats(differences)})
    # Evidence availability only. Never choose a different version per case.
    with_alternate = [r["alias"] for r in deficits
                      if any(a["meets_same_observed_floor"] for a in alternative_rows[r["alias"]])]
    return {"schema": SCHEMA, "qualification_claim": False, "cohort_adopted": False,
            "scope": "original synthetic two-scoring-truth inputs; one exact Ivanka version and original six rival base receipts",
            "limitations": "partial historical observations; not current champion or adopted P1 cohort; no mixed-version maximum, no admission witness or individual-truth floor",
            "selected_version": version_metadata(version, candidate),
            "selected_excluded_variant_or_nonoriginal_cases": excluded,
            "selected_original_input_unverified": unverified,
            "observed_rival_floor_fraction": FLOOR, "cases": len(rows),
            "candidate_states": {s: sum(r["candidate"]["state"] == s for r in rows) for s in audit.STATES},
            "candidate_measured": sum(audit.measured(r["candidate"]) for r in rows),
            "comparable_cases": sum(r["matched_rivals"] > 0 for r in rows),
            "complete_six_rival_cases": sum(r["all_six_matched"] for r in rows),
            "below_observed_floor": len(deficits),
            "by_family": {f: dict(Counter(
                "unresolved" if r["below_observed_floor"] is None
                else "below" if r["below_observed_floor"] else "at_or_above"
                for r in rows if r["family"] == f)) for f in sorted({r["family"] for r in rows})},
            "priority_deficit_aliases": [r["alias"] for r in deficits],
            "cases_with_alternate_meeting_observed_floor": with_alternate,
            "deficits_without_alternate_meeting_observed_floor": [
                r["alias"] for r in deficits if r["alias"] not in with_alternate],
            "per_case_alternative_observations": alternative_rows,
            "per_alternative_version": per_version, "rows": rows}


def summarize(report, evidence, version_identity):
    audit.publication.require(isinstance(version_identity, str)
                              and version_registry.HEX.fullmatch(version_identity),
                              "exact version identity required")
    registry, view, _, _, source_rows, bases = audit.original_context(report, evidence)
    observed = {v["identity"]: (v, arms, excluded, unverified)
                for v, arms, excluded, unverified in audit.observe_versions(
                    evidence, registry, source_rows, view, bases)}
    return panel(source_rows, bases, observed, version_identity)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", required=True, help="exact 64-hex Ivanka version identity")
    p.add_argument("--snapshot-repository", type=Path)
    p.add_argument("--snapshot")
    a = p.parse_args()
    audit.publication.require((a.snapshot_repository is None) == (a.snapshot is None),
                              "both local signed repository and exact snapshot required")
    if a.snapshot_repository is None:
        with tempfile.TemporaryDirectory(prefix="raw-deficit-snapshot-") as tmp:
            branch = branch_data.Branch(tmp)
            tip = branch.tip()
            audit.publication.require(tip is not None, "signed benchmark-data unavailable")
            frame = branch.read(tip)
    else:
        tip = a.snapshot
        frame = branch_data.read_local_commit(a.snapshot_repository, tip)
    assets = branch_data.unpack(frame)
    result = summarize(json.loads(assets["runs.json"]),
                       json.loads(assets["assembler-evidence.json"]), a.version)
    print(json.dumps({"snapshot_commit": tip, **result}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
