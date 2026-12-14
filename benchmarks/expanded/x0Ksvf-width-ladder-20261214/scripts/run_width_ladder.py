#!/usr/bin/env python3
"""Run the predeclared pure-independent width ladder.

Phases are strictly ordered: generate and verify cases, run every arm with
read paths only, seal every output by digest, and only then open the sealed
truth for post hoc scoring. The assembler never receives a truth, label,
seed, cap or molecule-count argument; the molecule count is a property of the
generated reads and cap variants are separate default-off builds.

Native-only benchmark analysis, not an integrated MiCall panel.
"""
import argparse
import hashlib
import json
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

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
import width_ladder as design  # noqa: E402

WALL_TIMEOUT = 900
MAX_AS = 4_000_000_000
MAX_CPU = 2400
COPY_LINE = re.compile(
    r"^COPYDIST entries=(\d+) cap=(\d+) maxcopies=(\d+) over=(\d+)",
    re.MULTILINE)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, payload):
    Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def ensure_case(root, molecules, seed):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / design.case_name(molecules, seed)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                "umi_pool": design.UMI_POOL, "seed": seed,
                "pairs": molecules, "umi_molecule_count": molecules}
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not declared: {case} {key}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        if case.is_dir():
            import shutil
            shutil.rmtree(case)
        manifest = generate_case(
            root, "pcr_jackpot", seed, molecules,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=design.UMI_POOL,
            umi_molecules=molecules)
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
        manifest = generate_case(root, "pcr_jackpot", seed, design.NOUMI_PAIRS)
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


def record_key(row):
    return (row["arm"], row["case"])


def load_records(path):
    """Return the newest record per (arm, case)."""
    newest = {}
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            if line:
                row = json.loads(line)
                newest[record_key(row)] = row
    return newest


def duplicate_complete_keys(path):
    """Keys with more than one rc-0 record carrying an output digest."""
    counts = {}
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            if not line:
                continue
            row = json.loads(line)
            record = row["record"]
            if record.get("rc") == 0 and record.get("output_sha256"):
                key = record_key(row)
                counts[key] = counts.get(key, 0) + 1
    return sorted(key for key, count in counts.items() if count > 1)


def planned_arms(width_cases, noumi_cases):
    arms = []
    for molecules, seed, case in width_cases:
        for arm in design.ARMS:
            arms.append((arm, case.name, case, molecules, seed))
        if seed == design.seeds_for(molecules)[0]:
            arms.append((design.TRACE_ARM, case.name, case, molecules, seed))
    for seed, case in noumi_cases:
        for arm in ("off", "on64"):
            arms.append((arm, case.name, case, None, seed))
    return arms


def run_arms(out_dir, records_path, binaries, planned):
    records = load_records(records_path)
    completed = 0
    for arm, name, case, _molecules, _seed in planned:
        key = (arm, name)
        output = out_dir / arm / f"{name}.fasta"
        previous = records.get(key)
        if (previous is not None and previous["record"].get("rc") == 0
                and output.is_file()
                and previous["record"].get("output_sha256")
                == sha256_file(output)):
            completed += 1
            continue
        if output.exists():
            output.unlink()
        record = run_arm(binaries[arm], case, output,
                         out_dir / "logs" / arm / f"{name}.log")
        row = {"arm": arm, "case": name, "record": record}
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
    for _arm, name, _case, _m, _s in planned:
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
    seal_path = out_dir / "SEAL.sha256"
    result = subprocess.run(["sha256sum", "-c", seal_path.name],
                            cwd=out_dir, capture_output=True, text=True)
    return {"rc": result.returncode,
            "stdout_tail": result.stdout.splitlines()[-3:],
            "stderr": result.stderr[-1000:]}


def score_case(case, output):
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    truth = panel[0][1]
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0),
            "truth31": design.truth_recovery(truth, contigs)}


