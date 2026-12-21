"""Bounded v18 reject-versus-clamp attribution of the cap-64 empty assembly.

The binding design is PREDECLARATION-reject-clamp-v18-20261221.md (sha256
posted on the Antonina board before any case or arm). Phases are strictly
ordered: generate and verify cases, run the 249 declared arms with reads only,
seal every output digest, and only then open hidden truth for post hoc
canonical scoring. The assembler never receives truth, labels, seed, molecule
count, cap or gate arguments; cap variants are separate default-off builds of
the same source.

Fresh panel arms per seed: off, on64 (cap-64 reject), clamp (cap-64 clamp),
on128 (relief cap) and trace (cap-64 reject diagnostic). The reused v17
empty-seed cases get only the missing clamp arms and a traceclamp diagnostic;
their sealed v17 outputs are reused read-only as declared context.
"""
import argparse
import hashlib
import json
import re
import resource
import shutil
import subprocess
import time
from pathlib import Path

from .pcr_jackpot_umi_molecule import (clear_partial, fingerprint,
                                      score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEEDS = tuple(range(25100, 25148))
NOUMI_SEED = 25148
REPEAT_SEED = 25100
DIAGNOSTIC_SEEDS = (25011, 25016, 25027)
TRACECLAMP_SEED = 25011
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_PAIRS = 2000
PRIMARY_CAP = 64
MIN_BINDING_SEEDS = 40
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
NONINFERIORITY = -0.005
PREDECLARATION_SHA256 = (
    "67339203cc0c5e1a76877dac777af35817cbbb6925f6e4e66d659d29f1601a21")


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


def ensure_noumi_case(data_root, seed):
    case = Path(data_root) / f"pcr_jackpot-s{seed:03d}"
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("synthetic_mode") is not None
                or manifest.get("seed") != seed
                or manifest.get("pairs") != NOUMI_PAIRS):
            raise ValueError(f"existing case is not the declared no-UMI case: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, NOUMI_PAIRS)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_diagnostic_case(data_root, v17_data_root, seed):
    """Copy one declared v17 case read-only, verifying both copies' digests."""
    source = Path(v17_data_root) / dense_case_name(seed)
    manifest = json.loads((source / "manifest.json").read_text())
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "jackpot",
                "seed": seed, "pairs": DENSE_PAIRS,
                "umi_molecule_count": DENSE_MOLECULES}
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"v17 source case is not the declared pool: {source}")
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(source / relative) != manifest["sha256"][relative]:
            raise ValueError(f"v17 source read digest mismatch: {source}/{relative}")
    case = Path(data_root) / dense_case_name(seed)
    if not case.exists():
        shutil.copytree(source, case)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"copied read digest mismatch: {case}/{relative}")
    return case


def declared_arms():
    """Exactly the 249 declared run records, no retry."""
    declared = []
    for seed in DENSE_SEEDS:
        for arm in ("off", "on64", "clamp", "on128", "trace"):
            declared.append((f"{arm}-s{seed}", arm, "dense", seed))
    for arm in ("on64", "clamp"):
        declared.append((f"{arm}-r-s{REPEAT_SEED}", arm, "dense", REPEAT_SEED))
    for arm in ("off", "on64", "clamp"):
        declared.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    for seed in DIAGNOSTIC_SEEDS:
        declared.append((f"clamp-d-s{seed}", "clamp", "diagnostic", seed))
    declared.append((f"traceclamp-d-s{TRACECLAMP_SEED}", "traceclamp",
                     "diagnostic", TRACECLAMP_SEED))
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
ENTRIES = re.compile(r"entries=(?P<entries>\d+)")
MAXCOPIES = re.compile(r"maxcopies=(?P<maxcopies>\d+)")


