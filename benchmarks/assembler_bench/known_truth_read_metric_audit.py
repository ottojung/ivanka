"""Compare reference-free final-stage metrics with known truth diagnostics.

This audit is intentionally limited to canonical synthetic cases having
one scoring truth (>=15% nominal abundance). It never substitutes a
final-consensus result for the raw-multitruth P1 score or evaluates a gate.
Component panels for the remaining continuity lengths and
paired-consistency classes are additive: the representative panels keep
their exact membership and numbers.
"""
import argparse
import json
from pathlib import Path
import tempfile

from benchmarks.expanded.synthetic import ACTIVE_FAMILIES
from benchmarks.raw_multitruth_alignment import FAMILIES as RAW_FAMILIES
from . import branch_data
from . import exact_likelihood as exact
from . import likelihood_comparison as lc
from . import kmer_support as kmer
from . import continuity_support as continuity
from . import paired_consistency as paired

LIKELIHOOD = ("seeded", "fixed", "fitted", "held_out")
SUPPORT = ("molecule_kmer_recall", "molecule_kmer_precision",
           "assembly_supported_fraction", "joint_placement_fraction")
# Additive version 3 support keys, audited in their own panels so every
# version 2 panel keeps its exact existing membership and numbers.
V3_SUPPORT = ("junction_supported_fraction",)
# The version 3 paired proof is a different evidence slot, and its
# joint-placement key would collide with the version 2 panel name. Audit it
# under a distinct panel key instead of overwriting the version 2 panel.
V3_PAIRED_SUPPORT = ("v3_joint_placement_fraction",)
V3_PAIRED_VALUE = "joint_placement_fraction"
# Remaining component values of the continuity and paired-consistency
# families. They are audited in their own panels and common panels so the
# existing representative panels keep their exact membership and numbers.
CONTINUITY_SUPPORT = ("nonredundant_supported_nt", "longest_supported_segment_nt",
                      "read_word_covered_fraction")
PAIRED_SUPPORT = ("unique_placement_fraction", "ambiguous_placement_fraction",
                  "mate_concordant_fraction")
FAMILIES = ((kmer, SUPPORT[:2]),
            (continuity, (SUPPORT[2], *V3_SUPPORT, *CONTINUITY_SUPPORT)),
            (paired, (SUPPORT[3], *PAIRED_SUPPORT)))
# Every audited support key except the explicitly lower-is-better ambiguity
# fraction. Direction is declared, never inferred from the name.
LOWER = ("ambiguous_placement_fraction",)
ALL_SUPPORT = (*SUPPORT, *V3_SUPPORT, *V3_PAIRED_SUPPORT,
               *CONTINUITY_SUPPORT, *PAIRED_SUPPORT)
HIGHER = ("alignment", *(key for key in ALL_SUPPORT if key not in LOWER))


def truth_name(row):
    family = row.get("family")
    if family not in ACTIVE_FAMILIES or family in RAW_FAMILIES:
        return None
    refs = row.get("truth_reference")
    if not isinstance(refs, dict) or len(refs) != 1:
        return None
    name, ref = next(iter(refs.items()))
    if (not isinstance(ref, dict) or not lc.number(ref.get("nominal_abundance"))
            or not .15 <= ref["nominal_abundance"] <= 1
            or type(ref.get("length")) is not int or ref["length"] <= 0):
        return None
    return name


