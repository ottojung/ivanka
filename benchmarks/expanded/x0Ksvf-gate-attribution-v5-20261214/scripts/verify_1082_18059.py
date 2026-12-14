#!/usr/bin/env python3
"""Read-only post hoc check of the sealed 1082/18059 contigs from the
jHSOjYa3 bundle. Regenerates hidden truth deterministically but runs no
assembler arm. Usage: run from a scratch dir; case roots are generated here."""
import difflib
import json
import sys
from pathlib import Path

REPO = Path("/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/ivanka")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.score import read_fasta, reference_truths  # noqa: E402
from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, generate_case)

OUT = Path("/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/evidence/out")


def canonical(seq, k=31):
    comp = str.maketrans("ACGTN", "TGCAN")
    words = set()
    for i in range(len(seq) - k + 1):
        word = seq[i:i + k]
        if set(word) <= set("ACGT"):
            words.add(min(word, word.translate(comp)[::-1]))
    return words


for seed in (1082, 18059):
    root = Path(f"case-{seed}")
    case = root / f"pcr_jackpot-jackpot-m520-s{seed:03d}"
    if not (case / "manifest.json").is_file():
        root.mkdir(exist_ok=True)
        generate_case(root, "pcr_jackpot", seed, 20000,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                      umi_molecules=520)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    truth = panel[0][1]
    truth_words = canonical(truth)
    off = read_fasta(OUT / "off" / f"pcr_jackpot-jackpot-m520-s{seed}.fasta")[0]
    on = read_fasta(OUT / "on64" / f"pcr_jackpot-jackpot-m520-s{seed}.fasta")[0]
    print(f"== seed {seed}: truth {len(truth)} nt / {len(truth_words)} 31-mers; "
          f"off {len(off)} nt; on64 {len(on)} nt")
    missing = {}
    for name, contig in (("off", off), ("on64", on)):
        words = canonical(contig)
        missing[name] = truth_words - words
        print(f"   {name}: truth31 {len(truth_words & words) / len(truth_words):.6f}"
              f" missing {len(missing[name])}")
    print(f"   missing sets identical: {missing['off'] == missing['on64']}")
    if missing["off"] == missing["on64"]:
        print("   => same recovered truth content; score difference is "
              "linearization/representation")
    if seed == 18059:
        matcher = difflib.SequenceMatcher(None, off, on, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag != "equal" and (i2 - i1 > 20 or j2 - j1 > 20):
                print(f"   {tag}: off[{i1}:{i2}] ({i2 - i1}) -> "
                      f"on[{j1}:{j2}] ({j2 - j1})")
