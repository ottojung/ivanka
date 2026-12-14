#!/usr/bin/env python3
"""Run the predeclared B2 dense-jackpot loss-versus-exchange follow-up.

Phases are strictly ordered: generate and verify cases, run every arm with
read paths only, seal every output by digest, and only then open the sealed
truth for post hoc scoring.  The assembler never receives a truth, label,
seed, cap or molecule-count argument; cap variants are separate default-off
builds.

Native-only benchmark analysis, not an integrated MiCall panel.
"""
import argparse
import hashlib
import json
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

EXPERIMENT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[4]
for candidate in (REPO, REPO / "benchmarks", SCRIPTS):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)
from benchmarks.expanded.score import reference_truths, read_fasta  # noqa: E402
from benchmarks.raw_multitruth_alignment import score_panel  # noqa: E402
import b2_loss as design  # noqa: E402

WALL_TIMEOUT = 900
MAX_AS = 4_000_000_000
MAX_CPU = 2400
COPY_LINE = re.compile(
    r"^COPYDIST entries=(\d+) cap=(\d+) maxcopies=(\d+) over=(\d+)",
    re.MULTILINE)
GATE_LINE = re.compile(r"^(?:SEEDDEC|EXTDEC) .*?reason=([A-Za-z-]+)")
REASON = re.compile(r"reason=([A-Za-z-]+)")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, payload):
    Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def ensure_case(root, seed, pairs):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / design.case_name(seed)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                "umi_pool": design.UMI_POOL, "seed": seed,
                "pairs": pairs, "umi_molecule_count": design.MOLECULES}
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not declared: {case} {key}")
    else:
        if case.is_dir():
            import shutil
            shutil.rmtree(case)
        manifest = generate_case(
            root, "pcr_jackpot", seed, pairs,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=design.UMI_POOL,
            umi_molecules=design.MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        observed = sha256_file(case / relative)
        if observed != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_noumi_case(root, seed):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / design.noumi_case_name(seed)
    declared = {"family": "pcr_jackpot", "seed": seed,
                "pairs": design.NOUMI_PAIRS}
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing no-UMI case is not declared: {case}")
    else:
        if case.is_dir():
            import shutil
            shutil.rmtree(case)
        manifest = generate_case(root, "pcr_jackpot", seed,
                                 design.NOUMI_PAIRS)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if sha256_file(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def run_arm(binary, case, output, log_path):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    argv = [str(binary),
            "--reads1", str(Path(case) / "reads" / "R1.fastq.gz"),
            "--reads2", str(Path(case) / "reads" / "R2.fastq.gz"),
            "--output", str(output)]

    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (MAX_AS, MAX_AS))
        resource.setrlimit(resource.RLIMIT_CPU, (MAX_CPU, MAX_CPU))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    started = time.monotonic()
    timed_out = False
    try:
        result = subprocess.run(argv, env={}, capture_output=True, text=True,
                                check=False, timeout=WALL_TIMEOUT,
                                preexec_fn=limits)
        rc, stderr, stdout = result.returncode, result.stderr, result.stdout
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = "timeout"
        stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
    elapsed = round(time.monotonic() - started, 3)
    log_path.write_text(stderr + stdout)
    record = {
        "argv": argv,
        "binary_sha256": sha256_file(binary),
        "case": Path(case).name,
        "elapsed_seconds": elapsed,
        "reads_sha256": {
            relative: sha256_file(Path(case) / relative)
            for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")},
        "rc": rc,
        "stderr_sha256": sha256_file(log_path),
        "timed_out": timed_out,
    }
    if output.is_file():
        record["output_sha256"] = sha256_file(output)
        record["bytes"] = output.stat().st_size
    else:
        record["output_sha256"] = None
        record["bytes"] = 0
    return record


def load_records(path):
    newest = {}
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            if line:
                row = json.loads(line)
                newest[(row["arm"], row["case"])] = row
    return newest


def duplicate_complete_keys(path):
    counts = {}
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            if not line:
                continue
            row = json.loads(line)
            if row.get("rc") == 0 and row.get("output_sha256"):
                key = (row["arm"], row["case"])
                counts[key] = counts.get(key, 0) + 1
    return sorted(key for key, count in counts.items() if count > 1)


def planned_arms(cases, noumi_cases):
    arms = []
    for panel, seed, _pairs, case in cases:
        for arm in design.ARMS:
            arms.append((arm, case.name, case, panel, seed))
        arms.append((design.TRACE_ARM, case.name, case, panel, seed))
    for seed, case in noumi_cases:
        for arm in ("off", "on64"):
            arms.append((arm, case.name, case, "identity", seed))
    return arms


def run_arms(out_dir, records_path, binaries, planned):
    records = load_records(records_path)
    completed = 0
    for arm, name, case, _panel, _seed in planned:
        key = (arm, name)
        output = out_dir / arm / f"{name}.fasta"
        previous = records.get(key)
        if (previous is not None and previous.get("rc") == 0
                and output.is_file()
                and previous.get("output_sha256") == sha256_file(output)):
            completed += 1
            continue
        if output.exists():
            output.unlink()
        record = run_arm(binaries[arm], case, output,
                         out_dir / "logs" / arm / f"{name}.log")
        row = {"arm": arm, "case": name, "panel": _panel, "seed": _seed,
               **record}
        with Path(records_path).open("a") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        records[key] = row
        completed += 1
        print(f"[arm] {arm}/{name} rc={record['rc']} "
              f"{record['elapsed_seconds']}s", flush=True)
    return records, completed


def seal(out_dir, planned):
    seal_path = out_dir / "SEAL.sha256"
    lines = []
    for _arm, name, _case, _panel, _seed in planned:
        path = out_dir / _arm / f"{name}.fasta"
        if not path.is_file():
            raise ValueError(f"missing sealed output: {path}")
        lines.append(f"{sha256_file(path)}  {_arm}/{name}.fasta")
    if seal_path.is_file():
        if seal_path.read_text() != "\n".join(lines) + "\n":
            raise ValueError("existing seal differs from planned outputs")
        return seal_path
    seal_path.write_text("\n".join(lines) + "\n")
    return seal_path


def verify_seal(out_dir):
    result = subprocess.run(["sha256sum", "-c", "SEAL.sha256"],
                            cwd=out_dir, capture_output=True, text=True)
    return {"rc": result.returncode,
            "stdout_tail": result.stdout.splitlines()[-3:],
            "stderr": result.stderr[-1000:]}


def arm_metrics(case, output):
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    truth = panel[0][1]
    sets = design.truth_sets(truth, contigs)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0),
            "truth31": sets["recovery"],
            "truth_covered": sets["covered"],
            "truth_total": sets["truth"],
            "_covered_set": sets["covered_set"],
            "_contigs": contigs}


