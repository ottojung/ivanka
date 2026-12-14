"""Deleted non-matrix smoke: exercise the low-copy pipeline on a fresh seed.

Not part of the declared panel.  Uses seed 999000 in a separate smoke tree,
checks the trace parser and origin join, then the caller deletes the tree.
"""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
EVIDENCE = SCRIPTS.parent
SMOKE = EVIDENCE.parent / "smoke"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka"))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka" / "benchmarks"))

import harness  # noqa: E402
from harness import (dense_molecule_umis, fresh_mutation, label_case,  # noqa: E402
                     pair_rng, read_fastq, run_arm, umi_of, verify_label_case)

harness.DATA = SMOKE / "data"
harness.OUT = SMOKE / "out"
harness.LOGS = SMOKE / "logs"

from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)

BIN = EVIDENCE / "bin"


def main():
    root = SMOKE / "data"
    root.mkdir(parents=True, exist_ok=True)
    source = root / "pcr_jackpot-jackpot-m520-s999000"
    if not (source / "manifest.json").is_file():
        generate_case(root, "pcr_jackpot", 999000, 300,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                      umi_molecules=520)
    labels = json.loads(
        (source / "hidden-truth" / "molecule-labels.json").read_text())
    pair_origins = [row["molecule"] for row in labels["pairs"]]
    source_umis = [umi_of(row[0]) for row in
                   read_fastq(source / "reads" / "R1.fastq.gz")]
    used = {}
    for umi, origin in zip(source_umis, pair_origins):
        used.setdefault(umi, origin)
    new = []
    for index, (umi, origin) in enumerate(zip(source_umis, pair_origins)):
        value = pair_rng(source.name, index, "error")
        if value % 1000 < 100:
            candidate, _fresh = fresh_mutation(umi, value // 1000, used, origin)
            used[candidate] = origin
            new.append(candidate)
        else:
            new.append(umi)
    destination = root / (source.name + "--smoke-error10")
    label_case(source, destination, new, "SMOKE-ERROR10", "smoke only")
    verify_label_case(source, destination, "SMOKE-ERROR10")
    dense = dense_molecule_umis(read_fastq(destination / "reads" / "R1.fastq.gz"))
    umi_origins = {}
    for origin, umi in zip(pair_origins, new):
        umi_origins.setdefault(umi, set()).add(origin)
    id_origins = {index: umi_origins[umi] for index, umi in enumerate(dense)}
    for arm, binary in (("trace", BIN / "ivanka-trace"),
                        ("relaxed-trace", BIN / "ivanka-relaxed-trace")):
        record = run_arm(binary, destination,
                         SMOKE / "out" / arm / "smoke.fasta",
                         SMOKE / "logs" / arm / "smoke.log")
        if record["rc"] != 0:
            raise SystemExit(f"smoke {arm} failed: {record['rc']}")
    sys.path.insert(0, str(SCRIPTS))
    from analyze_lowcopy import classify, parse_log
    records = parse_log(SMOKE / "logs" / "trace" / "smoke.log")
    singles = [r for r in records if r["reason"] == "single-coordinate"]
    flips = [classify(r["groups"], id_origins) for r in singles]
    flips = [f for f in flips if f["pairs"]]
    print(f"smoke: {len(records)} trace records, {len(singles)} "
          f"single-coordinate, {len(flips)} would-flip, "
          f"{sum(f['same'] for f in flips)} same, "
          f"{sum(f['cross'] for f in flips)} cross")
    if not flips:
        raise SystemExit("smoke produced no would-flip record")


if __name__ == "__main__":
    main()
