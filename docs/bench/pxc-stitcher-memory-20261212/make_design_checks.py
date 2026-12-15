#!/usr/bin/env python3
"""Consolidated corrected-rule validation record.

Produces ``evidence/design-checks.json``: every check as HOLD/FAIL with the
exact integer arithmetic, for

* the measured 20/50/100/full stitcher curve (``inputs/stitcher-scaling.json``,
  sha256 ``09706d46...``), and
* the completed exact-input Stage-0 attempt 3
  (``stage0-attempt3/measure.json`` + ``stage0-attempt3/status.jsonl``):
  P = 6,451,040,256 B, V = 22,914,629,632 B, S0 = 2,685.2 s.

The canonical design checks come from ``analyze_design.analyze`` (the same
function that writes ``evidence/design-checks-canonical.json``); the
corrected-rule arithmetic reuses ``bounded_stitcher.derive_profile`` so the
record cannot drift from the implementation.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import analyze_design
import bounded_stitcher as bs

HERE = Path(__file__).resolve().parent
CURVE = HERE / "inputs" / "stitcher-scaling.json"
ATTEMPT3 = HERE / "stage0-attempt3"
OUT = HERE / "evidence" / "design-checks.json"

EXPECTED_CURVE_SHA256 = "09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3"
FOUR_GB = 4_000_000_000
CGROUP_PEAK = 4_000_051_200
CONTAINER_RATIO_NUM, CONTAINER_RATIO_DEN = 4_000_051_200, 2_613_616_640
STAGE0_16GIB = 16 * 1024 ** 3
WATCHDOG = bs.WATCHDOG_WALL_CLAMP_SECONDS


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ceil_div(num: int, den: int) -> int:
    return -(-num // den)


def ceil_1p1_ms(millis: int) -> int:
    return ceil_div(millis * 11, 10_000)


def journal_peaks(path: Path) -> tuple[int, int, int, float]:
    peak_rss = peak_vsz = samples = 0
    last_t = 0.0
    with path.open() as handle:
        for line in handle:
            row = json.loads(line)
            peak_rss = max(peak_rss, row["tree_rss"])
            peak_vsz = max(peak_vsz, row["tree_vsz"])
            last_t = row["t"]
            samples += 1
    return peak_rss, peak_vsz, samples, last_t


def check(name: str, holds: bool, arithmetic: str, *, note: str | None = None) -> dict:
    row = {"check": name, "holds": bool(holds), "arithmetic": arithmetic}
    if note:
        row["note"] = note
    return row


def curve_checks(curve: list[dict]) -> list[dict]:
    rows = []
    for point in curve:
        p = point["sampled_tree_peak_rss_bytes"]
        v = point.get("sampled_tree_peak_vsz_bytes")
        s0 = point["elapsed_seconds"]
        millis = int(round(s0 * 1000))
        profile = bs.derive_profile(p, v, s0, rule="corrected")
        h, w, a, t = profile.hard_limit, profile.soft_limit, profile.address_space, profile.wall_seconds
        c125 = ceil_div(p * 5, 4)
        t_need = ceil_1p1_ms(millis) + bs.DOWNSTREAM_RESERVE_SECONDS
        prefix = f"curve[{point['name']}]"
        rows.append(check(
            f"{prefix}.corrected_H_never_below_8GB_floor",
            h >= 8 * bs.GB,
            f"H=min(10,000,000,000,max(8,000,000,000,ceil(1.25*{p})))"
            f"=min(10,000,000,000,max(8,000,000,000,{c125}))={h}; H-8,000,000,000={h - 8 * bs.GB}",
        ))
        rows.append(check(
            f"{prefix}.corrected_H_at_least_2x_4GB_cap",
            h >= 2 * FOUR_GB,
            f"H={h} vs 2*4,000,000,000={2 * FOUR_GB}; excess={h - 2 * FOUR_GB}",
            note=(f"against the recorded cgroup peak {CGROUP_PEAK} the exact ratio is "
                  f"{h / CGROUP_PEAK:.6f}x ({h - 2 * CGROUP_PEAK} B vs 2x)"),
        ))
        rows.append(check(
            f"{prefix}.corrected_W_above_recorded_peak",
            w >= p,
            f"W=floor(0.9*{h})={w} vs P={p}; margin={w - p}",
        ))
        if v:
            c12v = ceil_div(v * 6, 5)
            rows.append(check(
                f"{prefix}.corrected_A_covers_measured_vsz_and_default",
                a >= v and a >= bs.DEFAULT_ADDRESS_SPACE,
                f"A=max(16GiB={bs.DEFAULT_ADDRESS_SPACE},ceil(1.2*{v}))"
                f"=max({bs.DEFAULT_ADDRESS_SPACE},{c12v})={a} vs V={v};"
                f" ratio={a / v:.4f}x; A-default={a - bs.DEFAULT_ADDRESS_SPACE}",
            ))
        rows.append(check(
            f"{prefix}.corrected_T_covers_stitcher_plus_reserve",
            t >= t_need,
            f"T=max(3600,ceil(1.1*{s0})+900)=max(3600,{ceil_1p1_ms(millis)}+900)"
            f"=max(3600,{t_need})={t} vs S0+900={millis / 1000 + 900:.1f}s",
        ))
        rows.append(check(
            f"{prefix}.watchdog_effective_T_covers_measured_wall",
            min(t, WATCHDOG) >= millis / 1000,
            f"min(T={t},watchdog={WATCHDOG})={min(t, WATCHDOG)} vs S0={s0}s",
        ))
    return rows


def exact_input_checks(curve: list[dict]) -> tuple[list[dict], dict]:
    measure = json.loads((ATTEMPT3 / "measure.json").read_text())
    p = measure["sampled_tree_peak_rss_bytes"]
    v = measure["sampled_tree_peak_vsz_bytes"]
    s0 = measure["elapsed_seconds"]
    millis = int(round(s0 * 1000))
    jp, jv, samples, last_t = journal_peaks(ATTEMPT3 / "status.jsonl")
    profile = bs.derive_profile(p, v, s0, rule="corrected")
    h, w, a, t = profile.hard_limit, profile.soft_limit, profile.address_space, profile.wall_seconds
    c125 = ceil_div(p * 5, 4)
    c12v = ceil_div(v * 6, 5)
    t_need = ceil_1p1_ms(millis) + bs.DOWNSTREAM_RESERVE_SECONDS
    projection = ceil_div(p * CONTAINER_RATIO_NUM, CONTAINER_RATIO_DEN)
    hundred_peak = next(
        row["sampled_tree_peak_rss_bytes"] for row in curve
        if row["name"] == "stitcher-100"
    )
    full_peak = next(
        row["sampled_tree_peak_rss_bytes"] for row in curve
        if row["name"] == "stitcher-full"
    )
    rows = [
        check("exact_input.journal_peak_rss_matches_measure", jp == p,
              f"journal({samples} samples) max tree_rss={jp} == measure={p} == ru_maxrss="
              f"{measure['child_ru_maxrss_bytes']}"),
        check("exact_input.journal_peak_vsz_matches_measure", jv == v,
              f"journal max tree_vsz={jv} == measure={v}"),
        check("exact_input.stage0_completed_success",
              measure["exit_code"] == 0 and measure["classification"] == "success",
              f"exit_code={measure['exit_code']} classification={measure['classification']}"
              f" elapsed={s0}s last_t={last_t}s"),
        check("exact_input.H_is_exactly_1.25P", h == c125,
              f"ceil(1.25*{p})=ceil({p}*5/4)={c125} (P divisible by 4); H={h}; H/P={h / p:.6f}x"),
        check("exact_input.H_under_10GB_cap", c125 <= 10 * bs.GB,
              f"{c125} <= 10,000,000,000; cap headroom={10 * bs.GB - c125} B"),
        check("exact_input.H_at_least_2x_4GB_cap", h >= 2 * FOUR_GB,
              f"H={h} vs 2*4,000,000,000={2 * FOUR_GB}; excess={h - 2 * FOUR_GB} B"
              f" ({h / CGROUP_PEAK:.6f}x the recorded cgroup peak {CGROUP_PEAK})"),
        check("exact_input.W_exceeds_host_peak", w > p,
              f"W=floor(0.9*{h})={w} vs P={p}; margin={w - p} B; W/P={w / p:.6f}x",
              note=("THIN: 806,380,032 B over the host peak is only 1.125x; the one observed "
                    f"container/host inflation is {CONTAINER_RATIO_NUM / CONTAINER_RATIO_DEN:.5f}x "
                    "(different input)")),
        check("exact_input.A_covers_measured_vsz_and_default",
              a >= v and a >= bs.DEFAULT_ADDRESS_SPACE,
              f"A=max(16GiB={bs.DEFAULT_ADDRESS_SPACE},ceil(1.2*{v}))"
              f"=max({bs.DEFAULT_ADDRESS_SPACE},{c12v})={a} vs V={v};"
              f" A/V={a / v:.9f}x; A-default={a - bs.DEFAULT_ADDRESS_SPACE}"),
        check("exact_input.T_covers_stitcher_plus_reserve", t == t_need,
              f"ceil(1.1*{millis}ms)=ceil({millis * 11}/10000)={ceil_1p1_ms(millis)};"
              f" +900={t_need}; max(3600,{t_need})={t}"),
        check("exact_input.T_realizable_under_watchdog", min(t, WATCHDOG) >= t,
              f"min(T={t},watchdog={WATCHDOG})={min(t, WATCHDOG)}; shortfall={t - WATCHDOG} s"),
        check("exact_input.watchdog_covers_stitcher", WATCHDOG >= millis / 1000,
              f"watchdog={WATCHDOG} vs S0={s0}s; deficit={millis / 1000 - WATCHDOG:.1f} s"),
        check("exact_input.design_16GiB_AS_bound_would_censor", STAGE0_16GIB >= v,
              f"design Stage-0 AS bound={STAGE0_16GIB} vs measured V={v};"
              f" shortfall={v - STAGE0_16GIB} B (V crossed 16GiB at t=2115 s)"),
        check("exact_input.H_covers_container_projection", h >= projection,
              f"projection=ceil({p}*{CONTAINER_RATIO_NUM}/{CONTAINER_RATIO_DEN})={projection};"
              f" H={h}; shortfall={projection - h} B",
              note="the 1.53x container/host ratio is an assumption from a different input"),
        check("exact_input.W_covers_container_projection", w >= projection,
              f"projection={projection}; W={w}; shortfall={projection - w} B"),
        check("exact_input.peak_monotone_in_contigs", hundred_peak <= full_peak,
              f"100 contigs {hundred_peak} B vs 526 contigs {full_peak} B "
              f"(monotone={hundred_peak <= full_peak}); contig count cannot "
              "identify the workload, hence the input-hash precondition"),
        check("exact_input.exact_input_retained", False,
              "the 544-contig input sha256 088a26ed... is not present on this host"
              " (the R1/R2 reads 48aef198/5a7f0cd1 ARE retained and hash-match);"
              " a fresh Stage-0/pilot must regenerate the contigs and verify the hash first"),
        check("exact_input.peak_below_8GB_stop", p <= 8 * bs.GB,
              f"P={p} <= 8,000,000,000; headroom to stop={8 * bs.GB - p} B"),
    ]
    info = {
        "P_bytes": p, "V_bytes": v, "S0_seconds": s0, "S0_millis": millis,
        "journal_samples": samples,
        "profile_corrected": profile.as_dict(),
        "effective_watchdog_wall_seconds": profile.realizable_wall_seconds(),
        "container_projection_bytes": projection,
        "ratios": {"H_over_P": 1.25, "W_over_P": w / p, "A_over_V": a / v,
                   "T_over_S0": t / s0},
    }
    return rows, info


def main() -> int:
    curve_sha = sha256(CURVE)
    if curve_sha != EXPECTED_CURVE_SHA256:
        raise SystemExit(f"curve sha256 mismatch: {curve_sha}")
    curve = analyze_design.load_curve(CURVE)
    canonical = analyze_design.analyze(curve, curve_source=str(CURVE), curve_sha256=curve_sha)
    rows = curve_checks(curve)
    exact_rows, exact_info = exact_input_checks(curve)
    all_rows = rows + exact_rows
    hold = sum(1 for r in all_rows if r["holds"])
    result = {
        "generated_by": "make_design_checks.py",
        "rule": ("H=min(10GB,max(8GB,ceil(1.25P))); W=floor(0.9H); "
                 "A=max(16GiB,ceil(1.2V)); T=max(3600,ceil(1.1*S0)+900)"),
        "curve": {
            "source": str(CURVE),
            "sha256": curve_sha,
            "canonical_checks": canonical["checks"],
            "canonical_counts": {
                "hold": sum(1 for c in canonical["checks"] if c["holds"]),
                "fail": sum(1 for c in canonical["checks"] if not c["holds"]),
            },
            "canonical_revised_checks": canonical["revised_checks"],
            "canonical_verdict": canonical["verdict"],
            "corrected_rule_rows": rows,
        },
        "exact_input": {
            "source": "stage0-attempt3/ (measure.json + status.jsonl)",
            "measurement": exact_info,
            "corrected_rule_rows": exact_rows,
        },
        "summary": {
            "corrected_rule_checks": {"hold": hold, "fail": len(all_rows) - hold,
                                      "total": len(all_rows)},
            "canonical_design_checks_as_written": {
                "hold": sum(1 for c in canonical["checks"] if c["holds"]),
                "fail": sum(1 for c in canonical["checks"] if not c["holds"]),
            },
        },
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))
    for r in all_rows:
        if not r["holds"]:
            print("FAIL", r["check"], "|", r["arithmetic"][:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
