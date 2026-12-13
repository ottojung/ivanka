"""Apply the predeclared cap-binding rule to the sealed records."""
import json

import harness as h

TARGET_KEY = "dense/pcr_jackpot-jackpot-m520-s17000"
DEEP_KEYS = [f"dense/pcr_jackpot-jackpot-m520-s{seed}" for seed in range(17130, 17136)]
TARGET_DELTA_PIN = -56.02240896358671


def load():
    runs = h.read_records(h.OUT / "runs.jsonl")
    summary = json.loads((h.OUT / "summary.json").read_text())
    trace = json.loads((h.OUT / "trace.json").read_text())
    seal = [line.split("  ", 1) for line in
            (h.OUT / "SEAL.sha256").read_text().splitlines() if line]
    return runs, summary, trace, seal


def integrity(runs, seal):
    keys = {(r["arm"], r["panel"], r["case"]) for r in runs}
    seal_ok = all(h.sha256_file(h.OUT / relative) == digest
                  for digest, relative in seal)
    by_key = {(r["arm"], r["panel"], r["case"]): r for r in runs}
    trace_identity = True
    for (arm, panel, case), record in by_key.items():
        if arm != "trace":
            continue
        base = by_key.get(("on64", panel, case))
        trace_identity &= bool(base) and base["output_sha256"] == record["output_sha256"]
    noumi = [r for r in runs if r["panel"] == "noumi"]
    noumi_identity = len({r["output_sha256"] for r in noumi}) == 1
    checks = {
        "records_38": len(runs) == 38,
        "unique_records": len(keys) == len(runs),
        "all_rc0_with_output": all(r["rc"] == 0 and r["output_sha256"]
                                  for r in runs),
        "seal_38": len(seal) == 38 and seal_ok,
        "trace_equals_on64": trace_identity,
        "noumi_off_equals_on64": noumi_identity,
    }
    return all(checks.values()), checks


def binding(entry):
    copies = entry["copy_distribution"]
    maximum = copies.get("maxcopies")
    return maximum is not None and maximum > 64


def has_cap_rejection(entry):
    return ("cap" in entry["seed_decisions"]["reasons"]
            or "cap" in entry["extension_decisions"]["reasons"])


def classify(summary, trace, key):
    entry = summary[key]
    traced = trace[key]
    maximum = traced["copy_distribution"].get("maxcopies")
    if maximum is not None and maximum > 128:
        return "ABOVE-128"
    if entry["on64_equals_off"]:
        return "NO-EFFECT"
    if entry["on128_equals_on64"]:
        return "CAP-NOT-CAUSAL"
    off = entry["arms"]["off"]
    on64 = entry["arms"]["on64"]
    on128 = entry["arms"]["on128"]
    del off
    del on64
    if (on128["truth31_union_recovery"] > entry["arms"]["on64"]["truth31_union_recovery"] + 1e-12
            and on128["score"] > entry["arms"]["on64"]["score"]):
        return "CAP-TRUNCATION"
    return "CAP-DIFFERS-NO-RECOVERY"


def rule(summary, trace):
    deep = [key for key in DEEP_KEYS if binding(trace[key])]
    power = len(deep) >= 5 and sum(1 for key in DEEP_KEYS
                                  if has_cap_rejection(trace[key])) >= 5
    target = summary[TARGET_KEY]
    g2 = abs(target["arms"]["on64"]["delta"] - TARGET_DELTA_PIN) <= 1e-9
    classes = {key: classify(summary, trace, key) for key in deep}
    counts = {}
    for value in classes.values():
        counts[value] = counts.get(value, 0) + 1
    n = len(classes)
    truncation = counts.get("CAP-TRUNCATION", 0)
    not_causal = (counts.get("CAP-NOT-CAUSAL", 0)
                  + counts.get("NO-EFFECT", 0))
    ambiguous = counts.get("CAP-DIFFERS-NO-RECOVERY", 0)
    if not power:
        mechanism = "POWER-FAILED"
        go = False
    elif truncation >= 4 and ambiguous == 0:
        mechanism = "M-cap"
        go = True
    elif truncation == 0 and not_causal >= 4 and ambiguous == 0:
        mechanism = "M-path"
        go = True
    else:
        mechanism = "M-mixed"
        go = False
    target_class = classify(summary, trace, TARGET_KEY)
    return {"G2_target_reproduced": g2,
            "G3_power": power,
            "power_binding_cases": len(deep),
            "deep_seeds_above_64": sorted(
                int(key.rsplit("s", 1)[1]) for key in deep),
            "classes": classes,
            "class_counts": counts,
            "classified": n,
            "target_class": target_class,
            "mechanism": mechanism,
            "GO": go}


def main():
    runs, summary, trace, seal = load()
    g1, checks = integrity(runs, seal)
    result = rule(summary, trace)
    if not g1 or not result["G2_target_reproduced"]:
        verdict = "INVALID"
    else:
        verdict = result["mechanism"]
    record = {"G1": g1, "G1_checks": checks, **result, "verdict": verdict}
    (h.OUT / "verdict.json").write_text(
        json.dumps(record, indent=1, sort_keys=True) + "\n")
    lines = [
        f"G1 integrity          {'PASS' if g1 else 'FAIL'}  {checks}",
        f"G2 target reproduced  {'PASS' if result['G2_target_reproduced'] else 'FAIL'}  "
        f"seed-17000 on64 delta == {TARGET_DELTA_PIN}",
        f"G3 power              {'PASS' if result['G3_power'] else 'FAIL'}  "
        f"{result['power_binding_cases']}/6 deep seeds cap-binding; "
        f"seeds {result['deep_seeds_above_64']}",
        f"target classification  {result['target_class']}",
        f"mechanism             {result['mechanism']}",
        f"GO                    {result['GO']}",
        f"class counts          {result['class_counts']}",
        "",
        "case                                   pairs  d(on64)   d(on128)  maxcp  "
        "tr64  tr128  class",
    ]
    for key in DEEP_KEYS:
        entry = summary[key]
        traced = trace[key]
        lines.append(
            f"{key:38s} {entry['pairs']:5d} "
            f"{entry['arms']['on64']['delta']:9.2f} "
            f"{entry['arms']['on128']['delta']:9.2f} "
            f"{str(traced['copy_distribution'].get('maxcopies')):>5s} "
            f"{entry['arms']['on64']['truth31_union_recovery']:.6f} "
            f"{entry['arms']['on128']['truth31_union_recovery']:.6f}  "
            f"{result['classes'].get(key, 'not-cap-binding')}")
    text = "\n".join(lines) + "\n"
    (h.EVIDENCE / "analysis-capbinding.txt").write_text(text)
    print(text)
    return result["GO"]


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
