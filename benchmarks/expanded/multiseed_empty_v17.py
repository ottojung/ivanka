"""Bounded v17 multi-seed frequency of the cap-64 dense-jackpot empty outcome.

The binding design is PREDECLARATION-multiseed-empty-rep-v17-20261221.md
(sha256 posted on the Antonina board before any case or arm). This is an
independent replication on fresh seeds of the v8 question, not a rerun of the
sealed v8 panel. Phases are strictly
ordered: generate and verify cases, run the 51 declared arms with reads only,
seal every output digest, and only then open hidden truth for post hoc
canonical scoring. The assembler never receives truth, labels, seed,
molecule count, cap or gate arguments; cap variants are separate default-off
builds of the same source. No clamp arm is run: this estimates the frequency
of the v6 empty outcome before any reject-versus-clamp attribution.
"""
import argparse
import hashlib
import json
import math
import re
import resource
import subprocess
import time
from pathlib import Path

from .pcr_jackpot_umi_cap_boundary import ensure_noumi_case
from .pcr_jackpot_umi_molecule import (clear_partial, fingerprint,
                                      score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEEDS = tuple(range(25000, 25036))
DETERMINISM_SEED = 25000
NOUMI_SEED = 25036
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_PAIRS = 2000
PRIMARY_CAP = 64
RELIEF_CAP = 128
PREDECLARATION_SHA256 = (
    "d4ba6398fe145e3226eaa7f09205b5719e3c449687b8509a383d6fb8a57b2be8")
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
Z95 = 1.959963984540054
MIN_BINDING_SEEDS = 30
# Verified sealed v8 panel (pushed branch e570c496: SEAL 51/51 matches runs;
# summary empty_count=1 of 12). Used only for the predeclared descriptive
# pooled estimate, never for the binding v17 verdict.
V8_EMPTY_COUNT = 1
V8_SEED_COUNT = 12


def dense_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"


def ensure_dense_case(data_root, seed):
    case = Path(data_root) / dense_case_name(seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": "jackpot",
            "seed": seed,
            "pairs": DENSE_PAIRS,
            "umi_molecule_count": DENSE_MOLECULES,
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, DENSE_PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
            umi_molecules=DENSE_MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def declared_arms():
    """Exactly the 51 declared run records (50 cells plus one repeat)."""
    declared = []
    for seed in DENSE_SEEDS:
        for arm in ("off", "on64", "on128", "trace"):
            declared.append((f"{arm}-s{seed}", arm, "dense", seed))
    declared.append((f"on64-r-s{DETERMINISM_SEED}", "on64", "dense",
                     DETERMINISM_SEED))
    for arm in ("off", "on64"):
        declared.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    return declared


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_arm(binary, case, output, log_path):
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(
            [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
             "--reads2", str(case / "reads" / "R2.fastq.gz"),
             "--output", str(output)],
            env={}, capture_output=True, text=True, check=False,
            timeout=WALL_SECONDS, preexec_fn=limits)
        rc, stderr, stdout = result.returncode, result.stderr, result.stdout
    except subprocess.TimeoutExpired as error:
        rc = "timeout"
        stderr = (error.stderr or "") if isinstance(error.stderr, str) else ""
        stdout = (error.stdout or "") if isinstance(error.stdout, str) else ""
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(stderr + stdout)
    record = {"rc": rc,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": hashlib.sha256(
                  Path(log_path).read_bytes()).hexdigest()}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


COPYDIST = re.compile(
    r"^COPYDIST entries=(?P<entries>\d+) cap=(?P<cap>\d+) "
    r"maxcopies=(?P<maxcopies>\d+) over=(?P<over>\d+)", re.MULTILINE)
REASON = re.compile(r"reason=(?P<reason>[\w-]+)")
MAXCOPIES = re.compile(r"maxcopies=(?P<maxcopies>\d+)")


def trace_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = [match.groupdict() for match in COPYDIST.finditer(text)]
    reasons = {}
    ext_max = 0
    for line in text.splitlines():
        if not line.startswith(("SEEDDEC", "EXTDEC")):
            continue
        match = REASON.search(line)
        if match:
            reason = match.group("reason")
            reasons[reason] = reasons.get(reason, 0) + 1
        if line.startswith("EXTDEC"):
            count = MAXCOPIES.search(line)
            if count:
                ext_max = max(ext_max, int(count.group("maxcopies")))
    return {"copydist": [{key: int(value) for key, value in row.items()}
                         for row in distributions],
            "copydist_count": len(distributions),
            "reason_counts": reasons,
            "ext_maxcopies": ext_max}


def wilson(k, n, z=Z95):
    """Two-sided Wilson score interval for k successes out of n."""
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = (z / denominator) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [max(0.0, center - half), min(1.0, center + half)]


def classify(per_seed, trace_info):
    """Apply the predeclared per-seed observables; no post hoc exclusion."""
    rows = {}
    for seed, arms in per_seed.items():
        off, on64, on128 = arms["off"], arms["on64"], arms["on128"]
        info = trace_info[seed]
        copydist = info["copydist"][0] if info["copydist"] else {}
        rows[seed] = {
            "informative": (off["contig_count"] >= 1
                            and off["truth31_union_recovery"] >= 0.5),
            "binding": bool(copydist)
                       and (copydist.get("maxcopies", 0) > PRIMARY_CAP
                            or copydist.get("over", 0) > 0
                            or info["reason_counts"].get("cap", 0) > 0
                            or on128["sha256"] != on64["sha256"]),
            "empty": on64["contig_count"] == 0,
            "catastrophic": on64["truth31_union_recovery"] < 0.5,
            "on128_nonempty_when_empty": on128["contig_count"] >= 1,
            "maxcopies": copydist.get("maxcopies"),
            "over": copydist.get("over"),
            "off_truth31": off["truth31_union_recovery"],
            "on64_truth31": on64["truth31_union_recovery"],
            "on128_truth31": on128["truth31_union_recovery"],
        }
    return rows


def decide(summary):
    if not summary["validity_ok"]:
        return "INVALID", list(summary["validity_failures"])
    if summary["binding_seeds"] < MIN_BINDING_SEEDS:
        return "INCONCLUSIVE-REGIME", [
            f"fewer-than-{MIN_BINDING_SEEDS}-binding-seeds"]
    k = summary["empty_count"]
    if k == 0:
        return "V6-EMPTY-NOT-OBSERVED", []
    if k == len(DENSE_SEEDS):
        return "V6-EMPTY-UNIVERSAL", []
    return "V6-EMPTY-REPLICATED", []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "on128": args.on128_bin, "trace": args.trace_bin}

    cases = {}
    for seed in DENSE_SEEDS:
        cases[("dense", seed)] = ensure_dense_case(args.data_root, seed)
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    manifests = {f"{kind}-{seed}": json.loads((case / "manifest.json").read_text())
                 for (kind, seed), case in cases.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    records = {}
    case_names = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["label"] / f"{row['case']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[row["label"]] = record
                case_names[row["label"]] = row["case"]
    for label, arm, kind, seed in declared_arms():
        case = cases[(kind, seed)]
        case_names[label] = case.name
        if label in records:
            continue
        output = out_dir / label / f"{case.name}.fasta"
        log = out_dir / "logs" / label / f"{case.name}.log"
        record = run_arm(binaries[arm], case, output, log)
        records[label] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"label": label, "arm": arm, "kind": kind,
                                     "seed": seed, "case": case.name,
                                     "record": record}, sort_keys=True) + "\n")
    seal_outputs(out_dir, {(label, case_names[label]): record
                           for label, record in records.items()})
    for line in (out_dir / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        if fingerprint(out_dir / relative) != digest:
            raise ValueError(f"seal mismatch before truth: {relative}")

    def scored(label, kind, seed):
        case = cases[(kind, seed)]
        if records[label]["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0,
                    "sha256": records[label]["sha256"],
                    "rc": records[label]["rc"]}
        result = score_output(case, out_dir / label / f"{case.name}.fasta")
        result["sha256"] = records[label]["sha256"]
        result["rc"] = records[label]["rc"]
        return result

    per_seed = {}
    trace_info = {}
    for seed in DENSE_SEEDS:
        per_seed[seed] = {arm: scored(f"{arm}-s{seed}", "dense", seed)
                          for arm in ("off", "on64", "on128", "trace")}
        trace_info[seed] = trace_summary(
            out_dir / "logs" / f"trace-s{seed}" / f"{dense_case_name(seed)}.log")
    rows = classify(per_seed, trace_info)

    empty_count = sum(row["empty"] for row in rows.values())
    catastrophic_count = sum(row["catastrophic"] for row in rows.values())
    binding_seeds = sum(row["binding"] for row in rows.values())
    validity_failures = []
    if not all(record["rc"] == 0 for record in records.values()):
        validity_failures.append("V1-arm-exit")
    if not all(info["copydist_count"] == 1 for info in trace_info.values()):
        validity_failures.append("V2-copydist-summary-count")
    if (records[f"on64-r-s{DETERMINISM_SEED}"]["sha256"]
            != records[f"on64-s{DETERMINISM_SEED}"]["sha256"]
            or records[f"on64-s{DETERMINISM_SEED}"]["sha256"] is None):
        validity_failures.append("V3-determinism")
    if (records["off-noumi"]["sha256"] != records["on64-noumi"]["sha256"]
            or records["off-noumi"]["sha256"] is None):
        validity_failures.append("V4-no-umi-identity")
    for seed in DENSE_SEEDS:
        if per_seed[seed]["trace"]["sha256"] != per_seed[seed]["on64"]["sha256"]:
            validity_failures.append(f"V5-trace-wiring-s{seed}")
    for seed in DENSE_SEEDS:
        if not rows[seed]["informative"]:
            validity_failures.append(f"V6-baseline-degenerate-s{seed}")
    pooled_empty = empty_count + V8_EMPTY_COUNT
    pooled_n = len(DENSE_SEEDS) + V8_SEED_COUNT
    summary = {
        "schema": "ivanka.multiseed-empty-v17.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_tip": "84611ffcd90fa224ad65136463558d8efefb45c3",
        "origin_main": "be7adba73a3144d26e4f70184a7c191d5ba54a83",
        "dense_seeds": list(DENSE_SEEDS), "noumi_seed": NOUMI_SEED,
        "dense_pairs": DENSE_PAIRS, "dense_molecules": DENSE_MOLECULES,
        "primary_cap": PRIMARY_CAP, "relief_cap": RELIEF_CAP,
        "binaries": {name: {"path": str(path), "sha256": fingerprint(path)}
                     for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in rows.items()},
        "binding_seeds": binding_seeds,
        "empty_count": empty_count,
        "catastrophic_count": catastrophic_count,
        "empty_frequency": empty_count / len(DENSE_SEEDS),
        "catastrophic_frequency": catastrophic_count / len(DENSE_SEEDS),
        "empty_wilson95": wilson(empty_count, len(DENSE_SEEDS)),
        "catastrophic_wilson95": wilson(catastrophic_count, len(DENSE_SEEDS)),
        "on128_nonempty_when_empty": sum(
            row["empty"] and row["on128_nonempty_when_empty"]
            for row in rows.values()),
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
        "v8_panel_empty_count": V8_EMPTY_COUNT,
        "v8_panel_seed_count": V8_SEED_COUNT,
        "pooled_empty_count": pooled_empty,
        "pooled_seed_count": pooled_n,
        "pooled_frequency_descriptive": pooled_empty / pooled_n,
        "pooled_wilson95_descriptive": wilson(pooled_empty, pooled_n),
    }
    decision, reasons = decide(summary)
    summary["decision"] = decision
    summary["reasons"] = reasons
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"decision": decision, "reasons": reasons,
                      "binding_seeds": binding_seeds,
                      "empty_count": empty_count,
                      "catastrophic_count": catastrophic_count,
                      "empty_wilson95": summary["empty_wilson95"],
                      "on128_nonempty_when_empty":
                          summary["on128_nonempty_when_empty"],
                      "validity_failures": validity_failures,
                      "per_seed": {str(seed): {
                          key: row[key] for key in
                          ("binding", "empty", "catastrophic", "maxcopies",
                           "on64_truth31", "off_truth31", "on128_truth31")}
                          for seed, row in rows.items()}},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
