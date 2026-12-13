"""Molecule-identity specificity of the per-placement copy cap.

Executes the predeclared v10 matrix (PREDECLARATION-v10.md, sha256
ac5af3f500c95fa69aace92ca0c0a4ba8340448f20b489fb7a625c6ba65d56d5):
take identical read sequences and relabel only the UMI headers so the same
copies become one molecule (MERGE), many molecules (SPLIT) or a half-sized
top molecule (SPLIT-TOP), then run sealed cap builds with reads-only argv.
Every output is sealed by digest before truth is opened for the canonical
single-truth score. This is native benchmark analysis of a default-off
experiment feature, not an integrated MiCall panel.
"""
import argparse
import hashlib
import json
import resource
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .pcr_jackpot_umi_cap_boundary import ensure_case, ensure_noumi_case
from .pcr_jackpot_umi_cap_v5 import (
    encode_umi, manifest_sha, read_fastq, relabel_case, umi_of)

DENSE_SEEDS = (13016, 13017, 13018)
SPARSE_SEEDS = (13019, 13020)
CONTROL_SEED = 13016
NOUMI_SEED = 13021
DENSE_TRANSFORMS = ("EXACT", "SPLIT", "SPLIT-TOP", "MERGE")
SPARSE_TRANSFORMS = ("EXACT", "SPLIT")
DENSE_CAPS = (16, 32, 64, 128)
SPARSE_CAPS = (64, 128)
CONTROL_CAPS = (16, 32, 64, 128)
PRIMARY_CAP = 64
CAPS = (16, 32, 64, 128)
SPARE_UMIS = ("ACGTACGTACGT", "TGCATGCATGCA", "AAAACCCCGGGG",
              "GGGGCCCCTTTT")
WALL_SECONDS = 900
CPU_SECONDS = 2400
ADDRESS_SPACE_BYTES = 4000000000


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def top_umi(case):
    counts = Counter(umi_of(row[0])
                     for row in read_fastq(Path(case) / "reads" / "R1.fastq.gz"))
    return min(counts, key=lambda umi: (-counts[umi], umi)), counts


def split_labels(originals):
    """Injectively relabel every pair, avoiding every original UMI."""
    used = set(originals)

    def label(index, umi):
        candidate = encode_umi(index)
        if candidate in used:
            candidate = encode_umi(index + 1000000)
        if candidate in used:
            raise ValueError(f"split UMI collision at pair {index}")
        used.add(candidate)
        return candidate
    return label


def split_top_labels(counts, top):
    spare = [umi for umi in SPARE_UMIS if umi not in counts][:2]
    if len(spare) != 2:
        raise ValueError("no spare UMIs for SPLIT-TOP")
    seen = 0

    def label(index, umi):
        nonlocal seen
        if umi != top:
            return umi
        chosen = spare[seen % 2]
        seen += 1
        return chosen
    return label


def merge_labels(top):
    return lambda index, umi: top


def build_cases(data_root):
    cases = {}
    labels = {}
    for seed in DENSE_SEEDS:
        exact = ensure_case(data_root, "jackpot-dense", seed)
        top, counts = top_umi(exact)
        labels[seed] = {"top": top, "molecules": len(counts),
                        "max_copies": max(counts.values())}
        cases[("EXACT", seed)] = exact
        for name, transform, label in (
                ("SPLIT", split_labels(counts), "unique-umi-per-pair"),
                ("SPLIT-TOP", split_top_labels(counts, top),
                 "top-molecule-two-umis"),
                ("MERGE", merge_labels(top), "all-pairs-one-umi")):
            cases[(name, seed)] = relabel_case(
                exact, data_root / f"v10-{label}-s{seed}",
                transform, label)
    for seed in SPARSE_SEEDS:
        exact = ensure_case(data_root, "jackpot", seed)
        top, counts = top_umi(exact)
        labels[seed] = {"top": top, "molecules": len(counts),
                        "max_copies": max(counts.values())}
        cases[("EXACT", seed)] = exact
        cases[("SPLIT", seed)] = relabel_case(
            exact, data_root / f"v10-unique-umi-per-pair-s{seed}",
            split_labels(counts), "unique-umi-per-pair")
    cases[("POS-DENSE", CONTROL_SEED)] = ensure_case(
        data_root, "independent-dense", CONTROL_SEED)
    cases[("NOUMI", NOUMI_SEED)] = ensure_noumi_case(
        data_root, NOUMI_SEED, pairs=2000)
    return cases, labels


