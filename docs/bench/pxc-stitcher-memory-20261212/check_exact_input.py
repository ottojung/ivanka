#!/usr/bin/env python3
"""Exact-input checks that complement analyze_design.py's curve checks.

analyze_design.py re-derives the design rules from the measured
20/50/100/full stitcher curve.  This script records the checks that need
the completed exact-input Stage-0 attempt 3 as well: profile/implementation
agreement, journal integrity, Stage-0 address-space censoring, watchdog
realizability of T, and the (assumed, not measured) container-inflation
projection.  Each check is emitted as ``holds: true/false`` with its detail;
nothing here is a pass by exit code.

Inputs are read-only evidence files; this script starts nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs

GIB = 1024 ** 3
GB = 1_000_000_000

# Recorded PX-H292 4 GB container failure (cgroup peak was censored at the cap).
FAILED_CGROUP_PEAK = 4_000_051_200
# Measured 100-contig VSZ from the scaling curve (the only curve point with V).
MEASURED_VSZ_100 = 10_282_639_360
# The preserved 9 GiB address-space attempt aborted at this RSS.
ABORT9_RSS = 2_725_310_464


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def journal_peaks(path: Path) -> tuple[int, int, int, float]:
    peak_rss = peak_vsz = 0
    samples = 0
    last_t = 0.0
    with path.open() as handle:
        for line in handle:
            row = json.loads(line)
            samples += 1
            last_t = float(row["t"])
            peak_rss = max(peak_rss, int(row["tree_rss"]))
            peak_vsz = max(peak_vsz, int(row["tree_vsz"]))
    return peak_rss, peak_vsz, samples, last_t


def fasta_shape(path: Path) -> tuple[int, int]:
    headers = bases = 0
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            headers += 1
        elif line.strip():
            bases += len(line.strip())
    return headers, bases


def container_projection(host_peak: int, curve: list[dict],
                         cgroup_peak: int = FAILED_CGROUP_PEAK) -> dict:
    """Project the container need by pairing the one censored peak with every
    measured host peak.

    There is exactly one container observation (the PX-H292 arm OOM-killed at
    its 4 GB cap) and it belongs to a different input.  The measured host peak
    is not monotone in contig count, so the assumed container/host ratio is not
    identifiable: report the projection for every pairing instead of presenting
    one arbitrary choice as the value.
    """
    rows = []
    for point in curve:
        host = int(point["sampled_tree_peak_rss_bytes"])
        rows.append({
            "curve_point": str(point["name"]),
            "contigs": int(point["contigs"]),
            "host_peak_rss_bytes": host,
            "container_over_host_assumed": cgroup_peak / host,
            "projected_container_need_bytes": -(-host_peak * cgroup_peak // host),
        })
    values = [row["projected_container_need_bytes"] for row in rows]
    return {
        "cgroup_peak_bytes": cgroup_peak,
        "basis": "censored PX-H292 cgroup peak over each measured curve host peak",
        "identifiable": min(values) == max(values),
        "rows": rows,
        "min_projected_container_need_bytes": min(values),
        "max_projected_container_need_bytes": max(values),
    }


def cap_coverage(projection: int, cap: int = 10 * GB) -> dict:
    """Exact arithmetic for the 10 GB H cap and the W it implies (0.9 H).

    ``floor(0.9 H) >= projection`` exactly when
    ``H >= ceil(10 * projection / 9)``, which is the smallest cap change that
    would let W cover the assumed projection.
    """
    w_at_cap = cap * 9 // 10
    h_for_w = -(-projection * 10 // 9)
    return {
        "H_cap_bytes": cap,
        "W_at_H_cap_bytes": w_at_cap,
        "projection_bytes": projection,
        "H_margin_over_projection_bytes": cap - projection,
        "W_shortfall_at_H_cap_bytes": projection - w_at_cap,
        "smallest_H_for_W_to_cover_projection_bytes": h_for_w,
        "H_for_W_above_cap_bytes": h_for_w - cap,
    }


def peak_by_contig(curve: list[dict], exact_contigs: int | None = None,
                   exact_peak: int | None = None) -> dict:
    """Record the sampled peak against contig count, exact input included.

    Contig count does not identify the workload.  This reports every pair of
    points where more contigs used less memory, so the property is measured
    from the data instead of asserted.
    """
    rows = [{
        "source": str(point["name"]),
        "contigs": int(point["contigs"]),
        "peak_rss_bytes": int(point["sampled_tree_peak_rss_bytes"]),
    } for point in curve if int(point.get("exit_code", 0)) == 0]
    excluded = [str(point["name"]) for point in curve
                if int(point.get("exit_code", 0)) != 0]
    if exact_peak is not None:
        rows.append({
            "source": "exact-input-stage0",
            "contigs": int(exact_contigs),
            "peak_rss_bytes": int(exact_peak),
        })
    rows.sort(key=lambda row: (row["contigs"], row["source"]))
    inversions = [{
        "lower_contigs": a["contigs"],
        "lower_peak_bytes": a["peak_rss_bytes"],
        "higher_contigs": b["contigs"],
        "higher_peak_bytes": b["peak_rss_bytes"],
    } for index, a in enumerate(rows) for b in rows[index + 1:]
        if b["contigs"] > a["contigs"]
        and b["peak_rss_bytes"] < a["peak_rss_bytes"]]
    return {
        "rows": rows,
        "excluded_nonzero_exit": excluded,
        "monotone": not inversions,
        "inversions": inversions,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", required=True, type=Path)
    ap.add_argument("--stage0-summary", required=True, type=Path)
    ap.add_argument("--measure", required=True, type=Path)
    ap.add_argument("--journal", required=True, type=Path)
    ap.add_argument("--stitched", required=True, type=Path)
    ap.add_argument("--expected-curve-sha256", required=True)
    ap.add_argument("--expected-input-sha256", required=True)
    ap.add_argument("--expected-stitched-sha256", required=True)
    ap.add_argument("--exact-input", type=Path,
                    help="optional retained 544-contig input to hash and verify")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    curve = json.loads(args.curve.read_text())
    summary = json.loads(args.stage0_summary.read_text())
    measure = json.loads(args.measure.read_text())
    attempt3 = summary["attempt3"]
    applied = summary["applied_profiles_attempt3"]

    p = int(measure["sampled_tree_peak_rss_bytes"])
    v = int(measure["sampled_tree_peak_vsz_bytes"])
    s0 = float(measure["elapsed_seconds"])

    orig = bs.derive_profile(p, v, s0, rule="orig")
    corrected = bs.derive_profile(p, v, s0, rule="corrected")
    j_rss, j_vsz, j_samples, j_last_t = journal_peaks(args.journal)
    contigs, bases = fasta_shape(args.stitched)
    stitched_sha = sha256(args.stitched)
    curve_sha = sha256(args.curve)

    # The one observed container/host ratio (different input, thus assumed).
    # The measured host peak is not monotone in contig count, so one chosen
    # denominator is not identifiable: record every pairing.
    projection = container_projection(p, curve)
    full = next(row for row in curve if row["name"] == "stitcher-full")
    full_host_peak = int(full["sampled_tree_peak_rss_bytes"])
    inflation = FAILED_CGROUP_PEAK / full_host_peak
    # Conservative (ceiling) projection in exact integer arithmetic.
    projected_container_need = next(
        row["projected_container_need_bytes"] for row in projection["rows"]
        if row["curve_point"] == "stitcher-full")
    coverage = cap_coverage(projected_container_need)
    peaks = peak_by_contig(curve, exact_contigs=544, exact_peak=p)

    checks: list[dict] = []

    def check(name: str, holds: bool, detail: str) -> None:
        checks.append({"check": name, "holds": holds, "detail": detail})

    check("curve_sha256_matches_recorded",
          curve_sha == args.expected_curve_sha256,
          f"curve {args.curve} sha256 {curve_sha} expected {args.expected_curve_sha256}")

    check("exact_input_profiles_match_recorded_summary",
          (orig.hard_limit, orig.soft_limit, orig.address_space, orig.wall_seconds,
           corrected.hard_limit, corrected.soft_limit, corrected.address_space,
           corrected.wall_seconds) ==
          (applied["orig_H"], applied["orig_W"], applied["orig_A"], applied["orig_T"],
           applied["corrected_H"], applied["corrected_W"], applied["corrected_A"],
           applied["corrected_T"]),
          f"orig={(orig.hard_limit, orig.soft_limit, orig.address_space, orig.wall_seconds)} "
          f"corrected={(corrected.hard_limit, corrected.soft_limit, corrected.address_space, corrected.wall_seconds)} "
          f"recorded orig={(applied['orig_H'], applied['orig_W'], applied['orig_A'], applied['orig_T'])} "
          f"corrected={(applied['corrected_H'], applied['corrected_W'], applied['corrected_A'], applied['corrected_T'])}")

    check("journal_peaks_match_measure",
          (j_rss, j_vsz) == (p, v),
          f"journal samples={j_samples} last_t={j_last_t} peaks=({j_rss},{j_vsz}) "
          f"measure=({p},{v})")

    check("stitched_output_hash_and_shape",
          stitched_sha == args.expected_stitched_sha256
          and contigs == attempt3["stitched_contigs"]
          and bases == 560_631,
          f"sha256 {stitched_sha} expected {args.expected_stitched_sha256}; "
          f"{contigs} contigs / {bases} bases (summary {attempt3['stitched_contigs']} / 560631)")

    check("H_exceeds_censored_container_need",
          corrected.hard_limit > FAILED_CGROUP_PEAK,
          f"H={corrected.hard_limit} vs censored cgroup peak {FAILED_CGROUP_PEAK} "
          f"({corrected.hard_limit / FAILED_CGROUP_PEAK:.3f}x)")

    check("W_exceeds_host_peak",
          corrected.soft_limit > p,
          f"W={corrected.soft_limit} vs host peak P={p} "
          f"(margin {corrected.soft_limit - p} B, {corrected.soft_limit / p:.3f}x)")

    check("A_exceeds_measured_vsz",
          corrected.address_space > v,
          f"A={corrected.address_space} vs measured V={v} "
          f"({corrected.address_space / v:.3f}x)")

    # The design's Stage-0 ulimit -v 16 GiB is below the measured VSZ peak and
    # would have aborted the very measurement that justifies A.
    stage0_16gib = 16 * GIB
    check("design_stage0_as_bound_would_censor",
          16 * GIB >= v,
          f"design Stage-0 AS bound {stage0_16gib} vs measured V={v} "
          f"({'does not censor' if stage0_16gib >= v else 'would censor'}; "
          f"crossed at t={attempt3['crossings']['vsz_over_16GiB_at']} s); the "
          f"preserved 9 GiB attempt aborted at RSS {ABORT9_RSS} "
          f"({ABORT9_RSS / (9 * GIB):.0%} of that bound)")

    check("fixed_T_covers_stitcher_plus_reserve",
          orig.wall_seconds >= s0 + bs.DOWNSTREAM_RESERVE_SECONDS,
          f"orig T={orig.wall_seconds} vs S0+reserve={s0 + bs.DOWNSTREAM_RESERVE_SECONDS:.1f} s")

    check("watchdog_clamp_covers_stitcher",
          bs.WATCHDOG_WALL_CLAMP_SECONDS >= s0,
          f"watchdog effective wall {bs.WATCHDOG_WALL_CLAMP_SECONDS} vs S0={s0} s "
          f"(deficit {s0 - bs.WATCHDOG_WALL_CLAMP_SECONDS:.1f} s)")

    check("watchdog_clamp_covers_stitcher_plus_reserve",
          bs.WATCHDOG_WALL_CLAMP_SECONDS >= s0 + bs.DOWNSTREAM_RESERVE_SECONDS,
          f"watchdog effective wall {bs.WATCHDOG_WALL_CLAMP_SECONDS} vs "
          f"S0+reserve={s0 + bs.DOWNSTREAM_RESERVE_SECONDS:.1f} s")

    check("corrected_T_realizable_under_watchdog",
          corrected.wall_seconds <= bs.WATCHDOG_WALL_CLAMP_SECONDS,
          f"corrected T={corrected.wall_seconds} clamped to "
          f"{corrected.realizable_wall_seconds()} s")

    check("container_inflation_projection_exceeds_H",
          projected_container_need <= corrected.hard_limit,
          f"assumed 1.53x projection {projected_container_need} vs H={corrected.hard_limit} "
          f"(excess {projected_container_need - corrected.hard_limit} B); the ratio is "
          f"{inflation:.3f}x from a different input and is not identifiable: every "
          f"measured curve point spans "
          f"{projection['min_projected_container_need_bytes']}.."
          f"{projection['max_projected_container_need_bytes']} B, so this is an "
          f"assumption, not a measurement")

    check("container_inflation_projection_exceeds_W_at_10GB",
          projected_container_need <= 9 * GB,
          f"assumed projection {projected_container_need} vs W=9 GB at an H=10 GB "
          f"override (excess {projected_container_need - 9 * GB} B); W at that cap "
          f"is {coverage['W_shortfall_at_H_cap_bytes']} B short and covering W "
          f"needs H={coverage['smallest_H_for_W_to_cover_projection_bytes']} B "
          f"({coverage['H_for_W_above_cap_bytes']} B above the cap)")

    hundred_peak = next(
        r for r in curve if r["name"] == "stitcher-100"
    )["sampled_tree_peak_rss_bytes"]
    monotone = peaks["monotone"]
    check("peak_monotone_in_contigs",
          monotone,
          f"path-dependent peak over {len(peaks['rows'])} completed points incl. "
          f"exact 544: {len(peaks['inversions'])} inversion(s), e.g. 100 contigs "
          f"{hundred_peak} vs full 526 {full['sampled_tree_peak_rss_bytes']} and "
          f"exact 544 {p} (monotone={monotone}); contig count cannot identify the "
          f"workload, hence the input-hash precondition")

    # The exact input can be supplied when it is restored; absence is honest.
    if args.exact_input is not None:
        retained_sha = sha256(args.exact_input)
        retained = retained_sha == args.expected_input_sha256
        retained_detail = (
            f"supplied input {args.exact_input} sha256 {retained_sha} vs expected "
            f"{args.expected_input_sha256} ({'match' if retained else 'MISMATCH'})")
    else:
        retained = False
        retained_detail = (
            f"the 544-contig input {args.expected_input_sha256} is not present on "
            "this host and none was supplied; a fresh Stage-0/pilot must "
            "regenerate it and verify the hash first")
    check("exact_input_retained", retained, retained_detail)

    result = {
        "measure": {
            "peak_rss": p,
            "peak_vsz": v,
            "stage0_seconds": s0,
            "exit_code": measure["exit_code"],
            "classification": measure["classification"],
        },
        "orig_profile": orig.as_dict(),
        "corrected_profile": corrected.as_dict(),
        "watchdog_wall_clamp_seconds": bs.WATCHDOG_WALL_CLAMP_SECONDS,
        "container_inflation_ratio_assumed": round(inflation, 6),
        "projected_container_need_bytes_assumed": projected_container_need,
        "container_inflation": {**projection, "at_10GB_cap": coverage},
        "peak_by_contig": peaks,
        "checks": checks,
        "counts": {
            "hold": sum(c["holds"] for c in checks),
            "fail": sum(not c["holds"] for c in checks),
            "total": len(checks),
        },
    }
    text = json.dumps(result, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
