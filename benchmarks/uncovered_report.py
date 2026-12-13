"""Diagnostic-only report of uncovered alignment bounds.

The uncovered sample rule has two disjuncts: below 90% of the best rival and
below the worst rival. The first is dominated by MiCall's depth-1..99
consensus extension; the second has a depth-persistent core. This module
labels the two disjuncts separately, adds a same-target view and reports the
support comparison with its denominator. It changes no score, no threshold
and is never consulted by a gate.

A case record (see ``case_report``) carries the uncovered and covered arms of
one sample. Arms are ordinary mappings with a numeric ``score`` and optional
``reference``; an arm may also carry a ``support`` mapping with
``supported_bases`` and ``distinct_keys``. The CLI consumes
``{"generation": label, "cases": [...]}`` and writes only violations.
"""
import argparse
import csv
import json
from pathlib import Path

from benchmarks.expanded.gate_metrics import sample_bounds
from benchmarks.uncovered_persistence import PERSISTENT, classify

BELOW_90 = "ivanka_below_90pct_best_competitor"
BELOW_WORST = "ivanka_below_worst_competitor"
WEIGHT_TOOLS = ("iva", "abyss", "haploflow", "megahit", "spades", "velvet")

DEPTH_EXTENSION_SUSPECT = "depth_extension_suspect"
BELOW_90_PERSISTENT = "below_90_persistent"
BELOW_90_UNDETERMINED = "below_90_undetermined"
BELOW_WORST_PERSISTENT = "below_worst_persistent"
BELOW_WORST_DEPTH1_ONLY = "below_worst_depth1_only"
BELOW_WORST_UNDETERMINED = "below_worst_undetermined"

FIELDS = ("id", "violation_class", "persistence", "below_90_label",
          "below_worst_label", "candidate", "candidate_covered", "best_rival",
          "worst_rival", "best_margin", "worst_margin", "best_margin_covered",
          "worst_margin_covered", "missing_covered_rivals",
          "same_target_rivals", "same_target_below_90", "same_target_below_worst",
          "same_target_best_margin", "same_target_worst_margin",
          "weight_tools_with_u", "support_tools", "support_base_losses",
          "support_key_losses", "worst_base_deficit")


def _flag(errors, disjunct):
    return any(error.endswith(":" + disjunct) for error in errors)


def _margin(candidate, rivals):
    """Best and worst rival margins; positive means the rival is ahead."""
    scores = [arm["score"] for arm in rivals.values()]
    if not scores:
        return None, None
    return max(scores) - candidate["score"], min(scores) - candidate["score"]


def _alignment_only(name, candidate, rivals):
    """Apply the production rule to alignment alone (no truth or RAM)."""
    return sample_bounds(name, candidate, rivals, multi=False,
                         competitors=(), ram_rivals={})


def _label(flag, errors100, disjunct, missing, persistent, undetermined, depth1_only):
    """Label one disjunct by its own depth-100 persistence.

    A disjunct that still fires at depth 100 is persistent. One that clears is
    depth-extension-suspect unless a depth-1 rival has no depth-100 arm: then
    P3 missingness leaves it undetermined, never cleared.
    """
    if not flag:
        return None
    if _flag(errors100, disjunct):
        return persistent
    return undetermined if missing else depth1_only


def _labels(below_90, below_worst, errors100, missing):
    return (_label(below_90, errors100, BELOW_90, missing, BELOW_90_PERSISTENT,
                   BELOW_90_UNDETERMINED, DEPTH_EXTENSION_SUSPECT),
            _label(below_worst, errors100, BELOW_WORST, missing,
                   BELOW_WORST_PERSISTENT, BELOW_WORST_UNDETERMINED,
                   BELOW_WORST_DEPTH1_ONLY))


def _same_target(name, candidate, rivals, references, reference):
    if reference is None or not references:
        return None
    same = {tool: arm for tool, arm in rivals.items()
            if references.get(tool) == reference}
    if not same:
        return None
    errors = _alignment_only(name, candidate, same)
    best, worst = _margin(candidate, same)
    return {"rivals": sorted(same), "below_90": _flag(errors, BELOW_90),
            "below_worst": _flag(errors, BELOW_WORST),
            "best_margin": best, "worst_margin": worst}


def _support(candidate, rivals, covered_rivals):
    """Support deficits and the U denominator.

    A weight tool's unmapped fraction U exists exactly when its covered arm
    is published, so the number of successful covered rivals is the honest
    denominator. Support deficits are reported, never promoted to a gate.
    """
    observations = candidate.get("support") or {}
    base = observations.get("supported_bases")
    keys = observations.get("distinct_keys")
    base_losses, key_losses = {}, {}
    for tool in WEIGHT_TOOLS:
        rival = (rivals.get(tool) or {}).get("support") or {}
        if base is not None and rival.get("supported_bases") is not None:
            delta = base - rival["supported_bases"]
            if delta < 0:
                base_losses[tool] = delta
        if keys is not None and rival.get("distinct_keys") is not None:
            delta = keys - rival["distinct_keys"]
            if delta < 0:
                key_losses[tool] = delta
    return {"weight_tools_with_u": sum(t in covered_rivals for t in WEIGHT_TOOLS),
            "support_tools": sum(bool((rivals.get(t) or {}).get("support"))
                                 for t in WEIGHT_TOOLS),
            "base_losses": base_losses, "key_losses": key_losses}


