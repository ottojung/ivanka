"""Public numeric MiCall diagnostics from source-authenticated case records."""
import math
import re

from .public_metrics import CATALOG
from benchmarks.kernel_accounting.public import values as kernel_values


def numeric(values):
    return {
        key: value for key, value in values.items()
        if key in CATALOG and type(value) in (int, float)
        and math.isfinite(value) and value >= 0
    }


def synthetic(arm):
    details = arm.get("diagnostics") or {}
    sam = (details.get("mapping") or {}).get("values") or {}
    csv = (details.get("micall_csv") or {}).get("values") or {}
    values = dict(sam)
    values.update(csv)
    if "soft_clips_count" in csv:
        values["nuc_soft_clips_count"] = csv["soft_clips_count"]
    if arm.get("status") == "success":
        values.update(kernel_values(arm.get("kernel_accounting")))
    return numeric(values)


def physical(arm):
    values = (arm.get("metrics") or {}).get("diagnostics") or {}
    data = values.get("values") or {}
    result = dict(data)
    if "soft_clips_count" in data:
        result["nuc_soft_clips_count"] = data["soft_clips_count"]
    if arm.get("exit_code") == 0:
        result.update(kernel_values(arm.get("kernel_accounting")))
    return numeric(result)


def validate_sample(sample, tools):
    """Reject fabricated or identifying per-case diagnostic evidence."""
    expected = set(tools)
    diagnostics = sample.get("diagnostics")
    profiles = sample.get("exact_profiles")
    if diagnostics is None and profiles is None:
        return
    if (not isinstance(diagnostics, dict)
            or set(diagnostics) != expected
            or not isinstance(profiles, dict)
            or set(profiles) - expected):
        raise ValueError("case metric tool identities do not match")
    for tool, values in diagnostics.items():
        if not isinstance(values, dict) or set(values) - set(CATALOG):
            raise ValueError("unknown per-case diagnostic measurement")
        for key, val in values.items():
            if (type(val) not in (float, int) or not math.isfinite(val)
                    or (val < 0 and key != "useful_reconstruction_regret")):
                raise ValueError("invalid per-case diagnostic number")
    validate_exact_profiles(sample, tools)


def validate_exact_profiles(sample, tools):
    """Check exported profiles against their own published scalar statistics.

    Unlike validate_sample, this also accepts neutral PX diagnostic metadata.
    No profiles or absent measurements are invented by this check.
    """
    profiles = sample.get("exact_profiles", {})
    if not isinstance(profiles, dict) or set(profiles) - set(tools):
        raise ValueError("invalid exact profile tool roster")
    diagnostics = sample.get("diagnostics", {})
    for tool, profile in profiles.items():
        if (not isinstance(profile, dict)
                or any(not re.fullmatch("[a-f0-9]{64}",
                                    profile.get(key, "")) for key in (
                    "implementation_sha256", "selected_sequence_sha256",
                    "coverage_csv_sha256"))
                or type(profile.get("selected_length")) is not int
                or profile["selected_length"] < 1):
            raise ValueError("invalid exact-coverage provenance")
        from .exact_cache import SOURCE_SHA256
        if profile["implementation_sha256"] != SOURCE_SHA256:
            raise ValueError("unpinned exact-coverage implementation")
        for key in ("full_span", "inner_70"):
            series = profile.get(key)
            if (not isinstance(series, list) or not 1 <= len(series) <= 64
                    or any(type(x) not in (int, float)
                           or not math.isfinite(x) or x < 0
                           for x in series)):
                raise ValueError("invalid exact coverage positional profile")

        if (tool in sample.get("failures", []) or
                (sample.get("score", {}).get(tool) is None and
                 sample.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score") is None)):
            raise ValueError("exact coverage on an unmeasured arm")
        length = profile["selected_length"]
        step = (length + 63) // 64
        widths = [min(step, length - i) for i in range(0, length, step)]
        if any(len(profile[k]) != len(widths) for k in ("full_span", "inner_70")):
            raise ValueError("exact coverage bin count differs from length")
        if any(inner > full for inner, full in zip(profile["inner_70"], profile["full_span"])):
            raise ValueError("exact coverage interior exceeds full profile")
        for track, series in (("exact_coverage", "full_span"),
                              ("exact_coverage_overlapped", "inner_70")):
            _validate_exact_track(diagnostics.get(tool, {}), track, profile[series], widths)


def _validate_exact_track(metrics, track, series, widths):
    length = sum(widths)
    def value(name):
        val = metrics.get(track + "_" + name)
        if type(val) not in (int, float) or not math.isfinite(val) or val < 0:
            raise ValueError("missing or invalid exact coverage statistic")
        return val
    if value("length") != length:
        raise ValueError("exact coverage statistic length differs")
    zeros, longest = value("zero_count"), value("longest_zero_run")
    if (type(zeros) is not int or type(longest) is not int
            or not 0 <= longest <= zeros <= length):
        raise ValueError("invalid exact coverage zero counts")
    mean = math.fsum(v * width for v, width in zip(series, widths)) / length
    for name, expected in (("mean", mean), ("zero_fraction", zeros / length),
                           ("breadth_ge_1", 1 - zeros / length)):
        if not math.isclose(value(name), expected, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("exact coverage statistic differs from profile: " + name)
    breadth = [1.0] + [value("breadth_ge_" + str(k)) for k in (1, 3, 10, 100)]
    if any(b > a + 1e-12 for a, b in zip(breadth, breadth[1:])):
        raise ValueError("exact coverage breadth order differs")
