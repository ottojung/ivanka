"""Execute the predeclared seed-1082 recurrence design.

Phases are strictly ordered: generate cases, run arms with read paths only,
seal every output by digest, then open hidden truth post hoc for scoring.
The assembler never receives a truth, label, seed, audit or reference path.

The predeclaration is PREDECLARATION.md in this directory. The seed window is
1412-1507 after applying the v7 shift rule twice (recorded there).
"""
import argparse
import hashlib
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmarks.expanded.pcr_jackpot_umi_molecule import (
    clear_partial, score_output)
from benchmarks.expanded.synthetic import (
    PCR_JACKPOT_UMI_MODE, fingerprint, generate_case)

PAIRS = 20000
MOLECULES = 520
FRESH_SEEDS = tuple(range(1412, 1508))
NOUMI_SEEDS = (11412, 11413)
KNOWN_SEED = 1082
REG_MARGIN = -50
K_V6 = 2
V4_DIGESTS = {
    "hidden-truth/haplotypes.fasta":
        "3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e",
    "hidden-truth/molecule-labels.json":
        "6c0b4b5c982fbda8531ed7aaf875d298e8e5f0b3066aee6b5a6a3f2a8c146e8e",
    "reads/R1.fastq.gz":
        "7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
    "reads/R2.fastq.gz":
        "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8",
}
V4_SEALED = {
    "off": "d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367",
    "on64": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
}
V4_DELTA = -1798.472021474293


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def case_name(seed):
    return f"pcr_jackpot-jackpot-m{MOLECULES}-s{seed:03d}"


