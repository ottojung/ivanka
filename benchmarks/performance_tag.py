"""Stateless performance-tag comparison on prevalidated matched panels.

A tag is a scientific source checkpoint, not a full qualification certificate.
No Git mutation or evidence authentication is performed here.
"""
from dataclasses import dataclass
from fractions import Fraction

from benchmarks.qualification_dsl import CANDIDATE, Panel, Pass, Physical, RIVALS
from benchmarks.qualifications import CATALOGUE

AXES = (
    ("physical_alignment", "covered_alignment", Physical, 1),
    ("synthetic_alignment", "hybrid_alignment", None, 1),
    ("ram", "peak_ram", None, -1),
    ("instructions", "retired_instructions", None, -1),
)
DIAGNOSTICS = ("exact_coverage", "likelihood", "continuity",
               "kmer_precision", "kmer_recall", "soft_clip_count")
RETAINED_METRICS = {key for _, key, _, _ in AXES} | set(DIAGNOSTICS)


@dataclass(frozen=True)
class TaggedVersion:
    tag: str
    source: str
    panel: Panel


def _report(done, reason, **details):
    return {"done": done, "reason": reason, "tag_requested": False, **details}


def _measured_pass(report):
    """A vacuous pass is not an achieved performance qualification."""
    if not Pass(report):
        return False
    if "checks" in report:
        return all(_measured_pass(check) for check in report["checks"])
    if "comparisons" in report:
        return all(_measured_pass(check) for check in report["comparisons"].values())
    return report.get("measured", 0) > 0


def _mean(values):
    return sum(values, Fraction()) / len(values) if values else None


def _axis_report(differences):
    mean = _mean(differences)
    return {"pairs": len(differences), "mean_advantage_exact": str(mean) if mean is not None else None,
            "sign": (mean > 0) - (mean < 0) if mean is not None else None}


def check_performance_tag(panel, source, baseline):
    """A strict Pareto improvement over the latest verified performance tag.

    Compare both versions with the same manifest and immutable rival values.
    Keep every previously measured candidate observation; no incomplete
    replacement panel may earn a tag. A newly available metric is not itself
    an improvement. Unknown comparison inputs request investigation, not a tag.
    """
    if not source or baseline is None or not baseline.tag or not baseline.source:
        return _report(False, "verified_current_source_and_tag_baseline_required")
    if source == baseline.source:
        return _report(True, "source_already_tagged", baseline=baseline.tag)

    current = {r.id: r for r in panel.rows}
    old = {r.id: r for r in baseline.panel.rows}
    if ({k: r.scope for k, r in current.items()} !=
            {k: r.scope for k, r in old.items()} or not current):
        return _report(False, "matched_manifest_required", baseline=baseline.tag)
    changed = [name for name in current
               if any(current[name].arms.get(a) != old[name].arms.get(a) for a in RIVALS)]
    if changed:
        return _report(False, "matched_rival_evidence_required",
                       baseline=baseline.tag, changed_samples=changed)

    missing, failures = {}, []
    for name, row in current.items():
        prior = old[name]
        if row.arms.get(CANDIDATE, {}).get("status") not in ("success", "failed"):
            missing.setdefault(name, []).append("candidate_attempt")
        if row.candidate_failed or (prior.success(CANDIDATE) and not row.success(CANDIDATE)):
            failures.append(name)
        for key in sorted(RETAINED_METRICS):
            if prior.value(key, CANDIDATE) is not None and row.value(key, CANDIDATE) is None:
                missing.setdefault(name, []).append(key)
        alignment = "covered_alignment" if row.scope is Physical else "hybrid_alignment"
        required = set()
        if any(row.value(alignment, a) is not None for a in RIVALS):
            required.add(alignment)
        for key in ("peak_ram", "retired_instructions"):
            if all(row.value(key, a) is not None for a in RIVALS):
                required.add(key)
        if row.weight is not None and any(
                all(row.value(k, a) is not None for k in DIAGNOSTICS) for a in RIVALS):
            required.update(DIAGNOSTICS)
        for key in sorted(required):
            if row.value(key, CANDIDATE) is None and key not in missing.get(name, ()):
                missing.setdefault(name, []).append(key)
    if missing or failures:
        return _report(False, "candidate_evidence_obligations",
                       baseline=baseline.tag, missing=missing, failures=failures)

    axes = {}
    for axis, key, scope, direction in AXES:
        differences = []
        for name, row in current.items():
            if axis == "physical_alignment" and row.scope is not scope:
                continue
            if axis == "synthetic_alignment" and row.scope is Physical:
                continue
            x, y = row.value(key, CANDIDATE), old[name].value(key, CANDIDATE)
            if x is None or y is None:
                continue
            if key == "covered_alignment":
                if row.weight is None:
                    continue
                # Common denominator for the two Ivanka versions and rivals.
                rivals = [row.value(key, a) for a in RIVALS]
                scale = max(100, x, y, *(v for v in rivals if v is not None))
                differences.append(row.weight * (x - y) / scale)
            else:
                differences.append(direction * (x - y))
        axes[axis] = _axis_report(differences)

    # Use the established QMET! operator only if its comparator pair mask is
    # identical. Newly observed diagnostic pairs are not a measured gain.
    objective = CATALOGUE["QMET!"].evaluate(panel)
    previous_objective = CATALOGUE["QMET!"].evaluate(baseline.panel)
    diag = []
    if (objective["pair_mask"] == previous_objective["pair_mask"]
            and objective["value_exact"] is not None
            and previous_objective["value_exact"] is not None):
        diag = [Fraction(objective["value_exact"]) -
                Fraction(previous_objective["value_exact"])]
    axes["diagnostics"] = _axis_report(diag)

    qualifications = {}
    for name, q in CATALOGUE.items():
        if name == "QMET!":
            continue
        before, after = q.evaluate(baseline.panel), q.evaluate(panel)
        qualifications[name] = {
            "previous": before["status"], "current": after["status"],
            "previous_measured_pass": _measured_pass(before),
            "current_measured_pass": _measured_pass(after),
        }
    lost = [name for name, q in qualifications.items()
            if q["previous_measured_pass"] and not q["current_measured_pass"]]
    gained = [name for name, q in qualifications.items()
              if q["previous"] == "fail" and q["current_measured_pass"]]
    gains = [name for name, axis in axes.items() if axis["sign"] == 1]
    losses = [name for name, axis in axes.items() if axis["sign"] == -1]
    details = dict(baseline=baseline.tag, source=source, axes=axes,
                   qualifications=qualifications, gains=gains, losses=losses,
                   gained_qualifications=gained, lost_qualifications=lost)
    if losses or lost:
        return _report(True, "performance_regression", **details)
    if not gains and not gained:
        return _report(True, "no_demonstrated_improvement", **details)
    return {"done": False, "reason": "new_performance_checkpoint",
            "tag_requested": True, **details}
