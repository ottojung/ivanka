#!/usr/bin/env python3
"""Human-readable rendering of the sealed v5 summary (no scoring here)."""
import json
import sys
from pathlib import Path

summary = json.loads(Path(sys.argv[1]).read_text())
rows = [row for row in summary["cases"] if row["kind"] == "dense"]
print("v5 dense gate-attribution panel (sealed outputs, truth post hoc)")
print(f"predeclaration {summary['predeclaration_sha256']}")
print(f"arms {summary['arms']} ok {summary['arms_ok']} "
      f"unique {summary['unique_records']}")
print()
header = ("seed  capb  t31_off  t31_on   t31_us   t31_ue   L_on     L_us     "
          "L_ue     d_on      d_circ    trace_max  attribution")
print(header)
for row in rows:
    print(f"{row['seed']:5d} {str(row['cap_bound'])[0]:>4}  "
          f"{row['truth31_off']:.6f} {row['truth31_on64']:.6f} "
          f"{row['truth31_us']:.6f} {row['truth31_ue']:.6f} "
          f"{row['L_on64']:8.6f} {row['L_us']:8.6f} {row['L_ue']:8.6f} "
          f"{row['d_arm_on64']:9.2f} {row['d_circ_on64']:9.2f} "
          f"{row['trace']['maxcopies']:>9d}  {row['attribution']}")
print()
print("trace reason counts per case")
for row in rows:
    print(f"  {row['seed']}: {row['trace']['by_gate_reason']}")
print()
print("controls")
for row in summary["cases"]:
    if row["kind"] != "dense":
        print(f"  {row['kind']} {row['seed']}: d_on64 {row['d_arm_on64']:.2f} "
              f"t31 {row['truth31_off']:.6f} -> {row['truth31_on64']:.6f}")
print()
print(f"truth-losing {summary['truth_losing_cases']}/16  "
      f"eligible {summary['eligible_cases']}  "
      f"attribution {summary['attribution_counts']}")
print(f"clonal mean d_on64 {summary['clonal_mean_d_on64']:.2f}  "
      f"independent mean d_on64 {summary['independent_mean_d_on64']:.2f}")
print(f"metric controls {json.dumps(summary['metric_controls'], sort_keys=True)}")
print(f"gates {json.dumps(summary['gates'], sort_keys=True)}")
print(f"verdict {summary['verdict']}  go {summary['go']}")