def ensure_case(data_root, seed):
    case = Path(data_root) / case_name(seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "jackpot",
                    "seed": seed, "pairs": PAIRS,
                    "umi_molecule_count": MOLECULES}
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
            umi_molecules=MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_noumi_case(data_root, seed, pairs=2000):
    case = Path(data_root) / f"pcr_jackpot-s{seed:03d}"
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("synthetic_mode") is not None
                or manifest.get("seed") != seed
                or manifest.get("pairs") != pairs):
            raise ValueError(f"existing case is not the declared no-UMI case: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, pairs)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def run_arm(binary, case, output, log_path):
    """One arm: empty environment, reads-only assembler argv, declared limits."""
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    argv = ["/bin/sh", "-c",
            'ulimit -v 4000000; ulimit -t 2400; exec "$@"', "sh",
            str(binary),
            "--reads1", str(Path(case) / "reads" / "R1.fastq.gz"),
            "--reads2", str(Path(case) / "reads" / "R2.fastq.gz"),
            "--output", str(output)]
    try:
        result = subprocess.run(argv, env={}, capture_output=True, text=True,
                                timeout=900, check=False)
        record = {"rc": result.returncode,
                  "elapsed_seconds": round(time.monotonic() - started, 3),
                  "stderr_sha256": sha256_bytes((result.stderr + result.stdout).encode())}
        Path(log_path).write_text(result.stderr + result.stdout)
    except subprocess.TimeoutExpired:
        record = {"rc": None, "elapsed_seconds": round(time.monotonic() - started, 3),
                  "stderr_sha256": None, "timeout": True}
        Path(log_path).write_text("TIMEOUT\n")
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


def seal_outputs(out_dir, records):
    lines = []
    for (arm, name), record in sorted(records.items()):
        if record["sha256"]:
            lines.append(f"{record['sha256']}  {arm}/{name}.fasta")
    seal = Path(out_dir) / "SEAL.sha256"
    seal.write_text("\n".join(lines) + "\n")
    return seal


def verify_seal(out_dir):
    seal = Path(out_dir) / "SEAL.sha256"
    if not seal.is_file():
        raise SystemExit("refusing analysis: SEAL.sha256 is absent")
    result = subprocess.run(["sha256sum", "-c", "SEAL.sha256"], cwd=out_dir,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"refusing analysis: SEAL does not verify\n{result.stdout[-2000:]}")
    return len(result.stdout.splitlines())


def load_records(out_dir):
    records = {}
    path = Path(out_dir) / "runs.jsonl"
    if path.is_file():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            output = Path(out_dir) / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if output.is_file() and record.get("sha256") and fingerprint(output) == record["sha256"]:
                records[(row["arm"], row["name"])] = record
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin", type=Path, required=True,
                        help="directory of ivanka-{base,off,on64,on96} binaries")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--phase", choices=["prepare", "run", "seal", "analyze"],
                        default="run")
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.bin / "ivanka-base", "off": args.bin / "ivanka-off",
                "on64": args.bin / "ivanka-on64", "on96": args.bin / "ivanka-on96"}

    if args.phase == "prepare":
        cases = {seed: ensure_case(args.data_root, seed) for seed in FRESH_SEEDS}
        cases[KNOWN_SEED] = ensure_case(args.data_root, KNOWN_SEED)
        for seed in NOUMI_SEEDS:
            cases[f"noumi-{seed}"] = ensure_noumi_case(args.data_root, seed)
        manifest = json.loads((cases[KNOWN_SEED] / "manifest.json").read_text())
        for relative, expected in V4_DIGESTS.items():
            if manifest["sha256"].get(relative) != expected:
                raise ValueError(f"v4 digest mismatch: {relative}")
        out_dir.mkdir(parents=True, exist_ok=True)
        manifests = {case.relative_to(args.data_root).as_posix():
                     json.loads((Path(case) / "manifest.json").read_text())
                     for case in cases.values()}
        (out_dir / "case-manifests.json").write_text(
            json.dumps(manifests, indent=2, sort_keys=True) + "\n")
        print(f"prepared {len(cases)} cases; seed-1082 v4 digests match")
        return

    if args.phase == "seal":
        records = load_records(out_dir)
        seal = seal_outputs(out_dir, records)
        print(f"sealed {sum(1 for r in records.values() if r['sha256'])} outputs -> {seal}")
        return

    if args.phase == "analyze":
        count = verify_seal(out_dir)
        records = load_records(out_dir)
        analyze(out_dir, args.data_root, records, count)
        return

    # phase == run
    records = load_records(out_dir)
    records_path = Path(out_dir) / "runs.jsonl"
    records_path.parent.mkdir(parents=True, exist_ok=True)

    def run(arm, name, case):
        if (arm, name) in records:
            return
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], case, output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    jobs = []
    jobs.append(("off", case_name(KNOWN_SEED), Path(args.data_root) / case_name(KNOWN_SEED)))
    jobs.append(("on64", case_name(KNOWN_SEED), Path(args.data_root) / case_name(KNOWN_SEED)))
    for seed in FRESH_SEEDS:
        case = Path(args.data_root) / case_name(seed)
        jobs += [("off", case_name(seed), case), ("on64", case_name(seed), case)]
    for seed in (FRESH_SEEDS[0], FRESH_SEEDS[1]):
        jobs.append(("base", case_name(seed), Path(args.data_root) / case_name(seed)))
    for seed in NOUMI_SEEDS:
        case = Path(args.data_root) / f"pcr_jackpot-s{seed:03d}"
        jobs += [("base", case.name, case), ("off", case.name, case),
                 ("on64", case.name, case)]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda job: run(*job), jobs))

    # Conditional ON96 only where ON64 changed the output bytes.
    conditional = [seed for seed in FRESH_SEEDS
                   if records[("on64", case_name(seed))]["sha256"]
                   != records[("off", case_name(seed))]["sha256"]]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda seed: run("on96", case_name(seed),
                                       Path(args.data_root) / case_name(seed)),
                      conditional))
    print(f"ran {len(jobs)} fixed + {len(conditional)} conditional arms")


