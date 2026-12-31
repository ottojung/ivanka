"""Write the output-lock corpus and return the SHA-256 of every input file.

The cases come from the synthetic benchmark generator
(benchmarks/expanded/synthetic.py), so they are deterministic and need no
stored FASTQ. The lock compares these input digests with the manifest before
it compares any assembler output.
"""
import gzip
import hashlib
import os
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchmarks.expanded.synthetic import ACTIVE_FAMILIES, generate_case
from benchmarks.realistic import cohort as realistic_cohort
from benchmarks.realistic.generate import generate as realistic_case
from benchmarks.output_lock import targeted

SEEDS = (0, 1)
PAIRS = (250, 500, 1000, 2000, 4000)
# 90,000 pairs: more than 65,535 oriented reads, which uses the wide index.
EXTRA = (("ultradeep", 0, 30000),)
# Mixture families get 60 more seeds at 2000 pairs: on 1160-case seeded
# retests of the mutation audit's survivors, mixture cases kept catching
# changes that the rest of the corpus missed (benchmarks/output_lock/README.md).
MIXTURES = ("minority_5pct", "minority_30pct", "complex_mixture", "equal_strains",
            "hcv_hiv_15pct", "hcv_hiv_30pct", "hcv_v3_15pct", "hcv_v3_30pct")
MIXTURE_SEEDS = range(2, 62)
# Discordant pairs get 20 more seeds at 500 pairs: in the second seeded
# retest, only discordant_pairs-s017-p00500 caught a change the rest of the
# lock missed (benchmarks/output_lock/README.md).
EXTRA_SEEDS = (("discordant_pairs", range(2, 62), 500),
               # The seeded retest on seeds 22 to 41 caught changes with
               # 2,000-pair homopolymer slippage and ultradeep cases, and with
               # complex mixture and equal strains cases beyond seed 21.
               ("homopolymer_slippage", range(2, 42), 2000),
               ("ultradeep", range(2, 42), 2000),
               # The third, on seeds 42 to 61, caught changes with 2,000-pair
               # coverage hole and amplicon hotspot cases, with 500-pair
               # discordant pairs and with mixtures beyond seed 41.
               ("coverage_hole", range(2, 62), 2000),
               ("amplicon_hotspots", range(2, 62), 2000),
               # The fourth, on seeds 62 to 81, caught one change with a
               # 500-pair overlapping mates case (seed 73).
               ("overlapping_mates", range(2, 82), 500))
# The whole 464-case synthetic benchmark cohort (cohort.json: 16 seeds per
# family, 10,000 normal pairs). The generator rebuilds it byte for byte, and it
# is the only generated set where 13 of the special-case stages change output.
COHORT_SEEDS = range(16)
COHORT_PAIRS = 10000
# Cases also stored as plain FASTQ to lock the uncompressed reader.
PLAIN = ("clonal-s000-p02000", "minority_30pct-s000-p02000", "low_depth-s000-p02000")


def name(family, seed, pairs):
    return f"{family}-s{seed:03d}-p{pairs:05d}"


def _one(spec, out):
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


# Realistic cohort cases up to 300-fold (Intent 027, milestone 3): 2x251 and
# 2x301 reads with indels, contamination and within-patient diversity. The
# deeper 1000x and 3000x cases are left out to keep the CI job short.
REALISTIC_MAX_DEPTH = 300


def _realistic(spec, out):
    scratch = Path(tempfile.mkdtemp(dir=out))
    case = realistic_case(scratch, spec)
    target = out / f"realistic-{spec.name()}"
    shutil.move(str(case / "reads"), str(target))
    shutil.rmtree(scratch)
    return target.name


def generate(out, jobs=None):
    """Write every case under OUT; return `input<TAB>case<TAB>file<TAB>sha256` lines."""
    out = Path(out)
    out.mkdir(parents=True)
    specs = [(f, s, p) for f in ACTIVE_FAMILIES for s in SEEDS for p in PAIRS] + list(EXTRA)
    specs += [(f, s, 2000) for f in MIXTURES if f in ACTIVE_FAMILIES for s in MIXTURE_SEEDS]
    specs += [(f, s, COHORT_PAIRS) for f in ACTIVE_FAMILIES for s in COHORT_SEEDS]
    specs += [(f, s, p) for f, seeds, p in EXTRA_SEEDS for s in seeds]
    with ProcessPoolExecutor(jobs or os.cpu_count() or 1) as pool:
        names = list(pool.map(_one, specs, [out] * len(specs)))
        real = [x for x in realistic_cohort.specs() if x.depth <= REALISTIC_MAX_DEPTH]
        names += list(pool.map(_realistic, real, [out] * len(real)))
    names += targeted.generate(out)
    lines = []
    for case in sorted(names):
        for path in sorted((out / case).iterdir()):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"input\t{case}\t{path.name}\t{digest}")
    return lines
