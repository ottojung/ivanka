"""Private Intent 021 metrics; missing observations never become wins."""
import math

from psi_acceptance import summarize, summarize_gate, certified_gate, MINIMUM_EXPONENT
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


def execution_successful(arm):
    return successful(arm) or (
        isinstance(arm, dict) and arm.get("status") == "alignment_unavailable"
        and arm.get("execution_status") == "success" and arm.get("score") is None)


def complete_ram(candidate, rivals, competitors):
    """RAM gates require one comparable measurement for every roster member."""
    return (ram(candidate) is not None and set(rivals) == set(competitors)
            and all(ram(arm) is not None for arm in rivals.values()))


def sample_bounds(name, candidate, rivals, *, multi, competitors, ram_rivals=None):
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
    errors.extend(ram_bounds(name, candidate, rivals if ram_rivals is None else ram_rivals, competitors))
    return errors


def weighted_bounds(name, candidate, rivals, *, multi, competitors, ram_rivals=None):
    """Retain truth arithmetic and RAM bounds, not an old alignment floor."""
    values = {"ivanka": candidate, **rivals}
    errors = check_sample(name, values, tuple(values), 0.0) if multi else []
    errors.extend(ram_bounds(name, candidate, rivals if ram_rivals is None else ram_rivals, competitors))
    return errors


def ram_bounds(name, candidate, rivals, competitors):
    errors = []
    actual = ram(candidate)
    memories = [ram(arm) for arm in rivals.values() if ram(arm) is not None]
    if complete_ram(candidate, rivals, competitors) and memories:
        if 7 * actual > 10 * min(memories):
            errors.append(f"{name}:ivanka_below_70pct_best_ram_efficiency")
        if 100 * actual > 105 * max(memories):
            errors.append(f"{name}:ivanka_above_worst_competitor_ram")
    return errors


def p1_bounds(name, candidate, rivals, *, multi, competitors, ram_rivals=None):
    """P1 combined covered 90% floor, no worst or per-truth floor."""
    errors = weighted_bounds(name, candidate, rivals, multi=multi,
                             competitors=competitors, ram_rivals=ram_rivals)
    if rivals and 10 * candidate["score"] < 9 * max(a["score"] for a in rivals.values()):
        errors.append(f"{name}:ivanka_below_90pct_best_competitor")
    return errors


