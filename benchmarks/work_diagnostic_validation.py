"""Descriptive known-truth readback of the six exact work-graph diagnostics.

This is not an admission, validation-completion or qualification claim.
Compare only one-scoring-truth canonical synthetic cases, on the uncovered
final stage and the original private roster. Missing pairs stay missing;
there is no new metric weighting or selection rule.
"""
import argparse
from collections import Counter
from itertools import combinations
import hashlib
import json
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import continuity_support, exact_likelihood, kmer_support
from benchmarks.assembler_bench.known_truth_read_metric_audit import final_truth_score, truth_name
from benchmarks.assembler_bench.likelihood_comparison import stats
from benchmarks.performance_tag import DIAGNOSTICS
from benchmarks.qualification_dsl import ROSTER, Synthetic, rational
from benchmarks.work_evidence import (
    SCHEMA as BUNDLE_SCHEMA, integrated_versions, load_bundle, manifest,
    panel_from_snapshot, read_cohort, read_json, require,
)
from benchmarks.work_retained_rival_refresh import revalidate_records

SCHEMA = "ivanka.work-diagnostic-known-truth-audit.v1"
LOWER = frozenset(("likelihood", "soft_clip_count"))
OUTCOMES = ("concordant", "discordant", "truth_tie", "metric_tie", "both_tied")


def sign(value):
    return (value > 0) - (value < 0)


def stage_scores(run, version):
    """Read only the exact signed uncovered stage; never use hybrid or covered."""
    require(run["alignment_revision"] == "uncovered_whole_seed_max_v1",
            "canonical uncovered alignment unavailable")
    candidate = {}
    for case in version["cases"]:
        if case["cohort"] != "synthetic" or case.get("input_variant"):
            continue
        alias = case["canonical_alias"]
        require(alias not in candidate, "duplicate original candidate case")
        candidate[alias] = case
    rows = {}
    for row in run["samples"]:
        truth = truth_name(row)
        if truth is None:
            continue
        alias = row["alias"]
        scores = {}
        for tool in ROSTER:
            if tool == "ivanka":
                case = candidate.get(alias)
                if case is None or case["outcome"] != "success":
                    continue
                score = case.get("uncovered_score")
            else:
                if tool in row.get("failures", ()):
                    continue
                score = final_truth_score(row, tool, "uncovered", truth)
            if score is not None:
                score = rational(score)
                require(0 <= score <= 10000, "uncovered truth score outside domain")
                scores[tool] = score
        rows[alias] = {"family": row["family"], "truth": truth, "scores": scores}
    return rows


def measured_cases(scores, panel, replaced=frozenset()):
    """Keep each metric on the exact selected source and original input.

    Under an adopted intent 024 cohort a replaced parent's original input is
    no longer a panel row; it is left out here, never mapped to its
    replacement input.
    """
    observed = {r.id: r for r in panel.select(Synthetic)}
    scores = {a: v for a, v in scores.items() if a not in replaced}
    require(set(scores) <= observed.keys(), "known-truth roster differs")
    result = {}
    for alias, info in scores.items():
        row = observed[alias]
        arms = {}
        for tool, score in info["scores"].items():
            require(row.success(tool), "uncovered truth score lacks successful arm")
            values = {key: row.value(key, tool) for key in DIAGNOSTICS}
            arms[tool] = {"alignment": score, **values}
        result[alias] = {"family": info["family"], "arms": arms}
    return result


