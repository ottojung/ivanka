"""Private Intent 021 metrics; missing observations never become wins."""
import math

from psi_acceptance import summarize
from .gate_multitruth import check_sample

RAM_ORIGIN = "whole_container_sampled_rss_bytes"


def valid_score(arm):
    score = arm.get("score")
    return type(score) in (int, float) and math.isfinite(score) and score >= 0


def ram(arm):
    value = arm.get("peak_sampled_rss_bytes")
    if arm.get("ram_origin") == RAM_ORIGIN and type(value) is int and value > 0:
        return value
    return None


def successful(arm):
    return isinstance(arm, dict) and arm.get("status") == "success" and valid_score(arm)


def complete_ram(candidate, rivals, competitors):
    """RAM gates require one comparable measurement for every roster member."""
    return (ram(candidate) is not None and set(rivals) == set(competitors)
            and all(ram(arm) is not None for arm in rivals.values()))


def sample_bounds(name, candidate, rivals, *, multi, competitors):
    errors = []
    scores = [arm["score"] for arm in rivals.values()]
    if scores:
        if 10 * candidate["score"] < 9 * max(scores):
            errors.append(f"{name}:ivanka_below_90pct_best_competitor")
        if candidate["score"] < min(scores):
            errors.append(f"{name}:ivanka_below_worst_competitor")
    if multi:
        # Validate candidate truth even without a comparable rival.
        if rivals:
            errors.extend(check_sample(name, {"ivanka": candidate, **rivals}, rivals, .9))
        else:
            errors.extend(check_sample(name, {"ivanka": candidate}, ["ivanka"], .9))
    actual = ram(candidate)
    memories = [ram(arm) for arm in rivals.values() if ram(arm) is not None]
    if complete_ram(candidate, rivals, competitors) and memories:
        if 7 * actual > 10 * min(memories):
            errors.append(f"{name}:ivanka_below_70pct_best_ram_efficiency")
        if actual > max(memories):
            errors.append(f"{name}:ivanka_above_worst_competitor_ram")
    return errors


def compare_cohort(rows, competitors, *, multi=False):
    errors, deferred, per_case = [], [], []
    differences = {tool: {"score": [], "ram": []} for tool in competitors}
    for row in rows:
        name, values = row["id"], row.get("results", {})
        candidate = values.get("ivanka")
        rivals = {tool: values[tool] for tool in competitors
                  if successful(values.get(tool))}
        missing = [tool for tool in competitors if tool not in rivals]
        missing_ram = [tool for tool, arm in rivals.items() if ram(arm) is None]
        candidate_ram_missing = successful(candidate) and ram(candidate) is None
        if missing or missing_ram or candidate_ram_missing:
            deferred.append({"id": name, "rivals": missing, "ram": missing_ram,
                             "candidate_ram_missing": candidate_ram_missing})
        case_errors = []
        if not successful(candidate):
            if rivals or not isinstance(candidate, dict) or candidate.get("status") != "failed":
                case_errors.append(f"{name}:candidate_not_success")
            else:
                deferred.append({"id": name, "all_failed_or_missing": True})
        else:
            case_errors.extend(sample_bounds(name, candidate, rivals, multi=multi, competitors=competitors))
            if not rivals:
                deferred.append({"id": name, "no_comparable_rivals": True})
            ram_ready = complete_ram(candidate, rivals, competitors)
            for tool, arm in rivals.items():
                differences[tool]["score"].append(candidate["score"] - arm["score"])
                if ram_ready:
                    differences[tool]["ram"].append(ram(arm) - ram(candidate))
        errors.extend(case_errors)
        per_case.append({"id": name, "errors": case_errors,
                         "failed_rivals": missing, "available_rivals": list(rivals),
                         "missing_rival_ram": missing_ram,
                         "candidate_ram_missing": candidate_ram_missing})
    comparisons = {}
    for tool, axes in differences.items():
        result = {}
        for axis, delta in axes.items():
            try:
                proof = summarize(delta) if delta else None
            except ValueError:
                proof = None
            result[axis + "_psi"] = proof
            result[axis + "_pairs"] = len(delta)
            if not delta:
                result[axis + "_status"] = "deferred_to_p3_no_pairs"
                deferred.append({"rival": tool, "metric": axis, "reason": "no_pairs"})
            elif proof is None or not proof["positive_all_nonnegative"]:
                result[axis + "_status"] = "not_proven_positive"
                errors.append(f"{tool}:{axis}:psi_not_proven_positive_for_all_r")
            else:
                result[axis + "_status"] = "proven_positive"
        statuses = [result[axis + "_status"] for axis in axes]
        # Null is unresolved, not a win; incomplete RAM rows cannot block P0/P1.
        result["pass"] = (False if "not_proven_positive" in statuses else
                          None if "deferred_to_p3_no_pairs" in statuses else True)
        comparisons[tool] = result
    return {"pass": not errors, "errors": errors, "comparisons": comparisons,
            "per_case": per_case, "completeness": {"complete": not deferred,
                                                     "deferred_to_p3": deferred}}
