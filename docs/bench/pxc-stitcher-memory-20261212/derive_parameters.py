#!/usr/bin/env python3
"""Derive the stitcher H/W/T/A bounds from measured evidence, not a host guess.

The design under test chooses a pilot profile from a Stage-0 host sample:

    H = min(10 GB, max(8 GB, ceil(1.25 P)));  W = floor(0.9 H);
    A = max(12 GiB, ceil(1.2 V));             T = max(3600, ceil(1.1 S0) + 900)

This script does not assume that rule.  It computes, from the retained
measurements alone, the interval each parameter must lie in, and asks whether
the interval is empty:

* ``H``: the host peak ``P`` is a lower bound on the container need, so
  ``H > W > P`` is necessary.  The only container observation is a censored
  OOM kill at 4,000,051,200 B, so inflation above the host sample is only
  known to be > 1.007x; it has no measured upper bound.  The 1.53x ratio used
  by the design checks compares a container peak with a *different* input's
  host peak and is an assumption, recorded as such.  Independently, the
  deployed watchdog clamps every requested RSS limit to 4,000,000,000 B,
  below the necessary ``H > P``, so no profile on this input is realizable
  until that ceiling is added to the reviewed change surface.
* ``W``: ``W`` must exceed the exact host peak or the soft guard would have
  fired on the completed Stage-0 trace.  The separation ``H - W`` must cover
  the watchdog's sampling overshoot, computed from the journal's worst
  measured RSS growth over the watchdog's 0.5 s interval.
* ``T``: a sound ``T`` must exceed the measured Stage-0 wall ``S0``, while the
  deployed watchdog clamps every requested wall to 2,400 s.  If the minimum
  sound value exceeds the maximum realizable one, the wall parameter is
  infeasible -- an exact contradiction, not a tuning problem.
* ``A``: ``A`` must exceed the measured address-space peak ``V``; the design's
  1.2 V term does, and the exact trace was one process.

Exit status is 0 when the analysis ran; the verdict is data, never an exit
code.  This script starts nothing and writes only its ``--json-out`` record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs

GB = 1_000_000_000
GIB = 1024 ** 3

# Recorded PX-H292 4 GB container failure (run-penguin-1796717475669981198):
# cgroup memory.peak reached the cap and the kernel OOM-killed the arm, so the
# real container need is strictly greater than the recorded peak.
FAILED_CGROUP_PEAK = 4_000_051_200
FAILED_SAMPLED_RSS = 3_971_538_944

# The benchmark watchdog samples the bound process tree every 0.5 s
# (benchmarks/fail_closed_guard/watch.py:83 ``interval=0.5``).  A soft guard
# below the hard cap is only useful if that sample interval cannot overshoot
# the cap, so the journal's measured growth over 0.5 s is the margin the data
# can justify.
WATCHDOG_INTERVAL_SECONDS = 0.5

DEFAULT_HARD_CAP = 10 * GB


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ceil_div(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    return -(-numerator // denominator)


def load_curve(path: Path) -> list[dict]:
    data = json.loads(Path(path).read_text())
    if not isinstance(data, list) or not data:
        raise SystemExit(f"not a non-empty curve list: {path}")
    return data


def load_journal(path: Path) -> list[tuple[float, int]]:
    samples: list[tuple[float, int]] = []
    with Path(path).open() as handle:
        for line in handle:
            row = json.loads(line)
            samples.append((float(row["t"]), int(row["tree_rss"])))
    if not samples:
        raise SystemExit(f"empty journal: {path}")
    return samples


def max_window_growth(samples: list[tuple[float, int]], window: float) -> dict:
    """Largest RSS increase between any two samples at most ``window`` apart.

    A monotone deque keeps the minimum RSS of the trailing window, so this is
    O(n) and exact: it answers "how far can RSS grow before a sampler that
    fires every ``window`` seconds would see it".
    """
    if window <= 0:
        raise ValueError("window must be positive")
    best = 0
    best_span = None
    dq: deque[int] = deque()
    for i, (t, rss) in enumerate(samples):
        while dq and samples[dq[-1]][1] >= rss:
            dq.pop()
        dq.append(i)
        while t - samples[dq[0]][0] > window:
            dq.popleft()
        growth = rss - samples[dq[0]][1]
        if growth > best:
            best = growth
            best_span = {
                "from_seconds": samples[dq[0]][0],
                "to_seconds": t,
                "from_rss": samples[dq[0]][1],
                "to_rss": rss,
            }
    return {"window_seconds": window, "max_growth_bytes": best, "span": best_span}


def journal_stats(samples: list[tuple[float, int]], windows: tuple[float, ...]) -> dict:
    if len(samples) < 2:
        raise ValueError("a journal needs at least two samples")
    single = max(
        (samples[i][1] - samples[i - 1][1], samples[i][0])
        for i in range(1, len(samples))
    )
    return {
        "samples": len(samples),
        "first_t": samples[0][0],
        "last_t": samples[-1][0],
        "max_single_sample_growth_bytes": single[0],
        "max_single_sample_growth_at_seconds": single[1],
        "max_window_growth": [max_window_growth(samples, w) for w in windows],
    }


def wall_infeasibility(measured_seconds: float, clamp_seconds: int) -> dict:
    """The exact interval a sound integer T must lie in, and whether it is empty.

    The bounded runner trips only when elapsed > T, so for a measured S0 an
    integer T is sound iff T > S0; floor(S0)+1 is the smallest such integer
    (conservative when S0 is an integer).  The deployed watchdog clamps every
    requested wall to ``clamp_seconds``.  A sound T exists iff the lower bound
    does not exceed the upper one.
    """
    if measured_seconds < 0:
        raise ValueError("measured_seconds must be non-negative")
    if clamp_seconds <= 0:
        raise ValueError("clamp_seconds must be positive")
    min_sound = int(measured_seconds) + 1
    feasible = min_sound <= clamp_seconds
    return {
        "measured_seconds": measured_seconds,
        "min_sound_seconds": min_sound,
        "max_realizable_seconds": clamp_seconds,
        "feasible": feasible,
        "deficit_seconds": max(0, min_sound - clamp_seconds),
        "interval": f"[{min_sound}, {clamp_seconds}]" if feasible else "empty",
    }


def derive(
    curve: list[dict],
    exact: dict,
    journal: list[tuple[float, int]],
    arm: dict,
    *,
    watchdog_clamp: int = bs.WATCHDOG_WALL_CLAMP_SECONDS,
    watchdog_rss_clamp: int = bs.WATCHDOG_RSS_CLAMP_BYTES,
    watchdog_interval: float = WATCHDOG_INTERVAL_SECONDS,
    hard_cap: int = DEFAULT_HARD_CAP,
) -> dict:
    """Compute every bound and check from the measurements; no rule is assumed."""
    rows = sorted(curve, key=lambda row: int(row["contigs"]))
    max_curve_rss = max(int(row["sampled_tree_peak_rss_bytes"]) for row in rows)
    max_curve_seconds = max(float(row["elapsed_seconds"]) for row in rows)
    vsz_points = [int(row["sampled_tree_peak_vsz_bytes"]) for row in rows
                  if row.get("sampled_tree_peak_vsz_bytes")]
    max_curve_vsz = max(vsz_points) if vsz_points else None
    full = next(row for row in rows if row["name"] == "stitcher-full")
    full_rss = int(full["sampled_tree_peak_rss_bytes"])
    full_seconds = float(full["elapsed_seconds"])

    p = int(exact["peak_rss"])
    v = int(exact["peak_vsz"])
    s0 = float(exact["stage0_seconds"])

    profile_orig = bs.derive_profile(p, v, s0, rule="orig")
    profile = bs.derive_profile(p, v, s0, rule="corrected")
    h, w, a, t = (profile.hard_limit, profile.soft_limit,
                 profile.address_space, profile.wall_seconds)

    stats = journal_stats(journal, (watchdog_interval, 1.0, 2.0))
    growth = {row["window_seconds"]: row["max_growth_bytes"]
              for row in stats["max_window_growth"]}
    one = growth[watchdog_interval]
    two = 2 * one

    # The design-check inflation ratio: censored container peak over a
    # different input's host peak.  Kept only as an explicit assumption.
    projection = ceil_div(p * FAILED_CGROUP_PEAK, full_rss)
    same_arm_ratio = FAILED_CGROUP_PEAK / FAILED_SAMPLED_RSS

    wall = wall_infeasibility(s0, watchdog_clamp)
    curve_wall = wall_infeasibility(max_curve_seconds, watchdog_clamp)
    curve_reserve_wall = curve_wall["min_sound_seconds"] + bs.DOWNSTREAM_RESERVE_SECONDS
    success = arm.get("success_seconds", {})
    arm_max = float(success.get("max", 0.0))
    arm_failures = int(arm.get("failures", 0))
    arm_total = int(arm.get("successes", 0)) + arm_failures

    checks: list[dict] = []

    def check(name: str, holds: bool, arithmetic: str) -> None:
        checks.append({"check": name, "holds": bool(holds), "arithmetic": arithmetic})

    # H: necessary lower bound, the rule, the cap, and what is (not) covered.
    check("H.exceeds_exact_host_peak", h > p,
          f"H={h} > P={p}; margin={h - p} B ({h / p:.6f}x)")
    check("H.exceeds_censored_container_need", h > FAILED_CGROUP_PEAK,
          f"H={h} > recorded cgroup peak {FAILED_CGROUP_PEAK} "
          f"({h / FAILED_CGROUP_PEAK:.6f}x); the peak is censored, need is greater")
    check("H.covers_assumed_container_projection", h >= projection,
          f"assumed projection ceil({p}*{FAILED_CGROUP_PEAK}/{full_rss})={projection}; "
          f"H={h}; shortfall={projection - h} B")
    check("H.cap_covers_assumed_container_projection", hard_cap >= projection,
          f"cap={hard_cap} vs projection={projection}; margin={hard_cap - projection} B")
    check("H.curve_1.25x_covers_exact_host_peak", ceil_div(max_curve_rss * 5, 4) >= p,
          f"ceil(1.25*max curve P={max_curve_rss})={ceil_div(max_curve_rss * 5, 4)} "
          f"< exact P={p}; shortfall={p - ceil_div(max_curve_rss * 5, 4)} B")
    completed = [row for row in rows if int(row["exit_code"]) == 0]
    monotone = all(
        int(a["sampled_tree_peak_rss_bytes"]) <= int(b["sampled_tree_peak_rss_bytes"])
        for a, b in zip(completed, completed[1:])
    )
    check("H.contig_count_predicts_peak", monotone,
          f"completed curve points {[(int(r['contigs']), int(r['sampled_tree_peak_rss_bytes'])) for r in completed]}: "
          f"monotone={monotone}; exact 544 contigs P={p} vs full 526 P={full_rss} "
          f"is {p / full_rss:.3f}x RSS for "
          f"{int(exact.get('contigs', 544)) / 526 - 1:+.2%} contigs")
    check("H.inflation_has_measured_upper_bound", False,
          f"only lower bounds: same-arm cgroup/sampled={same_arm_ratio:.6f}x "
          f"(censored); cross-input {FAILED_CGROUP_PEAK}/{full_rss}={FAILED_CGROUP_PEAK / full_rss:.6f}x "
          f"is an assumption; no upper bound exists")
    check("H.sufficient_value_provable", False,
          f"no H <= {hard_cap} can be proven sufficient: "
          f"cap/P={hard_cap / p:.6f}x and inflation is unbounded above")

    # W: must beat the exact host peak, and the separation must beat sampling.
    check("W.exceeds_exact_host_peak", w > p,
          f"W={w} > P={p}; margin={w - p} B ({w / p:.6f}x)")
    check("W.covers_assumed_container_projection", w >= projection,
          f"W={w} vs projection={projection}; shortfall={projection - w} B")
    check("W.separation_covers_one_watchdog_interval", h - w >= one,
          f"H-W={h - w} >= max {watchdog_interval}s growth {one} "
          f"({(h - w) / one:.3f}x)" if one else "no growth")
    check("W.separation_covers_two_watchdog_intervals", h - w >= two,
          f"H-W={h - w} vs 2*{one}={two}")
    # These two compare the H cap with the projection: name them for H, not W.
    check("H.cap_minus_projection_covers_one_interval", hard_cap - projection >= one,
          f"cap-projection={hard_cap - projection} >= {one} "
          f"(spare {hard_cap - projection - one} B)")
    check("H.cap_minus_projection_covers_two_intervals", hard_cap - projection >= two,
          f"cap-projection={hard_cap - projection} < {two} "
          f"(short {two - (hard_cap - projection)} B)")
    # W at the cap is floor(0.9*cap), not cap: the 10 GB option covers the
    # assumed projection for H but not for W.  floor(0.9*H) >= projection
    # exactly when H >= ceil(10*projection/9).
    w_at_cap = hard_cap * 9 // 10
    h_for_w = ceil_div(projection * 10, 9)
    check("W.at_10GB_cap_covers_assumed_container_projection",
          w_at_cap >= projection,
          f"W at cap=floor(0.9*{hard_cap})={w_at_cap} vs projection={projection}; "
          f"shortfall={projection - w_at_cap} B")
    check("H.required_for_W_to_cover_assumed_container_projection",
          h_for_w <= hard_cap,
          f"smallest H with floor(0.9*H) >= projection: H={h_for_w}; "
          f"cap={hard_cap}; above cap by {h_for_w - hard_cap} B")
    check("W.rule_is_data_derived", False,
          f"W=floor(0.9*H)={w} is a policy fraction; the journal only requires "
          f"{one} B of separation per {watchdog_interval}s, so the measured data "
          f"does not select 0.9")

    # RSS ceiling: the watchdog clamps any requested RSS limit to RSS_LIMIT
    # exactly as it clamps the wall, so a profile above the ceiling is not
    # realizable even if its arithmetic is sound.
    check("H.realizable_under_watchdog_rss_ceiling", h <= watchdog_rss_clamp,
          f"H={h} vs watchdog RSS ceiling {watchdog_rss_clamp}; "
          f"excess={max(0, h - watchdog_rss_clamp)} B")
    check("W.realizable_under_watchdog_rss_ceiling", w <= watchdog_rss_clamp,
          f"W={w} vs watchdog RSS ceiling {watchdog_rss_clamp}; "
          f"excess={max(0, w - watchdog_rss_clamp)} B")
    check("H.necessary_lower_bound_is_realizable", p < watchdog_rss_clamp,
          f"necessary H > P={p} vs ceiling {watchdog_rss_clamp}: "
          f"P-ceiling={p - watchdog_rss_clamp} B, so no H/W on this input "
          f"is realizable")
    check("H.cap_is_realizable_under_watchdog_rss_ceiling",
          hard_cap <= watchdog_rss_clamp,
          f"cap={hard_cap} vs ceiling {watchdog_rss_clamp}; "
          f"shortfall={hard_cap - watchdog_rss_clamp} B")

    # T: the exact contradiction.
    check("T.covers_stitcher", t >= s0,
          f"T={t} >= S0={s0}")
    check("T.realizable_under_watchdog", t <= watchdog_clamp,
          f"T={t} > watchdog clamp {watchdog_clamp}; shortfall={t - watchdog_clamp} s")
    check("T.sound_T_is_realizable", wall["feasible"],
          f"smallest sound T={wall['min_sound_seconds']} vs max realizable "
          f"{wall['max_realizable_seconds']}: interval {wall['interval']}, "
          f"deficit={wall['deficit_seconds']} s")
    check("T.watchdog_covers_stitcher", watchdog_clamp >= s0,
          f"watchdog={watchdog_clamp} vs S0={s0}; deficit={s0 - watchdog_clamp:.1f} s")
    check("T.curve_stitcher_alone_realizable", curve_wall["feasible"],
          f"full-curve S={max_curve_seconds} -> min sound T={curve_wall['min_sound_seconds']} "
          f"vs clamp {watchdog_clamp}")
    check("T.curve_plus_reserve_realizable", curve_reserve_wall <= watchdog_clamp,
          f"full-curve min sound T={curve_wall['min_sound_seconds']} + reserve "
          f"{bs.DOWNSTREAM_RESERVE_SECONDS} = {curve_reserve_wall} vs clamp {watchdog_clamp}")
    check("T.fixed_design_T_realizable", 3600 <= watchdog_clamp,
          f"design T=3600 vs clamp {watchdog_clamp}")
    check("T.arm_success_max_1.1x_realizable",
          ceil_div(int(round(arm_max * 1000)) * 11, 10_000) <= watchdog_clamp,
          f"arm success max={arm_max}s -> ceil(1.1*S)={ceil_div(int(round(arm_max * 1000)) * 11, 10_000)} "
          f"vs clamp {watchdog_clamp}")
    check("T.fixed_design_T_covers_stage0_allowance", 3600 >= bs.STAGE0_WALL_SECONDS,
          f"design T=3600 vs Stage-0 allowance {bs.STAGE0_WALL_SECONDS} s")

    # A: measured address space.
    curve_a = max(12 * GIB, ceil_div(max_curve_vsz * 6, 5)) if max_curve_vsz else 12 * GIB
    check("A.covers_exact_vsz", a >= v,
          f"A={a} >= V={v} ({a / v:.6f}x)")
    check("A.curve_A_covers_exact_vsz", curve_a >= v,
          f"curve-derived A=max(12GiB,1.2*{max_curve_vsz})={curve_a} vs exact V={v}; "
          f"shortfall={v - curve_a} B")

    failed = [row["check"] for row in checks if not row["holds"]]
    return {
        "generated_by": "derive_parameters.py",
        "policy": {
            "watchdog_wall_clamp_seconds": watchdog_clamp,
            "watchdog_rss_clamp_bytes": watchdog_rss_clamp,
            "watchdog_interval_seconds": watchdog_interval,
            "hard_cap_bytes": hard_cap,
            "stage0_wall_allowance_seconds": bs.STAGE0_WALL_SECONDS,
            "downstream_reserve_seconds": bs.DOWNSTREAM_RESERVE_SECONDS,
        },
        "measured": {
            "curve": {
                "points": len(rows),
                "max_host_peak_rss_bytes": max_curve_rss,
                "max_seconds": max_curve_seconds,
                "max_vsz_bytes": max_curve_vsz,
                "full_host_peak_rss_bytes": full_rss,
                "full_seconds": full_seconds,
            },
            "exact_stage0": {
                "peak_rss_bytes": p,
                "peak_vsz_bytes": v,
                "seconds": s0,
            },
            "journal": stats,
            "arm_wall_times": {
                "successes": arm.get("successes"),
                "failures": arm_failures,
                "failure_share": round(arm_failures / arm_total, 6) if arm_total else None,
                "success_seconds": success,
            },
            "container_arm": {
                "recorded_cgroup_peak_bytes": FAILED_CGROUP_PEAK,
                "sampled_rss_at_kill_bytes": FAILED_SAMPLED_RSS,
                "same_arm_ratio_lower_bound": round(same_arm_ratio, 6),
                "cross_input_ratio_assumed": round(FAILED_CGROUP_PEAK / full_rss, 6),
            },
        },
        "profiles": {
            "orig": profile_orig.as_dict(),
            "corrected": profile.as_dict(),
            "corrected_effective_watchdog_wall": profile.realizable_wall_seconds(),
            "corrected_effective_watchdog_rss": profile.realizable_rss_bytes(),
        },
        "bounds": {
            "H": {
                "necessary_min_exclusive": max(p, FAILED_CGROUP_PEAK),
                "rule": h,
                "policy_cap": hard_cap,
                "max_inflation_covered_by_rule": round(h / p, 6),
                "max_inflation_covered_by_cap": round(hard_cap / p, 6),
                "assumed_projection": projection,
            },
            "W": {
                "necessary_min_exclusive": p,
                "rule": w,
                "sampling_separation_required": one,
                "sampling_max_at_rule_H": h - one,
                "sampling_max_at_cap": hard_cap - one,
                "assumed_projection": projection,
            },
            "T": {
                "measured_stitcher_seconds": s0,
                **wall,
                "reserve_seconds": bs.DOWNSTREAM_RESERVE_SECONDS,
                "min_sound_with_reserve": wall["min_sound_seconds"] + bs.DOWNSTREAM_RESERVE_SECONDS,
                "curve_min_sound": curve_wall["min_sound_seconds"],
                "curve_min_sound_with_reserve": curve_reserve_wall,
            },
            "A": {
                "measured_vsz_bytes": v,
                "rule": a,
                "ratio": round(a / v, 6),
            },
            "RSS_ceiling": {
                "watchdog_clamp": watchdog_rss_clamp,
                "necessary_min_exclusive": p,
                "rule_H": h,
                "rule_W": w,
                "policy_cap": hard_cap,
                "infeasible": p >= watchdog_rss_clamp,
                "deficit_bytes": max(0, p - watchdog_rss_clamp),
            },
        },
        "checks": checks,
        "verdict": {
            "T": ("infeasible_under_deployed_watchdog" if not wall["feasible"]
                  else "feasible"),
            "H": "unprovable_from_host_data",
            "W": "policy_fraction_not_data_derived",
            "A": "derived_and_covers_measured_vsz",
            "RSS_ceiling": ("infeasible_under_deployed_watchdog"
                            if p >= watchdog_rss_clamp else "feasible"),
            "design_as_a_whole": ("infeasible"
                                  if not wall["feasible"]
                                  or p >= watchdog_rss_clamp
                                  else "undecidable_from_host_data"),
            "failing_checks": failed,
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--curve", required=True, type=Path)
    ap.add_argument("--stage0-measure", required=True, type=Path)
    ap.add_argument("--stage0-journal", required=True, type=Path)
    ap.add_argument("--arm-wall", required=True, type=Path)
    ap.add_argument("--watchdog-source", type=Path,
                    help="watchdog.py; verifies the recorded wall clamp")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)

    clamp = bs.WATCHDOG_WALL_CLAMP_SECONDS
    rss_clamp = bs.WATCHDOG_RSS_CLAMP_BYTES
    watchdog_sha = None
    if args.watchdog_source is not None:
        text = args.watchdog_source.read_text()
        match = re.search(r"^DEFAULT_WALL_SECONDS\s*=\s*(\d+)", text, re.M)
        if match is None:
            raise SystemExit(f"no DEFAULT_WALL_SECONDS in {args.watchdog_source}")
        found = int(match.group(1))
        if found != clamp:
            raise SystemExit(
                f"watchdog source says {found} s but bounded_stitcher records {clamp} s"
            )
        rss_match = re.search(r"^RSS_LIMIT\s*=\s*([\d_]+)", text, re.M)
        if rss_match is None:
            raise SystemExit(f"no RSS_LIMIT in {args.watchdog_source}")
        found_rss = int(rss_match.group(1).replace("_", ""))
        if found_rss != rss_clamp:
            raise SystemExit(
                f"watchdog source says RSS limit {found_rss} B but "
                f"bounded_stitcher records {rss_clamp} B"
            )
        watchdog_sha = sha256(args.watchdog_source)

    measure = json.loads(args.stage0_measure.read_text())
    exact = {
        "peak_rss": int(measure["sampled_tree_peak_rss_bytes"]),
        "peak_vsz": int(measure["sampled_tree_peak_vsz_bytes"]),
        "stage0_seconds": float(measure["elapsed_seconds"]),
        "contigs": 544,
    }
    record = derive(
        load_curve(args.curve), exact, load_journal(args.stage0_journal),
        json.loads(args.arm_wall.read_text()), watchdog_clamp=clamp,
        watchdog_rss_clamp=rss_clamp,
    )
    record["inputs"] = {
        "curve": {"path": str(args.curve), "sha256": sha256(args.curve)},
        "stage0_measure": {"path": str(args.stage0_measure),
                           "sha256": sha256(args.stage0_measure)},
        "stage0_journal": {"path": str(args.stage0_journal),
                           "sha256": sha256(args.stage0_journal)},
        "arm_wall": {"path": str(args.arm_wall), "sha256": sha256(args.arm_wall)},
        "watchdog_source": ({"path": str(args.watchdog_source),
                             "sha256": watchdog_sha}
                            if watchdog_sha else None),
    }
    text = json.dumps(record, indent=2) + "\n"
    if args.json_out:
        args.json_out.write_text(text)
    print(json.dumps({
        "verdict": record["verdict"],
        "checks": {
            "hold": sum(row["holds"] for row in record["checks"]),
            "fail": sum(not row["holds"] for row in record["checks"]),
            "total": len(record["checks"]),
        },
        "T": record["bounds"]["T"],
        "H": record["bounds"]["H"],
        "W": record["bounds"]["W"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
