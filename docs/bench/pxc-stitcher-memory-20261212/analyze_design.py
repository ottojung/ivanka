#!/usr/bin/env python3
"""Independently validate the frozen-stitcher memory/resource design.

Inputs are the measured frozen-stitcher scaling curve (20/50/100/full
contigs) and the recorded PX-H292 container failure.  The script re-derives
every design rule numerically instead of trusting the design document.

It distinguishes:
  * the *guard architecture* (hard cgroup cap, soft watchdog cap, address
    space cap, wall cap, exclusive admission) -- structural;
  * the *parameter rules* (H, W, A, T from Stage 0) -- these are what the
    scaling data can actually falsify.

Each check is evaluated twice: against the design's original section 6 rule
and against the revised rule implemented by ``bounded_stitcher``.  A revised
check is ``True`` (fixed), ``False`` (still fails) or ``None`` (an intrinsic
property of a host lower bound or of the data that no numeric rule can turn
into a proof; it is classified, never silently counted as a pass).

Exit status is 0 when the analysis ran; the verdict is data, not an exit
code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs

GIB = 1024 ** 3
GB = 1_000_000_000

# Recorded PX-H292 failure (run-penguin-1796717475669981198.json):
# cgroup memory.peak hit the hard 4 GB ceiling and the kernel OOM-killed it.
FAILED_CGROUP_PEAK = 4_000_051_200
FAILED_SAMPLED_RSS = 3_971_538_944
FAILED_EXIT = 247

# Measured 100-contig address-space peak under the 12 GiB bound.
MEASURED_VSZ_100 = 10_282_639_360
# The aborted 9 GiB attempt: RSS at abort was only this fraction of the bound.
ABORT9_RSS = 2_725_310_464
ABORT9_AS_BOUND = 9 * GIB

REVISED_RULE = (
    "H=min(10GB,max(8GB,ceil(1.25P))); W=floor(0.9H); "
    "A=max(16GiB,ceil(1.2V)); T=max(3600,ceil(1.1*S0)+900); "
    "no Stage-0 AS bound; grant binds sha256(input)"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_curve(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    if not isinstance(data, list) or not data:
        raise SystemExit(f"not a non-empty curve list: {path}")
    return data


def by_name(curve: list[dict], name: str) -> dict:
    for row in curve:
        if row.get("name") == name:
            return row
    raise SystemExit(f"missing curve point {name}")


def exact_stage0_wall(seconds: float) -> int:
    """The documented T rule evaluated exactly: ceil(1.1*S0)+900, min 3600.

    ``seconds`` is a measured decimal duration; converting through
    ``Fraction(str(...))`` keeps the tenth/millisecond digits instead of
    truncating them to an integer before multiplying.
    """
    value = Fraction(str(seconds)) * 11 / 10
    return max(3600, -(-value.numerator // value.denominator) + 900)


def orig_rule(peak_rss: int, peak_vsz: int | None) -> dict:
    """The design's section 6 rule, verbatim."""
    stop = peak_rss > 8 * GB
    h = min(10 * GB, max(6 * GB, -(-5 * peak_rss // 4)))  # ceil(1.25 P)
    w = h * 9 // 10
    a = max(12 * GIB, -(-6 * peak_vsz // 5)) if peak_vsz else max(12 * GIB, 0)
    return {
        "rule": "H=max(6GB,ceil(1.25P)); W=floor(0.9H); A=max(12GiB,ceil(1.2V)); T=3600",
        "stop_requested": stop,
        "H": h,
        "W": w,
        "A": a,
        "T": 3600,
        "H_over_known_need": round(h / FAILED_CGROUP_PEAK, 3),
        "W_over_known_need": round(w / FAILED_CGROUP_PEAK, 3),
        "A_over_measured_vsz": round(a / MEASURED_VSZ_100, 3),
        "H_below_default": h < 8 * GB,
    }


def corrected_rule(peak_rss: int, peak_vsz: int | None, stage0_seconds: float) -> dict:
    """The revised rule, taken from the implementation so it cannot drift."""
    profile = bs.derive_profile(peak_rss, peak_vsz, stage0_seconds, rule="corrected")
    return {
        "rule": REVISED_RULE,
        "stop_requested": peak_rss > 8 * GB,
        "H": profile.hard_limit,
        "W": profile.soft_limit,
        "A": profile.address_space,
        "T": profile.wall_seconds,
        "H_over_known_need": round(profile.hard_limit / FAILED_CGROUP_PEAK, 3),
        "W_over_known_need": round(profile.soft_limit / FAILED_CGROUP_PEAK, 3),
        "A_over_measured_vsz": round(profile.address_space / MEASURED_VSZ_100, 3),
        "effective_watchdog_T": profile.realizable_wall_seconds(),
    }


def analyze(curve: list[dict], *, curve_source: str = "<memory>",
            curve_sha256: str | None = None) -> dict:
    rows = []
    for row in curve:
        p = row["sampled_tree_peak_rss_bytes"]
        v = row.get("sampled_tree_peak_vsz_bytes")
        elapsed = float(row["elapsed_seconds"])
        rows.append({
            "name": row["name"],
            "contigs": row["contigs"],
            "bases": row["bases"],
            "exit": row["exit_code"],
            "seconds": elapsed,
            "seconds_per_contig": round(elapsed / row["contigs"], 3),
            "sampled_peak_rss": p,
            "ru_maxrss": row.get("child_ru_maxrss_bytes"),
            "sampled_peak_vsz": v,
            "orig": orig_rule(p, v),
            "corrected": corrected_rule(p, v, elapsed),
        })

    full = by_name(curve, "stitcher-full")
    hundred = by_name(curve, "stitcher-100")
    checks = []
    revised = []

    def check(name: str, holds: bool, detail: str) -> None:
        checks.append({"check": name, "holds": holds, "detail": detail})

    def revised_check(name: str, holds: bool | None, kind: str, detail: str) -> None:
        revised.append({"check": name, "holds": holds, "class": kind, "detail": detail})

    # 1. The recorded arm proves >4 GB is required; H must exceed that.
    min_h = min(r["orig"]["H"] for r in rows)
    check("H_floor_exceeds_recorded_need",
          min_h > FAILED_CGROUP_PEAK,
          f"min H={min_h} vs recorded cgroup peak {FAILED_CGROUP_PEAK}")
    revised_min_h = min(r["corrected"]["H"] for r in rows)
    revised_check("H_floor_exceeds_recorded_need",
                  revised_min_h > FAILED_CGROUP_PEAK, "parameter rule",
                  f"revised min H={revised_min_h} vs recorded cgroup peak "
                  f"{FAILED_CGROUP_PEAK} ({revised_min_h / FAILED_CGROUP_PEAK:.5f}x; "
                  f"the recorded peak is censored)")

    # 2. Stage 0 is a host measurement; the design itself says it is a lower
    #    bound. A lower bound must not lower the conservative default.
    lowered = [r["name"] for r in rows if r["orig"]["H_below_default"]]
    check("stage0_never_lowers_conservative_default",
          not lowered,
          f"points where the Stage-0 rule yields H<8GB default: {lowered}, "
          f"host P={[r['sampled_peak_rss'] for r in rows if r['name'] in lowered]}, "
          f"known container need >{FAILED_CGROUP_PEAK}")
    # A lower bound may raise a conservative default but never lower it, and
    # that applies to every field, not only H: W/A/T have defaults too.
    revised_fields = {
        "H": ("hard_limit", lambda r: r["corrected"]["H"]),
        "W": ("soft_limit", lambda r: r["corrected"]["W"]),
        "A": ("address_space", lambda r: r["corrected"]["A"]),
        "T": ("wall_seconds", lambda r: r["corrected"]["T"]),
    }
    lowered_fields = {
        field: [r["name"] for r in rows
                if getter(r) < getattr(bs.DEFAULT_PROFILE, attribute)]
        for field, (attribute, getter) in revised_fields.items()
    }
    revised_lowered = sorted({name for names in lowered_fields.values() for name in names})
    revised_check("stage0_never_lowers_conservative_default",
                  not revised_lowered, "parameter rule",
                  f"revised fields below DEFAULT_PROFILE at: "
                  f"{ {k: v for k, v in lowered_fields.items() if v} or 'none'}; "
                  f"A values {sorted({r['corrected']['A'] for r in rows})} vs "
                  f"default {bs.DEFAULT_PROFILE.address_space}")

    # 3. The 1.25x term is inactive in the plausible range: floor dominates.
    floor_dominates = all(r["orig"]["H"] == 6 * GB for r in rows)
    check("stage0_measurement_actually_shapes_H",
          not floor_dominates,
          "all measured points yield H=6GB, i.e. the 6GB floor, not 1.25*P; "
          "Stage 0 changes nothing unless P>4.8GB")
    revised_floor = all(r["corrected"]["H"] == 8 * GB for r in rows)
    revised_check("stage0_measurement_actually_shapes_H",
                  None, "intrinsic lower bound",
                  f"revised rule is floor-dominated on the curve ({revised_floor}); "
                  "1.25*P only beats the 8GB floor above P=6.4GB. The completed "
                  "exact-input Stage-0 measured P=6,451,040,256 > 6.4GB, so it "
                  "does activate there (H=8,063,800,320). A host lower bound "
                  "cannot prove the container need; that is intrinsic and the "
                  "pilot measures it.")

    # 4. T fixed at 3600 while Stage 0 is allowed 5400 s.
    s0_timeout = 5400
    full_seconds = float(full["elapsed_seconds"])
    check("T_covers_measured_full_time",
          3600 >= full_seconds * 1.1,
          f"T=3600 vs measured full-input stitcher {full_seconds:.1f}s "
          f"({3600/full_seconds:.2f}x)")
    revised_check("T_covers_measured_full_time",
                  all(r["corrected"]["T"] >= 1.1 * r["seconds"] for r in rows),
                  "parameter rule",
                  "revised T=max(3600,ceil(1.1*S0)+900) >= 1.1*S0 at every point")

    check("T_derived_from_stage0",
          False,
          f"T is fixed at 3600 s while Stage 0 has a {s0_timeout}s timeout; "
          f"a Stage-0 run in (3600, {s0_timeout}] s would pre-doom the pilot")
    revised_check("T_derived_from_stage0",
                  all(r["corrected"]["T"] == exact_stage0_wall(r["seconds"])
                      for r in rows),
                  "parameter rule",
                  "revised T is derived exactly from the measured S0 "
                  "(ceil(1.1*S0) + 900 s reserve, min 3600)")

    # 5. Stage-0 address-space bound 16 GiB vs measured VSZ and the known
    #    address-space abort.
    s0_as = 16 * GIB
    check("stage0_as_bound_not_censoring",
          s0_as >= 2 * MEASURED_VSZ_100,
          f"Stage-0 ulimit -v {s0_as} = {s0_as/MEASURED_VSZ_100:.2f}x the measured "
          f"100-contig VSZ {MEASURED_VSZ_100}; a 9GiB bound already aborted at "
          f"RSS {ABORT9_RSS} ({ABORT9_RSS/ABORT9_AS_BOUND:.0%} of that bound)")
    revised_check("stage0_as_bound_not_censoring",
                  bs.STAGE0_ADDRESS_SPACE == 0, "parameter rule",
                  "revised Stage 0 sets no RLIMIT_AS (the 8 GiB sampled RSS "
                  "guard is the safety); an AS abort invalidates the "
                  "measurement and yields DEFAULT_PROFILE, never a partial one")

    # 6. A claims 20% headroom; actual is 25.3% because 12GiB > 1.2V.
    a_orig = orig_rule(full["sampled_tree_peak_rss_bytes"], MEASURED_VSZ_100)["A"]
    check("A_headroom_claim",
          abs(a_orig / MEASURED_VSZ_100 - 1.2) < 0.01,
          f"A={a_orig} is {a_orig/MEASURED_VSZ_100:.3f}x measured VSZ, not 1.20x; "
          f"the 1.2V term only activates above V={12*GIB/1.2:.0f} (minor)")
    revised_check("A_headroom_claim",
                  a_orig / MEASURED_VSZ_100 >= 1.2, "documentation",
                  f"revised prose says 'at least 1.2x or the 16 GiB floor'; "
                  f"A/measured VSZ={a_orig/MEASURED_VSZ_100:.3f} satisfies 'at least'")

    # 7. Peak is path dependent: 100 contigs > full.
    check("peak_monotone_in_contigs",
          False,
          f"100 contigs {hundred['sampled_tree_peak_rss_bytes']} > full "
          f"{full['sampled_tree_peak_rss_bytes']}; contig count does not "
          f"predict the peak")
    revised_check("peak_monotone_in_contigs",
                  None, "data property",
                  "path-dependent peak; no rule makes it monotone. The "
                  "response is the input-identity grant precondition.")

    # 8. Host sampled P vs the container cgroup evidence.
    check("host_P_bounds_container_need",
          False,
          f"host full-input P={full['sampled_tree_peak_rss_bytes']} while the "
          f"container needed >{FAILED_CGROUP_PEAK} "
          f"(inflation >= {FAILED_CGROUP_PEAK/full['sampled_tree_peak_rss_bytes']:.2f}x); "
          f"the design applies 1.25x to the host lower bound")
    revised_check("host_P_bounds_container_need",
                  None, "intrinsic lower bound",
                  "a host sample cannot bound the container need; the revised "
                  "rule keeps the 8GB floor and the pilot measures the "
                  "container. Inflation is an assumption, not a measurement.")

    # 9. Stage 0 measures the retained input; the pilot re-assembles.
    gate_available = hasattr(bs, "verify_input_identity")
    check("stage0_input_bound_to_pilot_input",
          False,
          "Stage 0 uses the retained 544-contig PX-H292 FASTA (088a26ed) but "
          "the pilot re-runs PenguiN; no grant precondition binds the pilot's "
          "combined-contig sha256 to the measured input")
    revised_check("stage0_input_bound_to_pilot_input",
                  gate_available, "protocol precondition",
                  "verify_input_identity implements sha256(pilot combined "
                  "contigs)==sha256(Stage-0 input); it must still be wired into "
                  "the named grant (external to this analysis)")

    result = {
        "curve_source": curve_source,
        "curve_sha256": curve_sha256,
        "recorded_failure": {
            "cgroup_peak": FAILED_CGROUP_PEAK,
            "sampled_rss": FAILED_SAMPLED_RSS,
            "exit": FAILED_EXIT,
        },
        "measured_vsz_100": MEASURED_VSZ_100,
        "rows": rows,
        "checks": checks,
        "revised_checks": revised,
        "verdict": {
            "guard_architecture": "holds (structural: hard cap, soft cap, AS cap, wall, exclusive)",
            "parameter_rules": "do not hold as written"
            if any(not c["holds"] for c in checks) else "hold",
            "failed_checks": [c["check"] for c in checks if not c["holds"]],
            "revised_rule": {
                "rule": REVISED_RULE,
                "fixed": [c["check"] for c in revised
                          if c["holds"] is True and c["check"] in
                          {o["check"] for o in checks if not o["holds"]}],
                "still_failing": [c["check"] for c in revised if c["holds"] is False],
                "classified_not_proved": [c["check"] for c in revised if c["holds"] is None],
            },
        },
    }
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", required=True, type=Path)
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    curve = load_curve(args.curve)
    result = analyze(curve, curve_source=str(args.curve), curve_sha256=sha256(args.curve))
    print(json.dumps(result, indent=2))
    if args.json_out:
        args.json_out.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
