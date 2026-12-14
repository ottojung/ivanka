#!/usr/bin/env python3
"""Reconcile the corrected stitcher profile against all measured evidence.

The corrected rule in ``bounded_stitcher.derive_profile(rule="corrected")``
is checked against three independent sources:

* the measured 20/50/100/full frozen-stitcher curve (host sampled RSS/VSZ and
  wall time per point);
* the recorded PX-H292 4 GB container failure (a censored lower bound: the
  cgroup peak equals the cap and the kernel OOM-killed the arm);
* the completed exact-input Stage-0 run (544-contig input, peak RSS/VSZ and
  wall), including the watchdog's hard 2400 s wall clamp.

Every number is re-derived from the source data; nothing is copied from the
design document.  Exit status is 0 when the analysis ran: the verdict is data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs

GB = 1_000_000_000
GIB = 1024 ** 3

# Recorded PX-H292 container failure: cgroup memory.peak hit the 4 GB ceiling
# and the kernel OOM-killed the arm, so >4 GB is proven necessary.
FAILED_CGROUP_PEAK = 4_000_051_200
FAILED_SAMPLED_RSS = 3_971_538_944
FAILED_EXIT = 247

# Only measured VSZ on the scaling curve (completed 100-contig run).
MEASURED_VSZ_100 = 10_282_639_360

# Completed exact-input Stage-0 attempt 3 (evidence/stage0-exact-544-attempt3).
EXACT_INPUT = {
    "name": "stage0-exact-544-attempt3",
    "contigs": 544,
    "input_sha256": "088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61",
    "sampled_peak_rss": 6_451_040_256,
    "sampled_peak_vsz": 22_914_629_632,
    "elapsed_seconds": 2685.2,
    "exit_code": 0,
    "stitched_sha256": "d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe",
    "stitched_contigs": 76,
}

# Watchdog hard clamp at ivanka main b1cd48b0 (watchdog.py:32,904;
# watchdog_contract.py:118; copy_overlay.py:440).
WATCHDOG_WALL_CLAMP = bs.WATCHDOG_WALL_CLAMP_SECONDS
# Downstream reserve used by the corrected T rule (bounded_stitcher).
RESERVE = bs.DOWNSTREAM_RESERVE_SECONDS


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_curve(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    if not isinstance(data, list) or not data:
        raise SystemExit(f"not a non-empty curve list: {path}")
    return data


def profile_row(name: str, contigs: int, p: int, v: int | None, s0: float) -> dict:
    orig = bs.derive_profile(p, v, s0, rule="orig")
    corr = bs.derive_profile(p, v, s0, rule="corrected")
    return {
        "name": name,
        "contigs": contigs,
        "sampled_peak_rss": p,
        "sampled_peak_vsz": v,
        "elapsed_seconds": round(s0, 3),
        "orig": orig.as_dict(),
        "corrected": corr.as_dict(),
        "corrected_effective_watchdog_wall": corr.realizable_wall_seconds(),
        "corrected_wall_clamped": corr.wall_seconds > WATCHDOG_WALL_CLAMP,
        "orig_H_over_known_need": round(orig.hard_limit / FAILED_CGROUP_PEAK, 3),
        "corrected_H_over_known_need": round(corr.hard_limit / FAILED_CGROUP_PEAK, 3),
        "corrected_W_over_known_need": round(corr.soft_limit / FAILED_CGROUP_PEAK, 3),
        "corrected_H_over_host_peak": round(corr.hard_limit / p, 3),
        "corrected_W_over_host_peak": round(corr.soft_limit / p, 3),
        "corrected_A_over_measured_vsz": (
            round(corr.address_space / v, 3) if v else None
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", required=True, type=Path)
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    curve = load_curve(args.curve)
    rows = [
        profile_row(
            row["name"],
            int(row["contigs"]),
            int(row["sampled_tree_peak_rss_bytes"]),
            row.get("sampled_tree_peak_vsz_bytes"),
            float(row["elapsed_seconds"]),
        )
        for row in curve
    ]
    full_host_peak = next(
        int(row["sampled_tree_peak_rss_bytes"])
        for row in curve if row["name"] == "stitcher-full"
    )
    exact = profile_row(
        EXACT_INPUT["name"],
        EXACT_INPUT["contigs"],
        EXACT_INPUT["sampled_peak_rss"],
        EXACT_INPUT["sampled_peak_vsz"],
        EXACT_INPUT["elapsed_seconds"],
    )

    # Watchdog reconciliation for the exact input: the pilot wall must cover
    # the measured stitcher plus a downstream reserve, but the watchdog clamps
    # every requested wall to 2400 s unless that clamp is changed.
    requested = exact["corrected"]["wall_seconds"]
    s0 = EXACT_INPUT["elapsed_seconds"]
    # ceil(S0) + reserve: S0 has millisecond precision, so truncating it
    # would understate the wall the stitcher itself needs.
    s0_millis = int(round(s0 * 1000))
    required_wall = -(-s0_millis // 1000) + RESERVE
    effective = min(requested, WATCHDOG_WALL_CLAMP)
    watchdog = {
        "requested_wall_seconds": requested,
        "watchdog_clamp_seconds": WATCHDOG_WALL_CLAMP,
        "effective_wall_seconds": effective,
        "clamped": requested > WATCHDOG_WALL_CLAMP,
        "measured_stitcher_seconds": s0,
        "downstream_reserve_seconds": RESERVE,
        "required_wall_seconds": required_wall,
        "deficit_seconds": max(0, required_wall - effective),
        "stitcher_deficit_seconds": max(0, -(-s0_millis // 1000) - effective),
        "measured_over_effective_wall": round(s0 / effective, 3),
    }

    # If the historical container/host ratio observed on the failed arm is
    # applied to the exact host peak, what H would that imply?  This is an
    # assumption, not a measurement: the two were different inputs.
    inflation = FAILED_CGROUP_PEAK / full_host_peak
    implied_container_need = -(-EXACT_INPUT["sampled_peak_rss"] * FAILED_CGROUP_PEAK
                               // full_host_peak)
    inflation_row = {
        "observed_container_over_host": round(inflation, 3),
        "assumption": "container need scales like the failed arm's cgroup peak "
                      "over the full-curve host peak; different inputs, so this "
                      "is an assumption, not a measurement",
        "implied_container_need_bytes": implied_container_need,
        "corrected_H_covers_implied": exact["corrected"]["hard_limit"] >= implied_container_need,
        "corrected_W_covers_implied": exact["corrected"]["soft_limit"] >= implied_container_need,
    }

    checks: list[dict] = []

    def check(name: str, holds: bool, detail: str) -> None:
        checks.append({"check": name, "holds": holds, "detail": detail})

    check(
        "corrected_H_never_below_8GB_default",
        all(r["corrected"]["hard_limit"] >= 8 * GB for r in rows),
        "corrected H at every curve point: "
        + str(sorted({r["corrected"]["hard_limit"] for r in rows})),
    )
    check(
        "corrected_H_at_least_2x_nominal_4GB_cap",
        all(r["corrected"]["hard_limit"] >= 2 * 4_000_000_000 for r in rows),
        f"corrected H at every curve point: "
        f"{sorted({r['corrected']['hard_limit'] for r in rows})} vs nominal "
        f"2*4,000,000,000 = {2 * 4_000_000_000}",
    )
    # The recorded cgroup peak is 4,000,051,200 B (> the nominal cap), so the
    # exact 2x statement is false even though the rounded ratio displays 2.00.
    check(
        "corrected_H_at_least_2x_censored_container_need",
        all(r["corrected"]["hard_limit"] >= 2 * FAILED_CGROUP_PEAK for r in rows),
        f"corrected H={sorted({r['corrected']['hard_limit'] for r in rows})} vs "
        f"2*{FAILED_CGROUP_PEAK} = {2 * FAILED_CGROUP_PEAK}; exact ratio "
        f"{min(r['corrected']['hard_limit'] for r in rows) / FAILED_CGROUP_PEAK:.6f}x",
    )
    check(
        "orig_H_at_least_2x_known_container_need",
        all(r["orig"]["hard_limit"] >= 2 * FAILED_CGROUP_PEAK for r in rows),
        f"orig H at every curve point: "
        f"{sorted({r['orig']['hard_limit'] for r in rows})} vs "
        f"2*{FAILED_CGROUP_PEAK} = {2 * FAILED_CGROUP_PEAK}",
    )
    check(
        "exact_input_corrected_W_covers_observed_host_peak",
        exact["corrected"]["soft_limit"] > EXACT_INPUT["sampled_peak_rss"],
        f"W={exact['corrected']['soft_limit']} vs host peak "
        f"{EXACT_INPUT['sampled_peak_rss']} (margin "
        f"{exact['corrected']['soft_limit'] - EXACT_INPUT['sampled_peak_rss']} B)",
    )
    check(
        "exact_input_corrected_A_covers_observed_vsz",
        exact["corrected"]["address_space"] > EXACT_INPUT["sampled_peak_vsz"],
        f"A={exact['corrected']['address_space']} vs host VSZ "
        f"{EXACT_INPUT['sampled_peak_vsz']} (margin "
        f"{exact['corrected']['address_space'] - EXACT_INPUT['sampled_peak_vsz']} B)",
    )
    check(
        "corrected_T_realizable_under_watchdog_clamp",
        not watchdog["clamped"],
        f"requested T={requested} s but the watchdog clamps wall to "
        f"{WATCHDOG_WALL_CLAMP} s (ivanka main b1cd48b0); effective "
        f"{effective} s",
    )
    check(
        "watchdog_clamp_covers_measured_stitcher",
        effective >= s0,
        f"effective wall {effective} s vs measured stitcher {s0} s "
        f"(deficit {watchdog['stitcher_deficit_seconds']} s)",
    )
    check(
        "watchdog_clamp_covers_stitcher_plus_reserve",
        effective >= required_wall,
        f"effective wall {effective} s vs required {required_wall} s "
        f"(deficit {watchdog['deficit_seconds']} s)",
    )
    check(
        "corrected_H_covers_assumed_container_inflation",
        inflation_row["corrected_H_covers_implied"],
        f"implied container need {implied_container_need} B at "
        f"{inflation:.2f}x host peak vs H={exact['corrected']['hard_limit']} B "
        f"(assumption, not a measurement)",
    )
    check(
        "curve_T_covers_full_point",
        all(r["corrected_effective_watchdog_wall"] >= r["elapsed_seconds"]
            for r in rows),
        "effective (clamped) T vs measured wall at every curve point: "
        + str([(r["name"], r["elapsed_seconds"], r["corrected_effective_watchdog_wall"])
               for r in rows]),
    )

    result = {
        "curve_source": str(args.curve),
        "curve_sha256": sha256(args.curve),
        "recorded_failure": {
            "cgroup_peak": FAILED_CGROUP_PEAK,
            "sampled_rss": FAILED_SAMPLED_RSS,
            "exit": FAILED_EXIT,
        },
        "measured_vsz_100": MEASURED_VSZ_100,
        "exact_input": {**EXACT_INPUT, **exact},
        "watchdog": watchdog,
        "container_inflation": inflation_row,
        "curve_rows": rows,
        "checks": checks,
        "verdict": {
            "holds": [c["check"] for c in checks if c["holds"]],
            "fails": [c["check"] for c in checks if not c["holds"]],
        },
    }
    text = json.dumps(result, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
