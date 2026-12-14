#!/usr/bin/env python3
"""Re-derive the sealed strand v1/v2 GO decisions from the durable agent log.

The original evidence directory is absent from this host. The only durable
record of the sealed summary values is the Antonina agent output log, which is
JSONL of the agent's tool calls. This script extracts the already-recorded
per-pool means and positive/negative/zero counts and applies the binding
GO/NO-GO rule from the sealed v1 predeclaration (sha256 9438052e...) to them.
It runs no assembler arm and reads no case data.
"""
import json
import re
import sys

LOG = ("/home/lubko/.local/state/antonina/agents/"
       "8dGA3CI7EeUSQcrWoiYRfY-sold/output.log")
SEALED_V1 = "9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53"

POOL = re.compile(
    r"^(?P<pool>[a-z-]+)\s+(?P<mean>[-+0-9.]+)\s+"
    r"pos/neg/zero\s+(?P<pos>\d+)/(?P<neg>\d+)/(?P<zero>\d+)$")
TAG = re.compile(r"^(?P<tag>v1|v2) (?P<go>True|False) (?P<reasons>\[[^]]*\]) "
                 r"seeds (?P<first>\d+) (?P<last>\d+)$")
POOLED = re.compile(r"^pooled safe mean (?P<mean>[-+0-9.]+)$")


def blocks():
    """Yield (tag, go, reasons, seeds, pools, pooled) from the printed blocks."""
    with open(LOG, errors="replace") as handle:
        for line in handle:
            if '"command"' not in line or "pooled safe mean" not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            part = record.get("part", {})
            state = part.get("state", {})
            text = state.get("output", "") or ""
            current = None
            for row in text.splitlines():
                row = row.strip()
                match = TAG.match(row)
                if match:
                    if current is not None:
                        yield current
                    current = [match["tag"], match["go"] == "True",
                               [r.strip().strip("'\"")
                                for r in match["reasons"].strip("[]").split(",")
                                if r.strip()],
                               (int(match["first"]), int(match["last"])), {}, None]
                    continue
                if current is None:
                    continue
                match = POOL.match(row)
                if match:
                    current[4][match["pool"]] = {
                        "mean": float(match["mean"]),
                        "pos": int(match["pos"]),
                        "neg": int(match["neg"]),
                        "zero": int(match["zero"]),
                    }
                    continue
                match = POOLED.match(row)
                if match:
                    current[5] = float(match["mean"])
            if current is not None:
                yield current


def decide(pools):
    """The sealed binding rule, item by item."""
    reasons = []
    clonal = pools["clonal"]
    if not (clonal["mean"] <= -100 and clonal["neg"] >= 14):
        reasons.append("clonal-not-suppressed")
    jackpot = pools["jackpot"]
    if not (jackpot["mean"] <= -100 and jackpot["neg"] + jackpot["zero"] >= 14):
        reasons.append("jackpot-not-suppressed")
    if pools["jackpot-dense"]["mean"] < -50:
        reasons.append("jackpot-dense-suppressed")
    dense = pools["independent-dense"]
    if not (dense["mean"] >= 50 and dense["neg"] == 0 and dense["pos"] >= 14):
        reasons.append("independent-dense-not-improved")
    if pools["independent"]["mean"] < -50:
        reasons.append("independent-suppressed")
    if pools["coordinate-collision"]["mean"] > 50:
        reasons.append("coordinate-collision-profit")
    if pools["umi-collision"]["mean"] > 50:
        reasons.append("umi-collision-profit")
    if pools["umi-error"]["mean"] > 50:
        reasons.append("umi-error-profit")
    safe = ["independent", "independent-dense", "jackpot-dense", "umi-error"]
    pooled = sum(pools[name]["mean"] for name in safe) / len(safe)
    if pooled < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return reasons, pooled


def main():
    print("sealed v1 predeclaration sha256:", SEALED_V1)
    print("source: durable Antonina agent log", LOG)
    seen = {}
    for tag, go, reasons, seeds, pools, pooled in blocks():
        seen[tag] = True
        derived, derived_pooled = decide(pools)
        print(f"\n{tag}: seeds {seeds[0]}-{seeds[1]}")
        print(f"  sealed:  go={go} reasons={reasons} pooled_safe_mean={pooled:.6f}")
        print(f"  derived: go={not derived} reasons={derived} "
              f"pooled_safe_mean={derived_pooled:.6f}")
        print(f"  pooled mean recomputed from per-pool means matches sealed: "
              f"{abs(derived_pooled - pooled) < 1e-3}")
        print(f"  decision matches sealed: {derived == reasons and (not derived) == go}")
    if "v1" not in seen or "v2" not in seen:
        print("missing v1 or v2 sealed summary block", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
