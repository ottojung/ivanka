"""Independent v17 verifier: re-derive every gate and the verdict from bytes.

This script does NOT import the v17 runner. It reads the sealed run records,
verifies the seal, re-scores every dense arm with the unchanged canonical
score_output, re-parses the trace logs, re-applies the predeclared validity
gates and decision rule, and compares its own result with out/summary.json.

Usage (after the runner has sealed everything):
  PYTHONPATH=.:benchmarks python -m benchmarks.expanded.verify_multiseed_empty_v17 \
      --root /tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221
"""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from .pcr_jackpot_umi_molecule import score_output

DENSE_SEEDS = tuple(range(25000, 25036))
NOUMI_SEED = 25036
DETERMINISM_SEED = 25000
PRIMARY_CAP = 64
MIN_BINDING_SEEDS = 30
Z95 = 1.959963984540054
PREDECLARATION_SHA256 = (
    "d4ba6398fe145e3226eaa7f09205b5719e3c449687b8509a383d6fb8a57b2be8")
V8_EMPTY_COUNT = 1
V8_SEED_COUNT = 12
DENSE_MOLECULES = 520


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wilson(k, n, z=Z95):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = (z / denominator) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [max(0.0, center - half), min(1.0, center + half)]


def trace_info(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = re.findall(
        r"^COPYDIST entries=(\d+) cap=(\d+) maxcopies=(\d+) over=(\d+)",
        text, re.MULTILINE)
    reasons = {}
    for line in text.splitlines():
        if not line.startswith(("SEEDDEC", "EXTDEC")):
            continue
        match = re.search(r"reason=([\w-]+)", line)
        if match:
            reasons[match.group(1)] = reasons.get(match.group(1), 0) + 1
    return {"copydist": [dict(zip(("entries", "cap", "maxcopies", "over"),
                                 map(int, row))) for row in distributions],
            "reason_counts": reasons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    out = root / "evidence" / "out"
    data = root / "data"

    problems = []
    pre = root / "ivanka" / "benchmarks" / "expanded" / (
        "PREDECLARATION-multiseed-empty-rep-v17-20261221.md")
    if digest(pre) != PREDECLARATION_SHA256:
        problems.append("predeclaration digest mismatch")

    records = {}
    for line in (out / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["label"] in records:
            problems.append(f"duplicate record {row['label']}")
        records[row["label"]] = row
    if len(records) != 147:
        problems.append(f"record count {len(records)} != 147")
    for label, row in records.items():
        output = out / label / f"{row['case']}.fasta"
        record = row["record"]
        if not output.is_file():
            problems.append(f"missing output {label}")
            continue
        if digest(output) != record["sha256"]:
            problems.append(f"output digest mismatch {label}")
        if record["rc"] != 0:
            problems.append(f"nonzero rc {label}: {record['rc']}")
    seal = {}
    for line in (out / "SEAL.sha256").read_text().splitlines():
        value, relative = line.split("  ", 1)
        seal[relative] = value
    if len(seal) != 147:
        problems.append(f"seal count {len(seal)} != 147")
    for label, row in records.items():
        relative = f"{label}/{row['case']}.fasta"
        if seal.get(relative) != row["record"]["sha256"]:
            problems.append(f"seal mismatch {relative}")

    scored = {}
    for seed in DENSE_SEEDS:
        case = data / f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"
        for arm in ("off", "on64", "on128", "trace"):
            label = f"{arm}-s{seed}"
            if records[label]["record"]["rc"] != 0:
                scored[label] = {"contig_count": 0,
                                 "truth31_union_recovery": 0.0,
                                 "sha256": records[label]["record"]["sha256"]}
            else:
                result = score_output(case, out / label / f"{case.name}.fasta")
                result["sha256"] = records[label]["record"]["sha256"]
                scored[label] = result

    rows = {}
    for seed in DENSE_SEEDS:
        arms = {arm: scored[f"{arm}-s{seed}"]
                for arm in ("off", "on64", "on128", "trace")}
        info = trace_info(
            out / "logs" / f"trace-s{seed}" / (
                f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}.log"))
        distribution = info["copydist"][0] if info["copydist"] else {}
        rows[seed] = {
            "informative": (arms["off"]["contig_count"] >= 1
                            and arms["off"]["truth31_union_recovery"] >= 0.5),
            "binding": bool(distribution)
                       and (distribution.get("maxcopies", 0) > PRIMARY_CAP
                            or distribution.get("over", 0) > 0
                            or info["reason_counts"].get("cap", 0) > 0
                            or arms["on128"]["sha256"] != arms["on64"]["sha256"]),
            "empty": arms["on64"]["contig_count"] == 0,
            "catastrophic": arms["on64"]["truth31_union_recovery"] < 0.5,
            "on128_nonempty_when_empty": arms["on128"]["contig_count"] >= 1,
            "maxcopies": distribution.get("maxcopies"),
            "off_truth31": arms["off"]["truth31_union_recovery"],
            "on64_truth31": arms["on64"]["truth31_union_recovery"],
            "on128_truth31": arms["on128"]["truth31_union_recovery"],
        }

    failures = []
    if any(row["rc"] != 0 for row in (r["record"] for r in records.values())):
        failures.append("V1-arm-exit")
    if any(len(trace_info(
            out / "logs" / f"trace-s{seed}" / (
                f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}.log")
            )["copydist"]) != 1 for seed in DENSE_SEEDS):
        failures.append("V2-copydist-summary-count")
    if (records[f"on64-r-s{DETERMINISM_SEED}"]["record"]["sha256"]
            != records[f"on64-s{DETERMINISM_SEED}"]["record"]["sha256"]):
        failures.append("V3-determinism")
    if records["off-noumi"]["record"]["sha256"] != records["on64-noumi"]["record"]["sha256"]:
        failures.append("V4-no-umi-identity")
    for seed in DENSE_SEEDS:
        if scored[f"trace-s{seed}"]["sha256"] != scored[f"on64-s{seed}"]["sha256"]:
            failures.append(f"V5-trace-wiring-s{seed}")
    for seed in DENSE_SEEDS:
        if not rows[seed]["informative"]:
            failures.append(f"V6-baseline-degenerate-s{seed}")

    empty = sum(row["empty"] for row in rows.values())
    catastrophic = sum(row["catastrophic"] for row in rows.values())
    binding = sum(row["binding"] for row in rows.values())
    if failures:
        decision = "INVALID"
    elif binding < MIN_BINDING_SEEDS:
        decision = "INCONCLUSIVE-REGIME"
    elif empty == 0:
        decision = "V6-EMPTY-NOT-OBSERVED"
    elif empty == len(DENSE_SEEDS):
        decision = "V6-EMPTY-UNIVERSAL"
    else:
        decision = "V6-EMPTY-REPLICATED"

    summary = json.loads((out / "summary.json").read_text())
    if summary.get("decision") != decision:
        problems.append(
            f"decision mismatch: verifier {decision} vs summary {summary.get('decision')}")
    if summary.get("validity_failures") != failures:
        problems.append(
            f"validity mismatch: verifier {failures} vs summary {summary.get('validity_failures')}")
    for key, value in (("binding_seeds", binding), ("empty_count", empty),
                       ("catastrophic_count", catastrophic)):
        if summary.get(key) != value:
            problems.append(f"{key} mismatch: verifier {value} vs summary {summary.get(key)}")
    for seed, row in rows.items():
        for key in ("binding", "empty", "catastrophic", "informative"):
            if summary["per_seed"][str(seed)][key] != row[key]:
                problems.append(f"per-seed mismatch {seed} {key}")
    if [round(x, 12) for x in summary.get("empty_wilson95", [])] != \
            [round(x, 12) for x in wilson(empty, len(DENSE_SEEDS))]:
        problems.append("empty Wilson mismatch")
    pooled = empty + V8_EMPTY_COUNT
    pooled_n = len(DENSE_SEEDS) + V8_SEED_COUNT
    if summary.get("pooled_empty_count") != pooled or summary.get("pooled_seed_count") != pooled_n:
        problems.append("pooled counts mismatch")
    result = {
        "schema": "ivanka.multiseed-empty-v17.verification.v1",
        "predeclaration_sha256": digest(pre),
        "records": len(records),
        "seal_entries": len(seal),
        "binding_seeds": binding,
        "empty_count": empty,
        "catastrophic_count": catastrophic,
        "empty_frequency": empty / len(DENSE_SEEDS),
        "empty_wilson95": wilson(empty, len(DENSE_SEEDS)),
        "catastrophic_frequency": catastrophic / len(DENSE_SEEDS),
        "catastrophic_wilson95": wilson(catastrophic, len(DENSE_SEEDS)),
        "pooled_empty_count_descriptive": pooled,
        "pooled_seed_count_descriptive": pooled_n,
        "pooled_frequency_descriptive": pooled / pooled_n,
        "pooled_wilson95_descriptive": wilson(pooled, pooled_n),
        "decision": decision,
        "validity_failures": failures,
        "problems": problems,
    }
    (root / "evidence" / "verify-v17.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    (root / "evidence" / "scoring-v17.json").write_text(
        json.dumps({"schema": "ivanka.multiseed-empty-v17.scoring.v1",
                    "predeclaration_sha256": digest(pre),
                    "arms": scored, "per_seed": rows},
                   indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    if problems:
        raise SystemExit(f"independent verification found {len(problems)} problems")


if __name__ == "__main__":
    main()