def trace_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = [match.groupdict() for match in COPYDIST.finditer(text)]
    reasons = {}
    cap_with_entries = 0
    ext_max = 0
    for line in text.splitlines():
        if not line.startswith(("SEEDDEC", "EXTDEC")):
            continue
        match = REASON.search(line)
        if match:
            reason = match.group("reason")
            reasons[reason] = reasons.get(reason, 0) + 1
            entries = ENTRIES.search(line)
            if reason == "cap" and entries and int(entries.group("entries")) >= 1:
                cap_with_entries += 1
        if line.startswith("EXTDEC"):
            count = MAXCOPIES.search(line)
            if count:
                ext_max = max(ext_max, int(count.group("maxcopies")))
    return {"copydist": [{key: int(value) for key, value in row.items()}
                         for row in distributions],
            "copydist_count": len(distributions),
            "reason_counts": reasons,
            "cap_with_entries": cap_with_entries,
            "ext_maxcopies": ext_max}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = (z / denominator) * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return [max(0.0, center - half), min(1.0, center + half)]


def classify(per_seed, trace_info):
    rows = {}
    for seed, arms in per_seed.items():
        off, on64, clamp, on128 = (arms["off"], arms["on64"], arms["clamp"],
                                  arms["on128"])
        info = trace_info[seed]
        copydist = info["copydist"][0] if info["copydist"] else {}
        empty = on64["contig_count"] == 0
        row = {
            "informative": (off["contig_count"] >= 1
                            and off["truth31_union_recovery"] >= 0.5),
            "binding": bool(copydist)
                       and (copydist.get("maxcopies", 0) > PRIMARY_CAP
                            or copydist.get("over", 0) > 0
                            or info["reason_counts"].get("cap", 0) > 0
                            or on128["sha256"] != on64["sha256"]),
            "empty": empty,
            "catastrophic": on64["truth31_union_recovery"] < 0.5,
            "clamp_nonempty": clamp["contig_count"] >= 1,
            "clamp_restores": (clamp["contig_count"] >= 1
                               and clamp["truth31_union_recovery"] >= 0.5),
            "clamp_nonempty_not_restored": (clamp["contig_count"] >= 1
                                           and clamp["truth31_union_recovery"] < 0.5),
            "clamp_still_empty": clamp["contig_count"] == 0,
            "clamp_new_catastrophe": (not empty
                                      and on64["truth31_union_recovery"] >= 0.5
                                      and clamp["truth31_union_recovery"] < 0.5),
            "delta_truth31": (clamp["truth31_union_recovery"]
                              - on64["truth31_union_recovery"]),
            "contig_count_differs_truth_equal": (
                clamp["contig_count"] != on64["contig_count"]
                and clamp["truth31_union_recovery"]
                == on64["truth31_union_recovery"]),
            "maxcopies": copydist.get("maxcopies"),
            "over": copydist.get("over"),
            "off_truth31": off["truth31_union_recovery"],
            "on64_truth31": on64["truth31_union_recovery"],
            "clamp_truth31": clamp["truth31_union_recovery"],
            "on128_truth31": on128["truth31_union_recovery"],
        }
        rows[seed] = row
    return rows


def decide(summary):
    if not summary["validity_ok"]:
        return "INVALID", list(summary["validity_failures"])
    if summary["binding_seeds"] < MIN_BINDING_SEEDS:
        return "INCONCLUSIVE-REGIME", [
            f"fewer-than-{MIN_BINDING_SEEDS}-binding-seeds"]
    e = summary["empty_count"]
    h = summary["clamp_restored_count"]
    g = summary["clamp_new_catastrophe_count"]
    mean_dt = summary["mean_delta_truth31_nonempty"]
    if e == 0:
        return "INCONCLUSIVE-NO-EMPTY", []
    if h == e and g == 0 and mean_dt >= NONINFERIORITY:
        return "REJECTION-CAUSES-EMPTY", []
    if h == e:
        return "REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR", []
    if h > 0:
        return "PARTIAL-REJECTION-CONTRIBUTES", []
    return "EMPTINESS-NOT-ATTRIBUTABLE-TO-REJECTION", []


