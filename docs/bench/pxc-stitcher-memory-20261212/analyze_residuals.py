#!/usr/bin/env python3
"""Re-derive the numeric residuals of the corrected stitcher profile.

The corrected rule is validated against the measured curve and the completed
exact-input Stage-0 in REPORT.md.  This script turns the remaining gaps into
data so they cannot drift from the prose:

* the fallback profile (returned for an incomplete Stage 0) compared with the
  exact-input measurement it would be used on;
* the Stage-0 wall rounding in ``T``;
* the treatment of a zero address-space measurement;
* the watchdog wall clamp compared with the requested ``T``.

Exit status is 0 when the analysis ran; the verdict is data, not an exit code.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs
import reconcile_profile as rp

EXACT = rp.EXACT_INPUT
EXACT_RSS = EXACT["sampled_peak_rss"]
EXACT_VSZ = EXACT["sampled_peak_vsz"]
EXACT_SECONDS = EXACT["elapsed_seconds"]


def documented_wall(seconds: float) -> int:
    """The rule as written: T=max(3600, ceil(1.1*S0)+900)."""
    return max(3600, math.ceil(seconds * 11 / 10) + bs.DOWNSTREAM_RESERVE_SECONDS)


def fallback_residual() -> dict:
    fb = bs.DEFAULT_PROFILE
    return {
        "profile": fb.as_dict(),
        "exact_input": {
            "peak_rss": EXACT_RSS,
            "peak_vsz": EXACT_VSZ,
            "stage0_seconds": EXACT_SECONDS,
        },
        "A_over_exact_vsz": round(fb.address_space / EXACT_VSZ, 6),
        "W_over_exact_rss": round(fb.soft_limit / EXACT_RSS, 6),
        "H_over_exact_rss": round(fb.hard_limit / EXACT_RSS, 6),
        "covers_exact_host_rss": fb.hard_limit > EXACT_RSS,
        "soft_covers_exact_host_rss": fb.soft_limit > EXACT_RSS,
        "covers_exact_host_vsz": fb.address_space > EXACT_VSZ,
        "address_space_shortfall": EXACT_VSZ - fb.address_space,
    }


def wall_rounding_residual() -> dict:
    """Worst under-prediction of T caused by truncating S0 before 1.1x."""
    worst = None
    differing = 0
    for tenths in range(1000, 60001):
        seconds = tenths / 10
        implemented = bs.derive_profile(1_000_000_000, 1_000_000_000,
                                        seconds).wall_seconds
        expected = documented_wall(seconds)
        if implemented == expected:
            continue
        differing += 1
        delta = implemented - expected
        if worst is None or delta < worst["delta_seconds"]:
            worst = {
                "stage0_seconds": seconds,
                "implemented_T": implemented,
                "documented_T": expected,
                "delta_seconds": delta,
            }
    return {
        "sweep": "S0 = 100.0 .. 6000.0 s in 0.1 s steps",
        "points_where_T_differs": differing,
        "worst": worst,
        "exact_input": {
            "stage0_seconds": EXACT_SECONDS,
            "implemented_T": bs.derive_profile(
                EXACT_RSS, EXACT_VSZ, EXACT_SECONDS).wall_seconds,
            "documented_T": documented_wall(EXACT_SECONDS),
        },
    }


def zero_vsz_residual() -> dict:
    """A zero VSZ is treated as a present measurement instead of missing."""
    result: dict = {"derive_profile": None, "derive_or_fallback": None}
    try:
        profile = bs.derive_profile(1_000_000_000, 0, 100.0)
        result["derive_profile"] = profile.as_dict()
    except ValueError as exc:
        result["derive_profile"] = {"raised": str(exc)}
    try:
        profile = bs.derive_or_fallback(1_000_000_000, 0, 100.0)
        result["derive_or_fallback"] = {
            "profile": profile.as_dict(),
            "equals_default": profile == bs.DEFAULT_PROFILE,
        }
    except ValueError as exc:
        result["derive_or_fallback"] = {"raised": str(exc)}
    result["zero_vsz_treated_as_measured"] = (
        isinstance(result["derive_or_fallback"], dict)
        and "profile" in result["derive_or_fallback"]
        and not result["derive_or_fallback"]["equals_default"]
    )
    return result


def watchdog_residual() -> dict:
    requested = bs.derive_profile(EXACT_RSS, EXACT_VSZ, EXACT_SECONDS).wall_seconds
    effective = min(requested, bs.WATCHDOG_WALL_CLAMP_SECONDS)
    required = math.ceil(EXACT_SECONDS) + bs.DOWNSTREAM_RESERVE_SECONDS
    return {
        "requested_T": requested,
        "watchdog_clamp": bs.WATCHDOG_WALL_CLAMP_SECONDS,
        "effective_T": effective,
        "measured_stitcher_ceil_seconds": math.ceil(EXACT_SECONDS),
        "downstream_reserve_seconds": bs.DOWNSTREAM_RESERVE_SECONDS,
        "deficit_vs_stitcher": effective - math.ceil(EXACT_SECONDS),
        "deficit_vs_stitcher_plus_reserve": effective - required,
        "realizable": requested <= bs.WATCHDOG_WALL_CLAMP_SECONDS,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    result = {
        "exact_input_source": "reconcile_profile.EXACT_INPUT (completed Stage-0 attempt 3)",
        "fallback": fallback_residual(),
        "wall_rounding": wall_rounding_residual(),
        "zero_vsz": zero_vsz_residual(),
        "watchdog": watchdog_residual(),
    }
    residuals = {
        "fallback_A_below_exact_vsz": not result["fallback"]["covers_exact_host_vsz"],
        "T_truncates_stage0_seconds": (
            result["wall_rounding"]["points_where_T_differs"] > 0
        ),
        "zero_vsz_is_not_a_measurement": (
            result["zero_vsz"]["zero_vsz_treated_as_measured"]
        ),
        "watchdog_clamp_below_requested_T": not result["watchdog"]["realizable"],
    }
    result["residuals_present"] = [k for k, v in residuals.items() if v]
    result["residuals_resolved"] = [k for k, v in residuals.items() if not v]
    text = json.dumps(result, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