def plan_arms():
    plan = []
    for seed in DENSE_SEEDS:
        for name in DENSE_TRANSFORMS:
            plan.append(("off", name, seed))
            plan.extend((f"on{cap}", name, seed) for cap in DENSE_CAPS)
    for seed in SPARSE_SEEDS:
        for name in SPARSE_TRANSFORMS:
            plan.append(("off", name, seed))
            plan.extend((f"on{cap}", name, seed) for cap in SPARSE_CAPS)
    plan.append(("off", "POS-DENSE", CONTROL_SEED))
    plan.extend((f"on{cap}", "POS-DENSE", CONTROL_SEED) for cap in CONTROL_CAPS)
    plan.extend([("off", "NOUMI", NOUMI_SEED),
                 (f"on{PRIMARY_CAP}", "NOUMI", NOUMI_SEED)])
    return plan


def limit_child():
    resource.setrlimit(resource.RLIMIT_AS,
                       (ADDRESS_SPACE_BYTES, ADDRESS_SPACE_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))


def run_limited(binary, case, output, log_path):
    """One arm: empty environment, reads-only argv, declared resource bounds."""
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(binary), "--reads1", str(Path(case) / "reads" / "R1.fastq.gz"),
         "--reads2", str(Path(case) / "reads" / "R2.fastq.gz"),
         "--output", str(output)],
        env={}, capture_output=True, text=True, check=False,
        timeout=WALL_SECONDS, preexec_fn=limit_child)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(result.stderr + result.stdout)
    record = {"rc": result.returncode,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": sha256_file(log_path)}
    if output.is_file():
        record.update({"sha256": sha256_file(output),
                       "bytes": output.stat().st_size})
    else:
        record.update({"sha256": None, "bytes": 0})
    return record


def arm_output(out_dir, arm, name, seed):
    return Path(out_dir) / arm / f"{name}-s{seed}.fasta"


def load_records(path, out_dir):
    records = {}
    if not Path(path).is_file():
        return records
    for line in Path(path).read_text().splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        output = arm_output(out_dir, row["arm"], row["name"], row["seed"])
        record = row["record"]
        if (output.is_file() and record.get("sha256")
                and sha256_file(output) == record["sha256"]):
            records[(row["arm"], row["name"], row["seed"])] = record
    return records


def seal_records(out_dir, records):
    lines = [f"{record['sha256']}  {arm}/{name}-s{seed}.fasta"
             for (arm, name, seed), record in sorted(records.items())
             if record.get("sha256")]
    (Path(out_dir) / "SEAL.sha256").write_text("\n".join(lines) + "\n")
    return len(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-root", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.bin_root / "ivanka-off"}
    binaries.update((f"on{cap}", args.bin_root / f"ivanka-on{cap}")
                    for cap in CAPS)
    cases, labels = build_cases(args.data_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(json.dumps(
        {f"{name}-s{seed}": manifest_sha(case)
         for (name, seed), case in cases.items()},
        indent=2, sort_keys=True) + "\n")
    (out_dir / "molecule-labels.json").write_text(
        json.dumps(labels, indent=2, sort_keys=True) + "\n")
    plan = plan_arms()
    records = load_records(out_dir / "runs.jsonl", out_dir)
    pending = [arm for arm in plan if arm not in records]
    lock = threading.Lock()
    started = time.monotonic()

    def execute(arm):
        which, name, seed = arm
        record = run_limited(binaries[which], cases[(name, seed)],
                             arm_output(out_dir, which, name, seed),
                             out_dir / "logs" / which / f"{name}-s{seed}.log")
        with lock, (out_dir / "runs.jsonl").open("a") as handle:
            handle.write(json.dumps({"arm": which, "name": name,
                                     "seed": seed, "record": record},
                                    sort_keys=True) + "\n")
        return arm, record

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for arm, record in pool.map(execute, pending):
            records[arm] = record
            print(f"{arm[0]:>6} {arm[1]:>9} s{arm[2]} rc={record['rc']} "
                  f"{record['elapsed_seconds']}s", flush=True)
    sealed = seal_records(out_dir, records)
    arms_ok = all(r["rc"] == 0 and r.get("sha256") is not None
                  for r in records.values())
    validity = {"planned": len(plan), "recorded": len(records),
                "unique": len(records) == len(set(records)),
                "sealed": sealed, "all_rc0_and_output_present": arms_ok,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "jobs": args.jobs}
    (out_dir / "validity.json").write_text(
        json.dumps(validity, indent=2, sort_keys=True) + "\n")
    print(json.dumps(validity, sort_keys=True))
    return 0 if arms_ok and len(records) == len(plan) else 1


if __name__ == "__main__":
    sys.exit(main())