def compare_cohort(rows, competitors, *, multi=False, weighted=False, p1=False,
                   historical_psi=False):
    if weighted and p1:
        raise ValueError("P1 uses unweighted covered alignment")
    errors, deferred, per_case = [], [], []
    axis_name = "weighted_alignment" if weighted else "score"
    differences = {tool: {axis_name: [], "ram": []} for tool in competitors}
    for row in rows:
        name, values = row["id"], row.get("results", {})
        candidate = values.get("ivanka")
        rivals = {tool: values[tool] for tool in competitors
                  if successful(values.get(tool))}
        ram_rivals = {tool: values[tool] for tool in competitors
                      if execution_successful(values.get(tool))}
        missing = [tool for tool in competitors if tool not in rivals]
        missing_ram = [tool for tool, arm in ram_rivals.items() if ram(arm) is None]
        candidate_ram_missing = execution_successful(candidate) and ram(candidate) is None
        if missing or missing_ram or candidate_ram_missing:
            deferred.append({"id": name, "rivals": missing, "ram": missing_ram,
                             "candidate_ram_missing": candidate_ram_missing})
        case_errors = []
        row_multi=multi
        if row.get("alignment_revision")=="raw_multitruth_exclusive_alignment_v1":
            from benchmarks.raw_multitruth_alignment import FAMILIES, REVISION
            from benchmarks.weighted_alignment import covered_arm
            truth_hashes=set()
            for arm in values.values():
                if execution_successful(arm):
                    if arm.get("score_origin")!=REVISION:
                        raise ValueError("mixed final and raw alignment scores")
                    covered_arm(arm,"synthetic")
                    if successful(arm):truth_hashes.add(arm["raw_alignment"]["truth_sha256"])
            if row.get("family") not in FAMILIES or len(truth_hashes)>1:
                raise ValueError("raw truth profile differs")
            row_multi=False
        if row.get("alignment_revision")=="hxb2_count_mixture_jaccard_v1":
            from benchmarks.mixture_alignment import RELATED, REVISION
            from benchmarks.weighted_alignment import covered_arm
            truth_hashes=set()
            for arm in values.values():
                if successful(arm):
                    if arm.get("score_origin")!=REVISION:
                        raise ValueError("mixed MAX and mixture scores")
                    covered_arm(arm,"synthetic")
                    truth_hashes.add(arm["mixture_alignment"]["truth_sha256"])
            if row.get("family") not in RELATED or len(truth_hashes)>1:
                raise ValueError("mixture truth profile differs")
            row_multi=False
        minimum, scores = None, {}
        if not successful(candidate):
            if execution_successful(candidate):
                case_errors.append(f"{name}:candidate_alignment_unavailable")
                case_errors.extend(ram_bounds(name, candidate, ram_rivals, competitors))
            elif rivals or not isinstance(candidate, dict) or candidate.get("status") != "failed":
                case_errors.append(f"{name}:candidate_not_success")
            else:
                deferred.append({"id": name, "all_failed_or_missing": True})
        else:
            if weighted:
                case_errors.extend(weighted_bounds(name, candidate, rivals, multi=row_multi,
                                                 competitors=competitors, ram_rivals=ram_rivals))
            elif p1:
                case_errors.extend(p1_bounds(name, candidate, rivals, multi=row_multi,
                                           competitors=competitors, ram_rivals=ram_rivals))
            else:
                case_errors.extend(sample_bounds(name, candidate, rivals, multi=row_multi,
                                                  competitors=competitors, ram_rivals=ram_rivals))
            if not rivals:
                deferred.append({"id": name, "no_comparable_rivals": True})
            if weighted:
                from benchmarks.weighted_alignment import row_weight, weighted_difference, sample_scale, covered_scores
                try:
                    minimum, scores = row_weight(values, row.get("input_sha256"))
                except (ValueError, TypeError, ArithmeticError):
                    case_errors.append(f"{name}:invalid_unmapped_weight_evidence")
                if rivals and not scores:
                    case_errors.append(f"{name}:weight_denominator_unavailable")
                elif scores:
                    scale = sample_scale(covered_scores(values))
                    for tool in rivals:
                        differences[tool][axis_name].append(
                            weighted_difference(candidate["score"], rivals[tool]["score"], minimum, scale))
            else:
                for tool, arm in rivals.items():
                    differences[tool][axis_name].append(candidate["score"] - arm["score"])
        if execution_successful(candidate) and complete_ram(candidate, ram_rivals, competitors):
            for tool, arm in ram_rivals.items():
                differences[tool]["ram"].append(ram(arm) - ram(candidate))
        errors.extend(case_errors)
        details = {}
        if weighted:
            from benchmarks.weighted_alignment import MINIMUM, WEIGHTED
            details = {MINIMUM: minimum, WEIGHTED: scores}
        per_case.append({"id": name, **details, "errors": case_errors,
                         "failed_rivals": missing, "available_rivals": list(rivals),
                         "missing_rival_ram": missing_ram,
                         "candidate_ram_missing": candidate_ram_missing})
    comparisons = {}
    for tool, axes in differences.items():
        result = {}
        for axis, delta in axes.items():
            try:
                proof = (summarize(delta, interval_certificate=(axis == "weighted_alignment" or
                                   (p1 and axis == "score"))) if historical_psi else summarize_gate(delta)) if delta else None
            except ValueError:
                proof = None
            result[axis + "_psi"] = proof
            result[axis + "_pairs"] = len(delta)
            if not delta:
                result[axis + "_status"] = "deferred_to_p3_no_pairs"
                deferred.append({"rival": tool, "metric": axis, "reason": "no_pairs"})
            elif not (proof and proof["positive_all_nonnegative"] if historical_psi
                      else certified_gate(proof)):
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
            "psi_minimum_exponent": 0 if historical_psi else MINIMUM_EXPONENT,
            "per_case": per_case, "completeness": {"complete": not deferred,
                                                     "deferred_to_p3": deferred}}