def copy_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    matches = COPY_LINE.findall(text)
    if len(matches) != 1:
        return {"found": len(matches), "maxcopies": None, "over": None}
    entries, cap, maxcopies, over = (int(value) for value in matches[0])
    return {"found": 1, "entries": entries, "cap": cap,
            "maxcopies": maxcopies, "over": over}


def gate_counts(log_path):
    counts = {}
    for line in Path(log_path).read_text(errors="replace").splitlines():
        if not (line.startswith("SEEDDEC ") or line.startswith("EXTDEC ")):
            continue
        match = REASON.search(line)
        if match:
            counts[match.group(1)] = counts.get(match.group(1), 0) + 1
    return {"cap": counts.get("cap", 0),
            "single-molecule": counts.get("single-molecule", 0),
            "single-coordinate": counts.get("single-coordinate", 0),
            "admissible": counts.get("admissible", 0),
            "total": sum(counts.values())}


def analyze(out_dir, records, planned, cases, noumi_cases):
    integrity_reasons = []
    keys = {(arm, name) for arm, name, _c, _p, _s in planned}
    duplicates = duplicate_complete_keys(out_dir / "runs.jsonl")
    records_unique = len(keys) == len(records) and not duplicates
    all_rc0 = all(records[key]["rc"] == 0 for key in keys)
    all_outputs = all((out_dir / key[0] / f"{key[1]}.fasta").is_file()
                      for key in keys)
    seal = verify_seal(out_dir)

    rows = []
    trace_identity = []
    cap_identity = []
    for panel, seed, pairs, case in cases:
        name = case.name
        off = arm_metrics(case, out_dir / "off" / f"{name}.fasta")
        on64 = arm_metrics(case, out_dir / "on64" / f"{name}.fasta")
        on128 = arm_metrics(case, out_dir / "on128" / f"{name}.fasta")
        trace_rec = records[(design.TRACE_ARM, name)]
        trace_ok = (trace_rec.get("output_sha256") is not None
                    and trace_rec.get("output_sha256")
                    == records[("on64", name)].get("output_sha256"))
        trace_identity.append({"case": name, "equal": trace_ok})
        log = out_dir / "logs" / design.TRACE_ARM / f"{name}.log"
        copy = copy_summary(log)
        gates = gate_counts(log)
        if copy["maxcopies"] is not None and copy["maxcopies"] <= design.PRIMARY_CAP \
                and copy["over"] == 0:
            cap_identity.append({
                "case": name,
                "equal": records[("on128", name)].get("output_sha256")
                == records[("on64", name)].get("output_sha256")})
        lost = len(off["_covered_set"] - on64["_covered_set"])
        gained = len(on64["_covered_set"] - off["_covered_set"])
        delta = on64["score"] - off["score"]
        delta128 = on128["score"] - off["score"]
        klass = design.classify(
            records[("off", name)].get("output_sha256"),
            records[("on64", name)].get("output_sha256"),
            copy["maxcopies"], lost, on64["truth31"], on128["truth31"])
        row_flags = design.flags(off["truth31"], on64["truth31"],
                                 on128["truth31"], delta, delta128)
        kmers_equal = (design.contig_kmers(off["_contigs"])
                       == design.contig_kmers(on64["_contigs"]))
        block = design.longest_exact_common_block(
            off["_contigs"][0] if len(off["_contigs"]) == 1 else "",
            on64["_contigs"][0] if len(on64["_contigs"]) == 1 else "")
        rows.append({
            "case": name, "panel": panel, "seed": seed, "pairs": pairs,
            "copy": copy, "gates": gates,
            "off": {k: v for k, v in off.items() if not k.startswith("_")},
            "on64": {k: v for k, v in on64.items() if not k.startswith("_")},
            "on128": {k: v for k, v in on128.items() if not k.startswith("_")},
            "delta": delta, "delta128": delta128,
            "lost": lost, "gained": gained,
            "class": klass, "flags": row_flags,
            "support": design.kept_support(off["_covered_set"],
                                           on64["_covered_set"]),
            "kmer_set_equal": kmers_equal,
            "longest_exact_common_block": block,
        })

    noumi_identity = []
    for seed, case in noumi_cases:
        off_sha = records[("off", case.name)].get("output_sha256")
        on_sha = records[("on64", case.name)].get("output_sha256")
        noumi_identity.append({"case": case.name,
                               "equal": off_sha is not None
                               and off_sha == on_sha})

    copy_ok = all(row["copy"].get("found") == 1 for row in rows)
    trace_ok = all(row["equal"] for row in trace_identity)
    cap_ok = all(row["equal"] for row in cap_identity)
    identity_ok = trace_ok and cap_ok and all(
        row["equal"] for row in noumi_identity)
    integrity_ok = (records_unique and all_rc0 and all_outputs
                    and seal["rc"] == 0 and identity_ok and copy_ok)
    if not records_unique:
        integrity_reasons.append("duplicate-run-record")
    if not all_rc0:
        integrity_reasons.append("nonzero-arm-exit")
    if not all_outputs:
        integrity_reasons.append("missing-arm-output")
    if seal["rc"] != 0:
        integrity_reasons.append("seal-mismatch")
    if not identity_ok:
        integrity_reasons.append("identity-byte-identity-failed")
    if not copy_ok:
        integrity_reasons.append("copy-summary-missing-or-duplicated")

    deep_rows = [row for row in rows if row["panel"] == "deep"]
    go, reasons, vacuous = design.decide(integrity_ok, deep_rows, rows)
    class_counts = {}
    for row in rows:
        class_counts[row["class"]] = class_counts.get(row["class"], 0) + 1
    dense = [row for row in rows if row["panel"] == "dense"]
    return {
        "integrity_ok": integrity_ok,
        "integrity_reasons": integrity_reasons,
        "seal": seal,
        "records_unique": records_unique,
        "all_rc0": all_rc0,
        "all_outputs": all_outputs,
        "trace_identity": trace_identity,
        "cap_identity": cap_identity,
        "noumi_identity": noumi_identity,
        "class_counts": class_counts,
        "go": go,
        "no_go_reasons": reasons,
        "vacuous_gates": vacuous,
        "dense_mean_delta": sum(r["delta"] for r in dense) / len(dense),
        "deep_mean_delta": sum(r["delta"] for r in deep_rows) / len(deep_rows),
        "cap128_minus_64_mean": sum(r["delta128"] - r["delta"]
                                    for r in rows) / len(rows),
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--stop-after-seal", action="store_true")
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    binaries = {"off": args.bin_dir / "ivanka-off",
                "on64": args.bin_dir / "ivanka-on64",
                "on128": args.bin_dir / "ivanka-on128",
                design.TRACE_ARM: args.bin_dir / "ivanka-trace"}
    for path in binaries.values():
        if not path.is_file():
            raise SystemExit(f"missing binary: {path}")

    cases = [(panel, seed, pairs, ensure_case(args.data_root, seed, pairs))
             for panel, seed, pairs in design.all_cases()]
    noumi_cases = [(seed, ensure_noumi_case(args.data_root, seed))
                   for seed in design.IDENTITY_SEEDS]
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for _p, _s, _n, case in cases}
    manifests.update({case.relative_to(args.data_root).as_posix():
                      json.loads((case / "manifest.json").read_text())
                      for _s, case in noumi_cases})
    write_json(out_dir / "case-manifests.json", manifests)

    planned = planned_arms(cases, noumi_cases)
    records_path = out_dir / "runs.jsonl"
    records, completed = run_arms(out_dir, records_path, binaries, planned)
    print(f"[arms] planned={len(planned)} completed={completed}", flush=True)
    seal(out_dir, planned)
    if args.stop_after_seal:
        print("[seal] written", flush=True)
        return 0
    summary = analyze(out_dir, records, planned, cases, noumi_cases)
    summary["schema"] = "ivanka.x0Ksvf-b2-loss-native.summary.v1"
    summary["panels"] = design.PANELS
    summary["identity_seeds"] = list(design.IDENTITY_SEEDS)
    summary["arms"] = list(design.ARMS) + [design.TRACE_ARM]
    summary["binaries"] = {arm: {"path": str(path),
                                 "sha256": sha256_file(path)}
                           for arm, path in binaries.items()}
    write_json(out_dir / "summary.json", summary)
    write_json(out_dir / "verdict.json",
               {"go": summary["go"],
                "no_go_reasons": summary["no_go_reasons"],
                "vacuous_gates": summary["vacuous_gates"],
                "class_counts": summary["class_counts"],
                "integrity_ok": summary["integrity_ok"],
                "dense_mean_delta": summary["dense_mean_delta"],
                "deep_mean_delta": summary["deep_mean_delta"],
                "cap128_minus_64_mean": summary["cap128_minus_64_mean"]})
    print(json.dumps({"go": summary["go"],
                      "reasons": summary["no_go_reasons"],
                      "vacuous": summary["vacuous_gates"],
                      "classes": summary["class_counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