def read_seal(path):
    entries = {}
    for line in Path(path).read_text().splitlines():
        digest, relative = line.split("  ", 1)
        entries[relative] = digest
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v17-root", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    parser.add_argument("--traceclamp-bin", type=Path, required=True)
    args = parser.parse_args()

    repository = Path(__file__).resolve().parents[2]
    predeclaration = (repository / "benchmarks" / "expanded"
                      / "PREDECLARATION-reject-clamp-v18-20261221.md")
    if (hashlib.sha256(predeclaration.read_bytes()).hexdigest()
            != PREDECLARATION_SHA256):
        raise SystemExit("predeclaration digest mismatch: refusing to run")

    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "clamp": args.clamp_bin, "on128": args.on128_bin,
                "trace": args.trace_bin, "traceclamp": args.traceclamp_bin}

    cases = {}
    for seed in DENSE_SEEDS:
        cases[("dense", seed)] = ensure_dense_case(args.data_root, seed)
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(args.data_root, NOUMI_SEED)
    for seed in DIAGNOSTIC_SEEDS:
        cases[("diagnostic", seed)] = ensure_diagnostic_case(
            args.data_root, args.v17_root / "data", seed)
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
                          for arm in ("off", "on64", "clamp", "on128", "trace")}
        trace_info[seed] = trace_summary(
            out_dir / "logs" / f"trace-s{seed}" / f"{dense_case_name(seed)}.log")
    rows = classify(per_seed, trace_info)

    # Reused v17 diagnostic context, verified against the v17 seal.
    v17_seal = read_seal(args.v17_root / "evidence" / "out" / "SEAL.sha256")
    reused = {}
    for seed in DIAGNOSTIC_SEEDS:
        name = dense_case_name(seed)
        arm_scores = {}
        for arm in ("off", "on64", "on128", "trace"):
            relative = f"{arm}-s{seed}/{name}.fasta"
            path = args.v17_root / "evidence" / "out" / relative
            if fingerprint(path) != v17_seal[relative]:
                raise ValueError(f"v17 seal mismatch: {relative}")
            arm_scores[arm] = score_output(cases[("diagnostic", seed)], path)
            arm_scores[arm]["sha256"] = v17_seal[relative]
        clamp = scored(f"clamp-d-s{seed}", "diagnostic", seed)
        reused[seed] = {"v17": arm_scores, "v18_clamp": clamp}
    traceclamp_info = trace_summary(
        out_dir / "logs" / f"traceclamp-d-s{TRACECLAMP_SEED}"
        / f"{dense_case_name(TRACECLAMP_SEED)}.log")
    reused[TRACECLAMP_SEED]["v18_traceclamp"] = {
        "sha256": records[f"traceclamp-d-s{TRACECLAMP_SEED}"]["sha256"],
        "trace": traceclamp_info}
    (out_dir / "diagnostic-v17.json").write_text(
        json.dumps(reused, indent=2, sort_keys=True) + "\n")

    empty = [seed for seed, row in rows.items() if row["empty"]]
    nonempty = [seed for seed, row in rows.items() if not row["empty"]]
    deltas = [rows[seed]["delta_truth31"] for seed in nonempty]
    validity_failures = []
    expected = {
        "off": "6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854",
        "on64": "ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9",
        "on128": "cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f",
        "trace": "bf40605f328054c25b3bb0544a77e3ad6f0d45ca6c8d6e1b0766be514ccd6d09",
    }
    for arm, digest in expected.items():
        if fingerprint(binaries[arm]) != digest:
            validity_failures.append(f"V0-binary-{arm}")
    if not all(record["rc"] == 0 for record in records.values()):
        validity_failures.append("V1-arm-exit")
    if (records[f"on64-r-s{REPEAT_SEED}"]["sha256"]
            != records[f"on64-s{REPEAT_SEED}"]["sha256"]
            or records[f"clamp-r-s{REPEAT_SEED}"]["sha256"]
            != records[f"clamp-s{REPEAT_SEED}"]["sha256"]
            or records[f"clamp-s{REPEAT_SEED}"]["sha256"] is None):
        validity_failures.append("V2-determinism")
    noumi = [records[f"{arm}-noumi"]["sha256"]
             for arm in ("off", "on64", "clamp")]
    if len(set(noumi)) != 1 or noumi[0] is None:
        validity_failures.append("V3-no-umi-identity")
    for seed in DENSE_SEEDS:
        if per_seed[seed]["trace"]["sha256"] != per_seed[seed]["on64"]["sha256"]:
            validity_failures.append(f"V4-trace-wiring-s{seed}")
    if (reused[TRACECLAMP_SEED]["v18_traceclamp"]["sha256"]
            != reused[TRACECLAMP_SEED]["v18_clamp"]["sha256"]):
        validity_failures.append("V4-traceclamp-wiring")
    if not all(info["copydist_count"] == 1 for info in trace_info.values()):
        validity_failures.append("V5-copydist-summary-count")
    if traceclamp_info["cap_with_entries"] > 0:
        validity_failures.append("V5-traceclamp-cap-rejection")
    for seed in DENSE_SEEDS:
        if not rows[seed]["informative"]:
            validity_failures.append(f"V6-baseline-degenerate-s{seed}")
    for seed in DIAGNOSTIC_SEEDS:
        v17 = reused[seed]["v17"]
        if not (v17["on64"]["contig_count"] == 0
                and v17["on64"]["truth31_union_recovery"] == 0
                and v17["off"]["truth31_union_recovery"] >= 0.5
                and v17["on128"]["contig_count"] >= 1):
            validity_failures.append(f"V8-v17-diagnostic-s{seed}")
    binding = sum(row["binding"] for row in rows.values())
    summary = {
        "schema": "ivanka.reject-clamp-v18.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_tip": "84611ffcd90fa224ad65136463558d8efefb45c3",
        "origin_main": "f1a28fc67e806485a1c783a85a68249c883abe69",
        "dense_seeds": list(DENSE_SEEDS), "noumi_seed": NOUMI_SEED,
        "diagnostic_seeds": list(DIAGNOSTIC_SEEDS),
        "dense_pairs": DENSE_PAIRS, "dense_molecules": DENSE_MOLECULES,
        "primary_cap": PRIMARY_CAP,
        "binaries": {name: {"path": str(path), "sha256": fingerprint(path)}
                     for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in rows.items()},
        "binding_seeds": binding,
        "empty_count": len(empty), "empty_seeds": empty,
        "catastrophic_count": sum(row["catastrophic"] for row in rows.values()),
        "clamp_restored_count": sum(rows[s]["clamp_restores"] for s in empty),
        "clamp_restored_seeds": [s for s in empty if rows[s]["clamp_restores"]],
        "clamp_nonempty_not_restored_count": sum(
            rows[s]["clamp_nonempty_not_restored"] for s in empty),
        "clamp_still_empty_count": sum(rows[s]["clamp_still_empty"] for s in empty),
        "clamp_new_catastrophe_count": sum(
            row["clamp_new_catastrophe"] for row in rows.values()),
        "mean_delta_truth31_nonempty": (sum(deltas) / len(deltas)
                                        if deltas else 0.0),
        "empty_wilson95": wilson(len(empty), len(DENSE_SEEDS)),
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
    }
    decision, reasons = decide(summary)
    summary["decision"] = decision
    summary["reasons"] = reasons
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "decision": decision, "reasons": reasons,
        "binding_seeds": binding, "empty_count": len(empty),
        "empty_seeds": empty,
        "clamp_restored_count": summary["clamp_restored_count"],
        "clamp_nonempty_not_restored_count":
            summary["clamp_nonempty_not_restored_count"],
        "clamp_still_empty_count": summary["clamp_still_empty_count"],
        "clamp_new_catastrophe_count": summary["clamp_new_catastrophe_count"],
        "mean_delta_truth31_nonempty": summary["mean_delta_truth31_nonempty"],
        "validity_failures": validity_failures,
        "diagnostic_v17": {str(seed): {
            "on64_T": reused[seed]["v17"]["on64"]["truth31_union_recovery"],
            "on128_T": reused[seed]["v17"]["on128"]["truth31_union_recovery"],
            "clamp_T": reused[seed]["v18_clamp"]["truth31_union_recovery"],
            "clamp_contigs": reused[seed]["v18_clamp"]["contig_count"]}
            for seed in DIAGNOSTIC_SEEDS}}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
