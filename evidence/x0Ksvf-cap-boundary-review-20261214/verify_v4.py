#!/usr/bin/env python3
"""Independent re-derivation of the binding B1-B5 rule of PREDECLARATION-v4.md.

Written from the predeclaration text only; does not import the evidence
analysis script. Reads out-v4/summary.json.
"""
import json
import math
import sys

SUMMARY = sys.argv[1]

with open(SUMMARY) as f:
    s = json.load(f)


def mean(xs):
    return sum(xs) / len(xs)


def suppressed(deltas, strict=False):
    n = len(deltas)
    mean_ok = mean(deltas) <= -100
    if strict:
        count_ok = sum(1 for d in deltas if d < 0) >= math.ceil(0.875 * n)
    else:
        count_ok = sum(1 for d in deltas if d <= 0) >= math.ceil(0.875 * n)
    return mean_ok and count_ok


def dense_survives(deltas):
    return mean(deltas) >= -50


def independent_improved(deltas):
    n = len(deltas)
    return (mean(deltas) >= 50
            and not any(d < 0 for d in deltas)
            and sum(1 for d in deltas if d > 0) >= math.ceil(0.875 * n))


primary = s["per_pool"]

# B1: identity byte-identity and every sealed arm rc 0.
i1 = s["identity"]["I1"]
i2 = s["identity"]["I2"]
b1 = (bool(s["identity_ok"]) and bool(s["arms_ok"])
      and all(r["equal"] for r in i1) and all(r["equal"] for r in i2)
      and len(i1) == 9 and len(i2) == 2)

# B2: primary cap-64 panel on the 16-seed core.
b2_checks = {
    "clonal": suppressed(primary["clonal"]["deltas"], strict=True),
    "jackpot": suppressed(primary["jackpot"]["deltas"]),
    "jackpot-dense": dense_survives(primary["jackpot-dense"]["deltas"]),
    "independent-dense": independent_improved(primary["independent-dense"]["deltas"]),
    "independent": mean(primary["independent"]["deltas"]) >= -50,
    "coordinate-collision": mean(primary["coordinate-collision"]["deltas"]) <= 50,
    "umi-collision": mean(primary["umi-collision"]["deltas"]) <= 50,
    "umi-error": mean(primary["umi-error"]["deltas"]) <= 50,
}
pooled = [d for p in ("independent", "independent-dense", "jackpot-dense", "umi-error")
          for d in primary[p]["deltas"]]
b2_pooled = mean(pooled) >= -10
b2 = all(b2_checks.values()) and b2_pooled

# B3: core separates at 32/64/96/128 and not at 16.
def core_separates(cap):
    pp = s["sweep"][str(cap)]["per_pool"]
    return (suppressed(pp["clonal"]["deltas"], strict=True)
            and suppressed(pp["jackpot"]["deltas"])
            and dense_survives(pp["jackpot-dense"]["deltas"])
            and independent_improved(pp["independent-dense"]["deltas"]))

sep = [c for c in s["caps"] if core_separates(c)]
b3 = all(core_separates(c) for c in (32, 64, 96, 128)) and not core_separates(16)

# B4: depth panel survives at cap 128.
d = s["dense"]["depth"]["128"]["per_pool"]
b4 = dense_survives(d["jackpot"]["deltas"]) and independent_improved(d["independent"]["deltas"])

# B5: width panel survives at cap 64.
w = s["dense"]["width"]["64"]["per_pool"]
b5 = dense_survives(w["jackpot"]["deltas"]) and independent_improved(w["independent"]["deltas"])

# Descriptive separating sets for the dense panels.
def dense_sep(panel):
    out = []
    for cap in ("64", "96", "128"):
        pp = s["dense"][panel][cap]["per_pool"]
        if (dense_survives(pp["jackpot"]["deltas"])
                and independent_improved(pp["independent"]["deltas"])):
            out.append(int(cap))
    return out

go = b1 and b2 and b3 and b4 and b5
reasons = []
if not b2:
    reasons.append("primary-panel-no-go")
if not b5:
    reasons.append("width-panel-not-surviving-at-64")

print(json.dumps({
    "B1": b1, "B2": b2, "B3": b3, "B4": b4, "B5": b5,
    "GO": go,
    "named_reasons": reasons,
    "B2_checks": b2_checks,
    "B2_pooled_safe_mean_ok": b2_pooled,
    "pooled_safe_mean": mean(pooled),
    "separating_caps_core": sep,
    "separating_caps_depth": dense_sep("depth"),
    "separating_caps_width": dense_sep("width"),
    "summary_go": s["go"],
    "summary_reasons": s["no_go_reasons"],
    "summary_separating_caps": s["separating_caps"],
    "summary_dense_separating_caps": s["dense_separating_caps"],
}, indent=2))

ok = (go == s["go"] and reasons == s["no_go_reasons"]
      and sep == s["separating_caps"]
      and dense_sep("depth") == s["dense_separating_caps"]["depth"]
      and dense_sep("width") == s["dense_separating_caps"]["width"])
print("REPRODUCES_SUMMARY:", ok)
sys.exit(0 if ok else 1)
