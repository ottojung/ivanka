"""Stateless performance-tag comparison on prevalidated matched panels.

A tag is a scientific source checkpoint, not a full qualification certificate.
No Git mutation or evidence authentication is performed here.
"""
from dataclasses import dataclass
from fractions import Fraction

from benchmarks.qualification_dsl import (CANDIDATE, EvidenceSummary, Panel, Physical, RIVALS,
                                          exact_fraction_from_text, exact_fraction_text, rational)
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
    identity: str | None = None


def _report(done, reason, **details):
    return {"done": done, "reason": reason, "tag_requested": False, **details}


def _measured_pass(report):
    return EvidenceSummary(report)["empirical_pass"]


def _mean(values):
    return sum(values, Fraction()) / len(values) if values else None


# Provisional practical deadbands for tag decisions ONLY. Never use in Q.
# Resource floors are conservative operational defaults, not measured noise.
PRACTICAL = {"physical_alignment": Fraction(1, 10000),
             "synthetic_alignment": Fraction(1),
             "diagnostics": Fraction(1, 1000)}
RESOURCE_FLOORS = {"ram": Fraction(4096), "instructions": Fraction(1000)}
RESOURCE_RELATIVE = {"ram": Fraction(1, 100), "instructions": Fraction(1, 1000)}


def _axis_report(differences, tolerance, *, calibration):
    mean = _mean(differences)
    return {"pairs": len(differences), "mean_advantage_exact": exact_fraction_text(mean) if mean is not None else None,
            "tolerance_exact": exact_fraction_text(tolerance), "calibration": calibration,
            "sign": (mean > tolerance) - (mean < -tolerance) if mean is not None else None}


def _resource_tolerance(axis, baselines, repeat_noise):
    if not baselines:
        return RESOURCE_FLOORS[axis], "no_comparable_measurements", {}
    spans = repeat_noise.get(axis, {})
    observed = {}
    for name in baselines:
        if name in spans:
            value = rational(spans[name])
            if value < 0:
                raise ValueError("negative repeat noise")
            observed[name] = value
    # Known repeat variation is never discarded because other cases lack
    # repeats. Missing cases retain an explicitly provisional deadband.
    tolerances = {name: max(RESOURCE_FLOORS[axis], RESOURCE_RELATIVE[axis] * value,
                            observed.get(name, 0))
                  for name, value in baselines.items()}
    calibration = ("repeat_span_and_practical_floor" if len(observed) == len(baselines)
                   else "partial_repeat_span_and_provisional_floor" if observed
                   else "provisional_not_empirically_calibrated")
    return _mean(list(tolerances.values())), calibration, tolerances

def check_performance_tag(panel, source, baseline, *, repeat_noise=None, identity=None):
    """A meaningful Pareto improvement over the latest verified performance tag.

    Compare both versions with the same manifest and immutable rival values.
    Keep every previously measured candidate observation; no incomplete
    replacement panel may earn a tag. A newly available metric is not itself
    an improvement. Unknown comparison inputs request investigation, not a tag.
    """
    if not source or baseline is None or not baseline.tag or not baseline.source:
        return _report(False, "verified_current_source_and_tag_baseline_required")
    if source == baseline.source:
        # A live tag binds an exact measured image, not only a Git commit.
        # Source-only prevalidated panels retain their provisional behavior.
        if identity is not None or baseline.identity is not None:
            if identity is None or baseline.identity is None or identity != baseline.identity:
                return _report(False, "same_source_image_binding_unresolved",
                               baseline=baseline.tag, identity=identity,
                               baseline_identity=baseline.identity)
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

    repeat_noise = repeat_noise or {}
    axes, spikes = {}, []
    for axis, key, scope, direction in AXES:
        differences, baselines = [], {}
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
                baselines[name] = y
        if axis in RESOURCE_FLOORS:
            tolerance, calibration, per_sample = _resource_tolerance(axis, baselines, repeat_noise)
            for name, delta in zip(baselines, differences, strict=True):
                # Aggregate savings remain the objective. Prevent a large
                # localized regression from hiding inside the aggregate deadband.
                cap = max(Fraction(1, 20) * baselines[name], 5 * per_sample[name])
                if -delta > cap:
                    spikes.append({"axis": axis, "sample": name,
                                   "regression_exact": exact_fraction_text(-delta),
                                   "limit_exact": exact_fraction_text(cap)})
        else:
            tolerance, calibration = PRACTICAL[axis], "practical_threshold"
        axes[axis] = _axis_report(differences, tolerance, calibration=calibration)

    # Use the established QMET! operator only if its comparator pair mask is
    # identical. Newly observed diagnostic pairs are not a measured gain.
    objective = CATALOGUE["QMET!"].evaluate(panel)
    previous_objective = CATALOGUE["QMET!"].evaluate(baseline.panel)
    diag = []
    if (objective["pair_mask"] == previous_objective["pair_mask"]
            and objective["value_exact"] is not None
            and previous_objective["value_exact"] is not None):
        diag = [exact_fraction_from_text(objective["value_exact"]) -
                exact_fraction_from_text(previous_objective["value_exact"])]
    axes["diagnostics"] = _axis_report(diag, PRACTICAL["diagnostics"],
                                       calibration="practical_threshold")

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
                   gained_qualifications=gained, lost_qualifications=lost,
                   resource_spikes=spikes)
    if losses or lost or spikes:
        return _report(True, "performance_regression", **details)
    # Qualification crossings remain informative, but must not create a tag
    # solely because noisy measurements crossed a strict numerical boundary.
    if not gains:
        return _report(True, "no_demonstrated_improvement", **details)
    return {"done": False, "reason": "new_performance_checkpoint",
            "tag_requested": True, **details}