def compare(cases, metric, *, common=False):
    """Exact ordering and tied-choice regret on the stated measured panel."""
    require(metric in DIAGNOSTICS, "unknown diagnostic variant")
    keys = DIAGNOSTICS if common else (metric,)
    outcomes = Counter()
    measured_arms = measured_cases = comparable = spread = 0
    counts, by_tool = Counter(), Counter()
    lower_regret, upper_regret = [], []
    worst = None
    direction = -1 if metric in LOWER else 1
    for alias, item in sorted(cases.items()):
        arms = {tool: a for tool, a in item["arms"].items()
                if all(a[k] is not None for k in keys)}
        by_tool.update(arms.keys())
        counts["all_seven_measured_cases"] += set(arms) == set(ROSTER)
        measured_arms += len(arms)
        measured_cases += bool(arms)
        if len(arms) < 2:
            continue
        comparable += 1
        for a, b in combinations(arms.values(), 2):
            truth = sign(a["alignment"] - b["alignment"])
            diagnostic = sign(direction * (a[metric] - b[metric]))
            status = ("both_tied" if not truth and not diagnostic
                      else "truth_tie" if not truth
                      else "metric_tie" if not diagnostic
                      else "concordant" if truth == diagnostic else "discordant")
            outcomes[status] += 1
        best_score = max(a["alignment"] for a in arms.values())
        spread += best_score > min(a["alignment"] for a in arms.values())
        best_metric = max(direction * a[metric] for a in arms.values())
        selected = {tool: a for tool, a in arms.items() if direction * a[metric] == best_metric}
        losses = {tool: best_score - a["alignment"] for tool, a in selected.items()}
        lo, hi = min(losses.values()), max(losses.values())
        counts["tied_metric_best_cases"] += len(selected) > 1
        counts["any_best_alignment_cases"] += lo == 0
        counts["all_best_alignment_cases"] += hi == 0
        lower_regret.append(lo)
        upper_regret.append(hi)
        if worst is None or hi > worst[0]:
            worst = (hi, {"sample": alias, "family": item["family"],
                         "best_alignment": float(best_score),
                         "metric_best_tools": sorted(selected),
                         "metric_best_value": float(direction * best_metric),
                         "worst_tie_regret": float(hi),
                         "alignment_by_tool": {t: float(a["alignment"]) for t, a in arms.items()}})
    pairs = sum(outcomes.values())
    strict = outcomes["concordant"] + outcomes["discordant"]
    return {"eligible_cases": len(cases), "measured_arms": measured_arms,
            "cases_with_measured_arms": measured_cases, "comparable_cases": comparable,
            "measured_by_tool": {t: by_tool[t] for t in ROSTER},
            "all_seven_measured_cases": counts["all_seven_measured_cases"],
            "cases_with_alignment_spread": spread, "pairs": pairs,
            "outcomes": {k: outcomes[k] for k in OUTCOMES},
            "strict_pairs": strict,
            "strict_agreement": outcomes["concordant"] / strict if strict else None,
            "tied_metric_best_cases": counts["tied_metric_best_cases"],
            "any_best_alignment_cases": counts["any_best_alignment_cases"],
            "all_best_alignment_cases": counts["all_best_alignment_cases"],
            "best_tie_regret": stats(list(map(float, lower_regret))),
            "worst_tie_regret": stats(list(map(float, upper_regret))),
            "worst_case": worst[1] if worst else None}


def summarize(cases):
    """Individual and common-six panels; neither defines a new composite."""
    families = sorted({r["family"] for r in cases.values()})
    return {"eligible_cases": len(cases),
            "individual": {k: compare(cases, k) for k in DIAGNOSTICS},
            "common_six": {k: compare(cases, k, common=True) for k in DIAGNOSTICS},
            "by_family": {f: {k: compare({a: r for a, r in cases.items()
                                         if r["family"] == f}, k)
                              for k in DIAGNOSTICS} for f in families}}


def audit(assets, *, snapshot, root, aligner_sha, aligner_version):
    """Revalidate the actual diagnostic sources, then run the exact comparison."""
    report = read_json(assets["runs.json"])
    evidence = read_json(assets["assembler-evidence.json"])
    public = json.loads(assets["runs.json"])
    path = Path(root) / "current.json"
    raw = path.read_bytes()
    bundle = json.loads(raw)
    require(bundle["schema"] == BUNDLE_SCHEMA and bundle["snapshot"] == snapshot,
            "diagnostic audit needs a current bound bundle")
    versions = [v for v in integrated_versions(evidence)
                if v["identity"] == bundle["identity"] and v["source_commit"] == bundle["source"]]
    require(len(versions) == 1, "diagnostic audit needs one exact integrated image")
    version = versions[0]
    for module in (exact_likelihood, continuity_support, kmer_support):
        module.validate_report(public)
    private = [r for r in bundle["records"]
               if r["kind"] == "metric" and r["metric"] in DIAGNOSTICS]
    cohort = read_cohort(root, report) or {}
    base = panel_from_snapshot(report, evidence, version, cohort or None)
    counts = revalidate_records(public, private, version=version, evidence=evidence,
                               panel=base, cohort=cohort,
                               aligner_sha=aligner_sha, aligner_version=aligner_version)
    _, _, _, panel, _ = load_bundle(root, {branch_data.REF: snapshot}, version, base)
    require(path.read_bytes() == raw, "work bundle changed during diagnostic audit")
    scores = stage_scores(manifest(public)["synthetic"], version)
    replaced = frozenset(cohort)
    cases = measured_cases(scores, panel, replaced)
    result = summarize(cases)
    return {"schema": SCHEMA, "snapshot": snapshot, "source": bundle["source"],
            "identity": bundle["identity"], "bundle_sha256": hashlib.sha256(raw).hexdigest(),
            "stage": "uncovered_final_MAX", "roster": list(ROSTER),
            "scope": "original synthetic inputs with one qualifying truth; exact selected candidate",
            "limitations": "partial nonrandom canonical observations; not independent holdout; "
                           "one scoring truth is not necessarily one generating genome; "
                           "read support is not truth correctness; multi-truth raw alignment excluded",
            "comparison": "exact rational ordering, exact ties, regret in alignment points "
                          "against the best alignment among the same measured arms",
            "replaced_parents_excluded": len(replaced & set(scores)),
            "qualification_claim": False, "diagnostic_validation_complete": False,
            "revalidated_private_metrics": counts, **result}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--evidence-root", type=Path, required=True)
    p.add_argument("--aligner-sha", required=True)
    p.add_argument("--aligner-version", required=True)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    result = audit(assets, snapshot=a.snapshot, root=a.evidence_root,
                   aligner_sha=a.aligner_sha, aligner_version=a.aligner_version)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
