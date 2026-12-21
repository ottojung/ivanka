"""Write the output-lock corpus and print the SHA-256 of every input file.

Usage: generate.py REPOSITORY_ROOT OUTPUT_DIRECTORY

The cases come from the synthetic benchmark generator
(benchmarks/expanded/synthetic.py), so they are deterministic and need no
stored FASTQ. The test compares the printed input digests with the manifest
before it compares any assembler output.
"""
import gzip
import hashlib
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
from benchmarks.expanded.synthetic import ACTIVE_FAMILIES, generate_case  # noqa: E402

SEEDS = (0, 1)
PAIRS = (250, 500, 1000, 2000, 4000)
# 90,000 pairs: more than 65,535 oriented reads, which uses the wide index.
EXTRA = (("ultradeep", 0, 30000),)
# Cases also stored as plain FASTQ to lock the uncompressed reader.
PLAIN = ("clonal-s000-p02000", "minority_30pct-s000-p02000", "low_depth-s000-p02000")


def name(family, seed, pairs):
    return f"{family}-s{seed:03d}-p{pairs:05d}"


def one(spec, out):
    family, seed, pairs = spec
    target = out / name(family, seed, pairs)
    scratch = Path(tempfile.mkdtemp(dir=out))
    generate_case(scratch, family, seed, pairs)
    shutil.move(str(scratch / f"{family}-s{seed:03d}" / "reads"), str(target))
    shutil.rmtree(scratch)
    if seed == 0 and pairs == 2000:
        # Four read-derived seeds for the --seeds variants.
        with gzip.open(target / "R1.fastq.gz", "rt") as handle:
            lines = handle.read().split("\n")
        seqs = [lines[i] for i in range(1, min(len(lines), 160), 40)][:4]
        (target / "seeds.fasta").write_text(
            "".join(f">seed{i}\n{s}\n" for i, s in enumerate(seqs)))
    if target.name in PLAIN:
        for mate in ("R1", "R2"):
            with gzip.open(target / f"{mate}.fastq.gz", "rb") as handle:
                (target / f"{mate}.fastq").write_bytes(handle.read())
    return target.name


def main():
    out = Path(sys.argv[2])
    out.mkdir(parents=True)
    specs = [(f, s, p) for f in ACTIVE_FAMILIES for s in SEEDS for p in PAIRS] + list(EXTRA)
    with ProcessPoolExecutor(os.cpu_count() or 1) as pool:
        names = list(pool.map(one, specs, [out] * len(specs)))
    for case in sorted(names):
        for path in sorted((out / case).iterdir()):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            print(f"input\t{case}\t{path.name}\t{digest}")


if __name__ == "__main__":
    main()