def final_truth_score(row, tool, stage, name):
    key = "truth_recovery" if stage == "uncovered" else "covered_truth_recovery"
    score = (row.get("score", {}).get(tool) if stage == "uncovered"
             else row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score"))
    recovery = row.get(key, {}).get(tool)
    if score is None or recovery is None:
        return None
    exact.require(isinstance(recovery, dict) and set(recovery) == {name}
                  and lc.number(score) and 0 <= score <= 10000
                  and lc.number(recovery[name]) and 0 <= recovery[name] <= 1
                  and abs(10000 * recovery[name] - score) <= 1e-5,
                  "known-truth final alignment differs from stage recovery")
    return score


def stages(report):
    data = lc.stages(report)["synthetic"]
    for module, _ in FAMILIES:
        module.validate_report(report)
    result = {s: {} for s in exact.STAGES}
    eligible = set()
    for run in report["runs"]:
        if (run["cohort"] != "synthetic" or run.get("archive")
                or run.get("expected_sample_count") != 464
                or run.get("alignment_revision") not in lc.ALIGNMENT_REVISIONS):
            continue
        for row in run["samples"]:
            name = truth_name(row)
            if name is None:
                continue
            alias = row["alias"]
            exact.require(alias not in eligible, "duplicate known-truth case")
            eligible.add(alias)
            for stage in exact.STAGES:
                arms = {}
                for tool, measurements in data[stage].get(alias, {}).items():
                    score = final_truth_score(row, tool, stage, name)
                    if score is None:
                        continue
                    a = {**measurements, "alignment": score}
                    for module, keys in FAMILIES:
                        proof = row.get(module.KEY, {}).get(tool, {}).get(stage)
                        if proof is not None:
                            for key in keys:
                                value = proof["values"].get(key)
                                if lc.number(value):
                                    a[key] = value
                    proof = row.get(paired.V3_KEY, {}).get(tool, {}).get(stage)
                    if proof is not None:
                        value = proof["values"].get(V3_PAIRED_VALUE)
                        if lc.number(value):
                            a[V3_PAIRED_SUPPORT[0]] = value
                    arms[tool] = a
                if arms:
                    result[stage][alias] = arms
    return len(eligible), result


def selection_regret(panel, key):
    """Best/worst alignment regret among metric-optimal tied arms.

    Cases with multiple original input/sample bindings are excluded rather
    than treating a cross-input score as a selectable alternative.
    """
    lower, upper = [], []
    eligible = incompatible = truth_spread = ambiguous = any_best = all_best = 0
    for arms in panel.values():
        if len(arms) < 2:
            continue
        eligible += 1
        if len({a["sample"] for a in arms.values()}) != 1:
            incompatible += 1
            continue
        truth = max(a["alignment"] for a in arms.values())
        truth_spread += truth - min(a["alignment"] for a in arms.values()) > lc.TOLERANCE
        values = [a[key] if key in HIGHER else -a[key] for a in arms.values()]
        best = max(values)
        choices = [a for a, value in zip(arms.values(), values, strict=True)
                   if best-value <= lc.TOLERANCE]
        regrets = [truth-a["alignment"] for a in choices]
        lo,hi = min(regrets),max(regrets)
        lower.append(lo);upper.append(hi)
        ambiguous += len(choices)>1
        any_best += lo <= lc.TOLERANCE
        all_best += hi <= lc.TOLERANCE
    return {"eligible_cases":eligible, "incompatible_cases":incompatible,
            "comparable_cases":len(lower), "cases_with_alignment_spread":truth_spread,
            "tied_metric_best_cases":ambiguous, "any_best_alignment_cases":any_best,
            "all_best_alignment_cases":all_best,
            "best_tie_resolution_regret":lc.stats(lower),
            "worst_tie_resolution_regret":lc.stats(upper)}


def summarize_panel(cases, keys):
    panel = {alias: {tool: a for tool, a in arms.items()
                     if all(lc.number(a.get(k)) for k in ("alignment", *keys))}
             for alias, arms in cases.items()}
    comparisons = {k: lc.compare_orders(panel, "alignment", k, higher=HIGHER) for k in keys}
    counts = next(iter(comparisons.values()))["outcomes"]
    return {"required_metrics": ["alignment", *keys],
            "complete_arms": sum(map(len, panel.values())),
            "cases_with_complete_arms": sum(bool(arms) for arms in panel.values()),
            "eligible_pairs": sum(counts.values()),
            "comparable_pairs": sum(counts.values()) - counts["incompatible_input"],
            "incompatible_pairs": counts["incompatible_input"],
            "comparisons": comparisons,
            "selection_regret": {k:selection_regret(panel,k) for k in keys}}


def summarize(report):
    eligible, data = stages(report)
    return {"schema": "ivanka.known-truth-read-metric-audit.v1",
            "qualification_claim": False, "eligible_single_scoring_truth_cases": eligible,
            "scope": "canonical synthetic final-stage alignment; one scoring truth; raw multitruth excluded",
            "limitations": "partial nonrandom coverage; one scoring truth is not necessarily one generating genome; reference-free metrics measure read support or likelihood, not correctness; no composite score",
            "stages": {s: {
                "aligned_source_bound_arms": sum(map(len, cases.values())),
                "individual_panels": {k: summarize_panel(cases, (k,))
                                      for k in (*LIKELIHOOD, *ALL_SUPPORT)},
                "common_likelihood_panel": summarize_panel(cases, LIKELIHOOD),
                "common_support_panel": summarize_panel(cases, SUPPORT),
                "common_v3_support_panel": summarize_panel(cases, V3_SUPPORT),
                "common_v3_paired_support_panel": summarize_panel(
                    cases, V3_PAIRED_SUPPORT),
                "common_continuity_support_panel": summarize_panel(
                    cases, CONTINUITY_SUPPORT),
                "common_paired_support_panel": summarize_panel(
                    cases, PAIRED_SUPPORT),
                "common_all_panel": summarize_panel(cases, (*LIKELIHOOD, *SUPPORT))}
                for s, cases in data.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository", type=Path)
    parser.add_argument("--snapshot")
    a = parser.parse_args()
    exact.require((a.snapshot_repository is None) == (a.snapshot is None),
                  "both local signed repository and exact snapshot commit are required")
    if a.snapshot_repository is not None:
        tip = a.snapshot
        frame = branch_data.read_local_commit(a.snapshot_repository, tip)
    else:
        with tempfile.TemporaryDirectory(prefix="known-truth-audit-") as directory:
            branch = branch_data.Branch(directory)
            tip = branch.tip()
            exact.require(tip is not None, "signed benchmark-data unavailable")
            frame = branch.read(tip)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    print(json.dumps({"snapshot_commit": tip, **summarize(report)}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
