"""Covered final MiCall reconstruction utility and signed leave-one-out regret (revision 2).

Synthetic score is length-balanced alignment points, not percent identity.
Physical scores are reference-panel points, not truth similarity. Use a fixed
10,000-point scale for both, never a sample-relative denominator. Physical
regret is consequently a proxy, not a calibrated biological probability.
"""
import math

METHOD = "covered_alignment_power5_other_regret_v2"
SCALE = 10000
POWER = 5
REGRET_LIMIT = 0.10
SYNTHETIC_ADMISSION = 9000
ROSTER = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")


def utility(score):
    if type(score) not in (float, int) or not math.isfinite(score) or score < 0:
        raise ValueError("invalid covered alignment score")
    return (score / SCALE) ** POWER


def regrets(scores, *, roster=ROSTER):
    """Best other observed utility minus this tool's utility.

    Unique winners have negative regret, tied winners have zero regret.
    With fewer than two observed tools there is no comparison, hence no
    regret (even for the lone successful tool). Failed/missing arms never
    contribute zero utility. The public view supplies its own roster.
    """
    values = {tool: utility(score) for tool, score in scores.items()
              if score is not None and tool in roster}
    if len(values) < 2:
        return {}
    return {tool: max(v for other, v in values.items() if other != tool) - value
            for tool, value in values.items()}


def summarize_candidate(per_case):
    """Descriptive minimization objective on the observed comparable subset.

    Compare candidates only on the same cases and rival evidence. A partial
    or changing roster must not masquerade as an improvement.
    """
    values = [row["useful_reconstruction_regret"]["ivanka"] for row in per_case
              if "ivanka" in row.get("useful_reconstruction_regret", {})]
    return {"revision": METHOD, "observed": len(values), "cases": len(per_case),
            "mean": math.fsum(values)/len(values) if values else None,
            "negative": sum(v < 0 for v in values),
            "zero": sum(v == 0 for v in values),
            "positive": sum(v > 0 for v in values)}


def covered_arm(arm, cohort):
    """Extract only explicitly identified covered scores, not raw aliases."""
    from benchmarks.uncovered_consensus import (
        COVERED_PHYSICAL_ORIGIN, COVERED_SYNTHETIC_ORIGIN,
        PHYSICAL_ORIGIN, SYNTHETIC_ORIGIN,
    )
    expected = COVERED_PHYSICAL_ORIGIN if cohort == "real" else COVERED_SYNTHETIC_ORIGIN
    uncovered = PHYSICAL_ORIGIN if cohort == "real" else SYNTHETIC_ORIGIN
    if not isinstance(arm, dict):
        return arm
    if arm.get("status") not in ("success", "alignment_unavailable"):
        return dict(arm)
    if arm.get("score_origin") == expected and arm.get("status") == "success":
        utility(arm["score"])
        return dict(arm)
    if arm.get("score_origin") not in (expected, uncovered):
        raise ValueError("unknown covered or uncovered score origin")
    if arm.get("score_origin") == uncovered:
        pair = arm.get("final_alignment_rescore")
        old = arm.get("verified_covered_arm")
        if isinstance(old, dict) and arm.get("status") == "alignment_unavailable":
            digest = old.get("final_dominant", {}).get("conseq_csv_sha256")
            if (old.get("score_origin") != expected or old.get("score") != arm.get("covered_alignment_score")
                    or not isinstance(digest, str) or len(digest) != 64
                    or any(x not in "0123456789abcdef" for x in digest)):
                raise ValueError("verified covered original receipt differs")
            utility(old["score"])
            return {**arm, **old, "status": "success"}
        if isinstance(pair, dict):
            c = pair.get("covered", {})
            if (c.get("score_origin") != expected
                    or c.get("score") != arm.get("covered_alignment_score")
                    or not isinstance(c.get("output_sha256"), str)
                    or len(c["output_sha256"]) != 64
                    or any(x not in "0123456789abcdef" for x in c["output_sha256"])):
                raise ValueError("covered rescore provenance differs")
            utility(c["score"])
            result = {**arm, "status": "success", "score": c["score"], "score_origin": expected}
            if "per_truth" in c:
                result["per_truth"] = c["per_truth"]
            return result
    # No covered evidence available. Do not treat an uncovered result as
    # covered or infer a zero from an absent report.
    return {**arm, "status": "alignment_unavailable", "execution_status": "success",
            "score": None, "score_origin": expected,
            "alignment_unavailable": "missing_verified_covered_score"}