def copy_distribution(log_path):
    text = Path(log_path).read_text(errors="replace")
    matches = COPY_LINE.findall(text)
    if len(matches) != 1:
        return {"found": len(matches)}
    entries, cap, maxcopies, over = (int(value) for value in matches[0])
    return {"found": 1, "entries": entries, "cap": cap,
            "maxcopies": maxcopies, "over": over}


def read_rows(records, planned):
    rows = []
    for arm, name, case, molecules, seed in planned:
        record = records[(arm, name)]["record"]
        rows.append({"arm": arm, "case": name, "molecules": molecules,
                     "seed": seed, "rc": record["rc"],
                     "output_sha256": record.get("output_sha256"),
                     "bytes": record.get("bytes", 0)})
    return rows


def analyze(out_dir, records, planned, width_cases, noumi_cases):
    reasons = []
    keys = {(arm, name) for arm, name, _c, _m, _s in planned}
    duplicates = duplicate_complete_keys(out_dir / "runs.jsonl")
    records_unique = len(keys) == len(records) and not duplicates
    all_rc0 = all(records[key]["record"]["rc"] == 0 for key in keys)
    all_outputs = all((out_dir / key[0] / f"{key[1]}.fasta").is_file()
                      for key in keys)
    seal = verify_seal(out_dir)
    identity_on128 = []
    trace_identity = []
    trace_copies = {}
    for molecules, seed, case in width_cases:
        name = case.name
        on64 = records[("on64", name)]["record"]
        on128 = records[("on128", name)]["record"]
        same = (on64.get("output_sha256") is not None
                and on64.get("output_sha256") == on128.get("output_sha256"))
        identity_on128.append({"case": name, "equal": same})
        if seed == design.seeds_for(molecules)[0]:
            trace = records[(design.TRACE_ARM, name)]["record"]
            same_trace = (trace.get("output_sha256") is not None
                          and trace.get("output_sha256")
                          == on64.get("output_sha256"))
            trace_identity.append({"case": name, "equal": same_trace})
            trace_copies[str(molecules)] = copy_distribution(
                out_dir / "logs" / design.TRACE_ARM / f"{name}.log")
    noumi_identity = []
    for seed, case in noumi_cases:
        off = records[("off", case.name)]["record"]
        on64 = records[("on64", case.name)]["record"]
        same = (off.get("output_sha256") is not None
                and off.get("output_sha256") == on64.get("output_sha256"))
        noumi_identity.append({"case": case.name, "equal": same})
    copies_ok = all(
        row.get("found") == 1 and row.get("maxcopies") == 1
        and row.get("over") == 0 for row in trace_copies.values())
    identity_ok = (all(row["equal"] for row in identity_on128)
                   and all(row["equal"] for row in trace_identity)
                   and all(row["equal"] for row in noumi_identity))
    integrity_ok = (records_unique and all_rc0 and all_outputs
                    and seal["rc"] == 0 and identity_ok and copies_ok)
    if not records_unique:
        reasons.append("duplicate-run-record")
    if not all_rc0:
        reasons.append("nonzero-arm-exit")
    if not all_outputs:
        reasons.append("missing-arm-output")
    if seal["rc"] != 0:
        reasons.append("seal-mismatch")
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not copies_ok:
        reasons.append("trace-copy-distribution-not-one")

    per_m = {}
    for molecules in design.M_VALUES:
        rows = []
        for _m, seed, case in width_cases:
            if _m != molecules:
                continue
            off = score_case(case, out_dir / "off" / f"{case.name}.fasta")
            on64 = score_case(case, out_dir / "on64" / f"{case.name}.fasta")
            on128 = score_case(case, out_dir / "on128" / f"{case.name}.fasta")
            rows.append({"seed": seed, "case": case.name, "off": off,
                         "on64": on64, "on128": on128,
                         "delta": on64["score"] - off["score"],
                         "delta128": on128["score"] - off["score"]})
        deltas = [row["delta"] for row in rows]
        off_truth = [row["off"]["truth31"] for row in rows]
        on_truth = [row["on64"]["truth31"] for row in rows]
        per_m[molecules] = {
            "seeds": [row["seed"] for row in rows],
            "mean_delta": mean(deltas),
            "min_delta": min(deltas),
            "max_delta": max(deltas),
            "positive": sum(value > 0 for value in deltas),
            "zero": sum(value == 0 for value in deltas),
            "mean_off_truth31": mean(off_truth),
            "mean_on64_truth31": mean(on_truth),
            "mean_delta128": mean(row["delta128"] for row in rows),
            "class": design.classify(deltas, off_truth, on_truth),
            "rows": rows,
        }
    classes = {m: per_m[m]["class"] for m in design.M_VALUES}
    off_truth_by_m = {m: per_m[m]["mean_off_truth31"] for m in design.M_VALUES}
    go, decision_reasons = design.decide(
        integrity_ok, classes, off_truth_by_m)
    return {
        "integrity_ok": integrity_ok,
        "integrity_reasons": reasons,
        "seal": seal,
        "records_unique": records_unique,
        "all_rc0": all_rc0,
        "all_outputs": all_outputs,
        "identity_on128": identity_on128,
        "trace_identity": trace_identity,
        "noumi_identity": noumi_identity,
        "trace_copies": trace_copies,
        "classes": {str(m): classes[m] for m in design.M_VALUES},
        "boundary_bracket": design.boundary_bracket(classes),
        "go": go,
        "no_go_reasons": decision_reasons,
        "per_m": {str(m): per_m[m] for m in design.M_VALUES},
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

    width_cases = [(m, seed, ensure_case(args.data_root, m, seed))
                   for m in design.M_VALUES for seed in design.seeds_for(m)]
    noumi_cases = [(seed, ensure_noumi_case(args.data_root, seed))
                   for seed in design.IDENTITY_SEEDS]
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for _m, _s, case in width_cases}
    manifests.update({case.relative_to(args.data_root).as_posix():
                      json.loads((case / "manifest.json").read_text())
                      for _s, case in noumi_cases})
    write_json(out_dir / "case-manifests.json", manifests)

    planned = planned_arms(width_cases, noumi_cases)
    records_path = out_dir / "runs.jsonl"
    records, completed = run_arms(out_dir, records_path, binaries, planned)
    print(f"[arms] planned={len(planned)} completed={completed}", flush=True)
    if args.stop_after_seal:
        seal(out_dir, planned)
        print("[seal] written", flush=True)
        return 0
    seal(out_dir, planned)
    summary = analyze(out_dir, records, planned, width_cases, noumi_cases)
    summary["schema"] = "ivanka.x0Ksvf-width-ladder-native.summary.v1"
    summary["molecules"] = list(design.M_VALUES)
    summary["seeds_per_m"] = design.SEEDS_PER_M
    summary["identity_seeds"] = list(design.IDENTITY_SEEDS)
    summary["arms"] = list(design.ARMS) + [design.TRACE_ARM]
    summary["binaries"] = {arm: {"path": str(path),
                                 "sha256": sha256_file(path)}
                           for arm, path in binaries.items()}
    write_json(out_dir / "summary.json", summary)
    write_json(out_dir / "verdict.json",
               {"go": summary["go"],
                "no_go_reasons": summary["no_go_reasons"],
                "classes": summary["classes"],
                "boundary_bracket": summary["boundary_bracket"],
                "integrity_ok": summary["integrity_ok"]})
    print(json.dumps({"go": summary["go"],
                      "reasons": summary["no_go_reasons"],
                      "classes": summary["classes"],
                      "boundary_bracket": summary["boundary_bracket"]},
                     sort_keys=True))
    return 0 if summary["go"] else 0


if __name__ == "__main__":
    sys.exit(main())