def analyze(out_dir, data_root, records, seal_count):
    scores = {}
    for (arm, name), record in records.items():
        output = Path(out_dir) / arm / f"{name}.fasta"
        case = Path(data_root) / name
        result = score_output(case, output)
        scores[(arm, name)] = result

    anchor = {}
    for arm in ("off", "on64"):
        anchor[arm] = {"sha256": records[(arm, case_name(KNOWN_SEED))]["sha256"],
                       "score": scores[(arm, case_name(KNOWN_SEED))]["score"]}
    anchor["delta"] = anchor["on64"]["score"] - anchor["off"]["score"]
    a1 = (anchor["off"]["sha256"] == V4_SEALED["off"]
          and anchor["on64"]["sha256"] == V4_SEALED["on64"]
          and abs(anchor["delta"] - V4_DELTA) <= 0.01)

    i1 = all(records[("base", case_name(seed))]["sha256"]
             == records[("off", case_name(seed))]["sha256"]
             for seed in FRESH_SEEDS[:2])
    i2 = all(records[("base", f"pcr_jackpot-s{seed:03d}")]["sha256"]
             == records[("off", f"pcr_jackpot-s{seed:03d}")]["sha256"]
             == records[("on64", f"pcr_jackpot-s{seed:03d}")]["sha256"]
             for seed in NOUMI_SEEDS)
    expected = {("off", case_name(KNOWN_SEED)), ("on64", case_name(KNOWN_SEED)),
                ("base", case_name(FRESH_SEEDS[0])), ("base", case_name(FRESH_SEEDS[1]))}
    for seed in FRESH_SEEDS:
        expected |= {("off", case_name(seed)), ("on64", case_name(seed))}
    for seed in NOUMI_SEEDS:
        expected |= {("base", f"pcr_jackpot-s{seed:03d}"),
                     ("off", f"pcr_jackpot-s{seed:03d}"),
                     ("on64", f"pcr_jackpot-s{seed:03d}")}
    i3 = (expected <= set(records)
          and all(record["rc"] == 0 and record["sha256"] for record in records.values())
          and len(records) == len(set(records)))

    deltas = {}
    for seed in FRESH_SEEDS:
        name = case_name(seed)
        off = scores[("off", name)]["score"]
        on64 = scores[("on64", name)]["score"]
        on96 = scores[("on96", name)]["score"] if ("on96", name) in scores else None
        deltas[seed] = {"off": off, "on64": on64, "on96": on96,
                        "d64": on64 - off,
                        "d96": (on96 - off) if on96 is not None else None,
                        "off_truth31": scores[("off", name)]["truth31_union_recovery"],
                        "on64_truth31": scores[("on64", name)]["truth31_union_recovery"],
                        "on64_sha": records[("on64", name)]["sha256"],
                        "off_sha": records[("off", name)]["sha256"]}
    k_new = sum(1 for d in deltas.values() if d["d64"] <= REG_MARGIN)
    binding = [seed for seed, d in deltas.items() if d["on96"] is not None
               and d["on64"] != d["on96"]]
    b_new = len(binding)
    combined = K_V6 + k_new
    if k_new >= 1:
        outcome = "recurring-mechanism"
    else:
        outcome = "inconclusive"
    attribution = "cap-level" if b_new > 0 else "rule-level"
    integrity = {"A1": a1, "I1": i1, "I2": i2, "I3": i3, "seal_entries": seal_count}
    verdict = {"integrity": integrity,
               "integrity_pass": all((a1, i1, i2, i3)),
               "anchor": anchor,
               "k_v6": K_V6, "k_new": k_new, "combined_k": combined,
               "b_new": b_new, "binding_seeds": binding,
               "outcome": outcome if all((a1, i1, i2, i3)) else "NO-GO-integrity",
               "attribution": attribution,
               "deltas": {str(k): v for k, v in deltas.items()}}
    (Path(out_dir) / "verdict.json").write_text(json.dumps(verdict, indent=1, sort_keys=True) + "\n")
    lines = [f"integrity A1={a1} I1={i1} I2={i2} I3={i3} seal={seal_count}",
             f"anchor off={anchor['off']['sha256'][:8]} on64={anchor['on64']['sha256'][:8]} delta={anchor['delta']:.6f}",
             f"k_v6={K_V6} k_new={k_new} combined_k={combined} b_new={b_new}",
             f"OUTCOME {outcome if all((a1, i1, i2, i3)) else 'NO-GO-integrity'} attribution={attribution}"]
    for seed, d in sorted(deltas.items()):
        if d["d64"] != 0 or d["on96"] is not None:
            lines.append(f"seed {seed}: off={d['off']:.4f} on64={d['on64']:.4f} "
                         f"d64={d['d64']:.4f} on96={d['on96']} d96={d['d96']} "
                         f"truth31 {d['off_truth31']:.4f}->{d['on64_truth31']:.4f}")
    text = "\n".join(lines) + "\n"
    (Path(out_dir) / "analysis-recurrence.txt").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