def case_report(case):
    """One report row for one sample; see the module docstring for the input."""
    name = case["id"]
    candidate = case["candidate"]
    rivals = case["rivals"]
    candidate_covered = case["candidate_covered"]
    rivals_covered = case["rivals_covered"]
    competitors = tuple(case.get("competitors") or WEIGHT_TOOLS)
    record = classify(name, candidate, rivals,
                      candidate_covered=candidate_covered,
                      rivals_covered=rivals_covered,
                      multi=bool(case.get("multi")), competitors=competitors)
    depth1 = record["depth1_errors"]
    depth100 = record["depth100_errors"]
    below_90 = _flag(depth1, BELOW_90)
    below_worst = _flag(depth1, BELOW_WORST)
    label_90, label_worst = _labels(below_90, below_worst, depth100,
                                   record["missing_covered_rivals"])
    best, worst = _margin(candidate, rivals)
    best_covered, worst_covered = _margin(candidate_covered, rivals_covered)
    reference = candidate.get("reference")
    references = {tool: arm.get("reference") for tool, arm in rivals.items()}
    same = _same_target(name, candidate, rivals, references, reference) or {}
    support = _support(candidate, rivals, rivals_covered)
    return {
        "id": name,
        "below_90": below_90, "below_worst": below_worst,
        "violation_class": ("both" if below_90 and below_worst else
                            "below_90_only" if below_90 else
                            "below_worst_only" if below_worst else "pass"),
        "persistence": record["label"],
        "below_90_label": label_90, "below_worst_label": label_worst,
        "candidate": candidate["score"],
        "candidate_covered": candidate_covered["score"],
        "best_rival": max(arm["score"] for arm in rivals.values()) if rivals else None,
        "worst_rival": min(arm["score"] for arm in rivals.values()) if rivals else None,
        "best_margin": best, "worst_margin": worst,
        "best_margin_covered": best_covered,
        "worst_margin_covered": worst_covered,
        "missing_covered_rivals": " ".join(record["missing_covered_rivals"]),
        "same_target_rivals": " ".join(same.get("rivals", [])),
        "same_target_below_90": same.get("below_90"),
        "same_target_below_worst": same.get("below_worst"),
        "same_target_best_margin": same.get("best_margin"),
        "same_target_worst_margin": same.get("worst_margin"),
        "weight_tools_with_u": support["weight_tools_with_u"],
        "support_tools": support["support_tools"],
        "support_base_losses": " ".join(sorted(support["base_losses"])),
        "support_key_losses": " ".join(sorted(support["key_losses"])),
        "worst_base_deficit": (min(support["base_losses"].values())
                               if support["base_losses"] else None),
    }


def summarize(rows, generation):
    """Aggregate report rows; the generation label is mandatory."""
    if not generation:
        raise ValueError("the report must name its generation")
    violations = [row for row in rows if row["violation_class"] != "pass"]
    labels_90 = {}
    labels_worst = {}
    for row in violations:
        if row["below_90_label"]:
            labels_90[row["below_90_label"]] = labels_90.get(row["below_90_label"], 0) + 1
        if row["below_worst_label"]:
            labels_worst[row["below_worst_label"]] = (
                labels_worst.get(row["below_worst_label"], 0) + 1)
    same_90 = [row["id"] for row in violations if row["same_target_below_90"] is True]
    same_worst = [row["id"] for row in violations
                  if row["same_target_below_worst"] is True]
    supported = [row for row in violations if row["support_tools"]]
    return {
        "generation": generation,
        "diagnostic_only": True,
        "cases": len(rows),
        "violations": len(violations),
        "below_90": sum(row["below_90"] for row in rows),
        "below_worst": sum(row["below_worst"] for row in rows),
        "both": sum(row["violation_class"] == "both" for row in rows),
        "below_90_labels": dict(sorted(labels_90.items())),
        "below_worst_labels": dict(sorted(labels_worst.items())),
        "persistent": sorted(row["id"] for row in violations
                             if row["persistence"] == PERSISTENT),
        "same_target_below_90": same_90,
        "same_target_below_worst": same_worst,
        "support_evaluable_violations": len(supported),
        "weight_tools_with_u": {str(n): sum(row["weight_tools_with_u"] == n
                                           for row in violations)
                                for n in range(len(WEIGHT_TOOLS) + 1)},
        "support_base_loss_violations": sorted(row["id"] for row in supported
                                               if row["support_base_losses"]),
        "support_key_loss_violations": sorted(row["id"] for row in supported
                                              if row["support_key_losses"]),
    }


def _markdown(summary, rows):
    lines = [f"# Uncovered bound report: {summary['generation']}", "",
             "Diagnostic only. This report changes no score, threshold or gate.",
             "", "| measure | value |", "|---|---|"]
    for key in ("cases", "violations", "below_90", "below_worst", "both",
                "below_90_labels", "below_worst_labels", "persistent",
                "same_target_below_90", "same_target_below_worst",
                "support_evaluable_violations"):
        lines.append(f"| {key} | {summary[key]} |")
    lines.extend(["", "| case | class | below-90 label | below-worst label |"
                  " best margin | worst margin | U tools |", "|---|---|---|---|---:|---:|---:|"])
    for row in rows:
        if row["violation_class"] == "pass":
            continue
        lines.append(
            f"| {row['id']} | {row['violation_class']} | {row['below_90_label'] or ''}"
            f" | {row['below_worst_label'] or ''} | {row['best_margin']}"
            f" | {row['worst_margin']} | {row['weight_tools_with_u']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True,
                        help="JSON report input: {generation, cases: [...]}")
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args(argv)
    payload = json.loads(Path(args.input).read_text())
    rows = [case_report(case) for case in payload["cases"]]
    summary = summarize(rows, payload.get("generation"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "cases.csv", "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(row for row in rows if row["violation_class"] != "pass")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "report.md").write_text(_markdown(summary, rows))
    return summary


if __name__ == "__main__":
    main()
