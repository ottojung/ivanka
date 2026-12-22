"""Synthetic viral reads; all active biological truth is HXB2-derived.

Only reads/ is accessible to assemblers; hidden-truth/ is scorer-only.
The old arbitrary-random recipe is retained only for historical audit.
"""
import argparse
import gzip
import hashlib
import io
import json
import random
from pathlib import Path

from .read_model import insert_length, low_depth_pair_count, quality_values, PROFILE

DNA = "ACGT"
COMP = str.maketrans("ACGT", "TGCA")
READ_LENGTH = 150
FRAGMENT = 270
# Benchmark-only UMI mode. The ordinary generator never emits these tokens;
# opt-in generation is used solely to measure exact-UMI molecule grouping.
PCR_JACKPOT_UMI_MODE = "pcr_jackpot_umi_v1"
UMI_LENGTH = 12
UMI_POOLS = ("jackpot", "clonal", "independent", "coordinate-collision",
             "umi-collision", "umi-error")
# Benchmark-only amplification ladder for the width-headroom experiment. Each
# stratum is this many original molecules, each carrying the stated number of
# read pairs, so its per-placement copy count is exactly the stratum value.
# Independent molecules contribute one pair each; the pool is a mixture of
# amplification bias and independent fragment evidence.
UMI_MIXTURE_POOL = "mixture"
UMI_MIXTURE_STRATUM_MOLECULES = 13
UMI_MIXTURE_LADDER = (800, 80, 40)
UMI_EXPERIMENT_POOLS = UMI_POOLS + (UMI_MIXTURE_POOL,)
# Historical HXB2 families remain unchanged; four new mixed-virus cases
# make the active benchmark 29 families x 16 seeds = 464 samples.
FAMILIES = (
    "clonal", "iid_errors", "quality_decay", "cycle_bursts",
    "homopolymer_slippage", "systematic_errors", "gc_dropout",
    "amplicon_hotspots", "coverage_hole", "low_depth", "ultradeep",
    "pcr_jackpot", "mate_quality_asymmetry", "strand_bias", "adapter_tails",
    "contaminated", "minority_5pct", "minority_30pct", "equal_strains",
    "tandem_repeat", "inverted_repeat", "overlapping_mates",
    "long_inserts", "discordant_pairs", "complex_mixture",
)

MIXED_FAMILIES = (
    "hcv_hiv_15pct", "hcv_hiv_30pct",
    "hcv_v3_15pct", "hcv_v3_30pct",
)
ACTIVE_FAMILIES = (*FAMILIES, *MIXED_FAMILIES)


def rc(sequence):
    return sequence.translate(COMP)[::-1]


def fingerprint(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def pick_alt(base, rng):
    return rng.choice(DNA.replace(base, ""))


def template(rng, family, length=2600):
    # Legacy v1 reproduction only; not called by active HXB2-derived tests.
    seq = "".join(rng.choices(DNA, k=length))
    if family == "gc_dropout":
        seq = ("".join(rng.choices("AT", k=950)) +
               "".join(rng.choices("GC", k=950)) +
               "".join(rng.choices(DNA, k=length-1900)))
    if family == "homopolymer_slippage":
        seq = seq[:840] + "A" * 56 + seq[896:1450] + "G" * 48 + seq[1498:]
    if family == "tandem_repeat":
        seq = seq[:1050] + seq[540:860] + seq[1050:]
    if family == "inverted_repeat":
        seq = seq[:1340] + rc(seq[350:670]) + seq[1340:]
    return seq


def haplotypes(rng, family):
    dominant = template(rng, family)
    if family not in ("minority_5pct", "minority_30pct", "equal_strains",
                      "complex_mixture"):
        return [dominant], [1.0]
    variants = [dominant]
    for i in range(1, 4 if family == "complex_mixture" else 2):
        bases = list(dominant)
        for _ in range(13 if family == "complex_mixture" else 8):
            position = rng.randrange(60, len(bases)-60)
            bases[position] = pick_alt(bases[position], rng)
        variants.append("".join(bases))
    if family == "minority_5pct":
        return variants, [0.95, 0.05]
    if family == "minority_30pct":
        return variants, [0.7, 0.3]
    if family == "equal_strains":
        return variants, [0.5, 0.5]
    return variants, [0.65, 0.25, 0.08, 0.02]


def read_errors(sequence, family, rng, *, mate, start, calibrated=True):
    """Empirical Phred quantiles; controlled perturbations alter Q and errors."""
    bases = list(sequence)
    qs = (quality_values(rng, mate) if calibrated
          else [40] * len(bases))
    for i, base in enumerate(bases):
        q = qs[i]
        if family == "quality_decay" and i > 90:
            q = max(5, q - round(19 * (i-90) / (len(bases)-90)))
        if family == "cycle_bursts" and 65 <= i < 78:
            q = 8
        if family == "mate_quality_asymmetry" and mate == 2:
            q = min(q, 14)
        if family == "iid_errors":
            q = min(q, 22)
        if family == "systematic_errors" and (start+i) % 193 == 71:
            q = 2
        qs[i] = q
        probability = 0.0 if family == "clonal" else 10 ** (-q / 10)
        if family == "iid_errors":
            probability = max(probability, 0.006)
        if family == "systematic_errors" and (start+i) % 193 == 71:
            probability = 0.82
        if rng.random() < probability:
            bases[i] = pick_alt(base, rng)
    if family == "tandem_repeat" and rng.random() < 0.12:
        at = rng.randrange(40, len(bases)-35)
        bases[at:at+28] = bases[at-28:at]
    if family == "inverted_repeat" and rng.random() < 0.12:
        at = rng.randrange(12, len(bases)-48)
        bases[at:at+32] = list(rc("".join(bases[at:at+32])))
    if family == "homopolymer_slippage":
        sites = [i for i in range(4, len(bases)-2)
                 if len(set(bases[i-4:i+2])) == 1]
        if sites and rng.random() < 0.16:
            at = rng.choice(sites)
            if rng.random() < 0.5:
                bases.pop(at)
                bases.append(rng.choice(DNA))
            else:
                bases.insert(at, bases[at])
                bases.pop()
    return "".join(bases), "".join(chr(33 + q) for q in qs)


def choose_fragment(rng, genome, family, *, reusable):
    insert = insert_length(rng, family)
    if family == "pcr_jackpot":
        # Repeated independent reads from one of just 13 original fragments.
        # The fixed pool stores (start, insert), in that order.
        return rng.choice(reusable)
    insert = min(insert, len(genome))
    width = len(genome) - insert + 1
    if width < 1:
        raise ValueError("fragment longer than haplotype")
    for _ in range(300):
        if family == "amplicon_hotspots":
            centers = [int(len(genome)*fraction) for fraction in (0.18, 0.48, 0.78)]
            start = max(0, min(width-1, rng.choice(centers) + rng.gauss(0, 90)))
            start = int(start)
        else:
            start = rng.randrange(width)
        if family == "coverage_hole":
            # Hard interval with no fragment evidence, not merely low coverage.
            hole = (int(len(genome)*0.43), int(len(genome)*0.54))
            if start < hole[1] and start+insert > hole[0]:
                continue
        if family == "gc_dropout":
            gc = (genome[start:start+insert].count("G")
                  + genome[start:start+insert].count("C")) / insert
            if rng.random() > max(0.04, 1-5*abs(gc-0.46)):
                continue
        return start, insert
    # Fixed RNG and bounded sampling, without silently relaxing a hole.
    raise ValueError("could not sample a valid fragment")


def _write_gzip(path, records):
    with path.open("xb") as handle:
        with gzip.GzipFile(fileobj=handle, filename="", mode="wb", mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="ascii", newline="\n") as output:
                output.writelines(records)


def _umi_rng(seed):
    return random.Random(int.from_bytes(
        hashlib.sha256(f"{PCR_JACKPOT_UMI_MODE}:{seed}".encode()).digest()[:8], "big"))


def _distinct_umis(rng, count):
    umis = []
    while len(umis) < count:
        umi = "".join(rng.choice(DNA) for _ in range(UMI_LENGTH))
        if umi not in umis:
            umis.append(umi)
    return umis


def _mutate_umi(umi, rng):
    position = rng.randrange(len(umi))
    return umi[:position] + pick_alt(umi[position], rng) + umi[position+1:]


def _umi_molecules(reusable, umis, pool, genome_length):
    """Return (start, insert, umi) per original molecule for one pool."""
    if pool in ("jackpot", "independent", UMI_MIXTURE_POOL):
        return [(start, insert, umi)
                for (start, insert), umi in zip(reusable, umis)]
    if pool == "clonal":
        return [(reusable[0][0], reusable[0][1], umis[0])]
    if pool == "coordinate-collision":
        start, insert = reusable[0]
        return [(start, insert, umis[0]), (start, insert, umis[1])]
    if pool == "umi-collision":
        first = reusable[0]
        second = next((fragment for fragment in reusable[1:] if fragment != first),
                      None)
        if second is None:
            second = ((first[0] + 1) % (genome_length - FRAGMENT + 1), FRAGMENT)
        return [(first[0], first[1], umis[0]), (second[0], second[1], umis[0])]
    if pool == "umi-error":
        return [(reusable[0][0], reusable[0][1], umis[0])]
    raise ValueError("unknown UMI pool")


def _mixture_schedule(seed, molecule_count, total):
    """Assign each mixture pair to a molecule: independent once, then ladder.

    The amplified molecules are the first
    ``UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)`` molecules,
    grouped by stratum; the remaining molecules are independent and get
    exactly one pair each. The schedule is shuffled deterministically so the
    amplified reads are not clustered at the end of the file.
    """
    amplified = UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)
    independent = molecule_count - amplified
    if independent < 0:
        raise ValueError("mixture needs room for every amplified stratum")
    expected = independent + UMI_MIXTURE_STRATUM_MOLECULES * sum(UMI_MIXTURE_LADDER)
    if total != expected:
        raise ValueError(f"mixture pairs {total} != declared {expected}")
    schedule = list(range(amplified, molecule_count))
    for stratum, copies in enumerate(UMI_MIXTURE_LADDER):
        start = stratum * UMI_MIXTURE_STRATUM_MOLECULES
        schedule.extend(molecule
                        for molecule in range(start, start + UMI_MIXTURE_STRATUM_MOLECULES)
                        for _ in range(copies))
    rng = random.Random(int.from_bytes(
        hashlib.sha256(f"umi-mixture-schedule:{seed}".encode()).digest()[:8],
        "big"))
    rng.shuffle(schedule)
    return schedule


def generate_case(root, family, seed, pairs=900, *,
                  truth_model=None, historical_random=False,
                  umi_mode=None, umi_pool="jackpot", umi_molecules=13,
                  umi_insert_range=None, umi_ladder_region=None):
    if family not in ACTIVE_FAMILIES or not isinstance(seed, int) or seed < 0:
        raise ValueError("invalid synthetic case")
    if umi_mode is not None:
        if umi_mode != PCR_JACKPOT_UMI_MODE:
            raise ValueError("unknown UMI mode")
        if family != "pcr_jackpot":
            raise ValueError("UMI mode requires pcr_jackpot")
        if historical_random or truth_model is not None:
            raise ValueError("UMI mode requires the active HXB2 generator")
        if umi_pool not in UMI_EXPERIMENT_POOLS:
            raise ValueError("unknown UMI pool")
        if umi_molecules < 1:
            raise ValueError("at least one UMI molecule required")
        if umi_insert_range is not None:
            lower, upper = umi_insert_range
            if lower < READ_LENGTH or upper < lower:
                raise ValueError("invalid UMI insert range")
        if umi_ladder_region is not None:
            if umi_pool != UMI_MIXTURE_POOL:
                raise ValueError("UMI ladder region requires the mixture pool")
            if (not isinstance(umi_ladder_region, (tuple, list))
                    or len(umi_ladder_region) != 2
                    or not all(isinstance(value, int)
                               for value in umi_ladder_region)
                    or umi_ladder_region[0] < 0
                    or umi_ladder_region[1] - umi_ladder_region[0] < FRAGMENT):
                raise ValueError("invalid UMI ladder region")
            if umi_molecules < (UMI_MIXTURE_STRATUM_MOLECULES
                                * len(UMI_MIXTURE_LADDER)):
                raise ValueError("UMI ladder region needs room for every "
                                 "ladder molecule")
    elif umi_insert_range is not None:
        raise ValueError("UMI insert range requires UMI mode")
    elif umi_ladder_region is not None:
        raise ValueError("UMI ladder region requires UMI mode")
    molecule_count = umi_molecules
    minimum_pairs = (13 if umi_mode is not None and umi_pool == "independent"
                     else 20)
    if pairs < minimum_pairs:
        raise ValueError(f"at least {minimum_pairs} pairs required")
    case_name = (f"{family}-{umi_pool}-s{seed:03d}"
                 if umi_mode is not None and molecule_count == 13
                 else f"{family}-{umi_pool}-m{molecule_count}-s{seed:03d}"
                 if umi_mode is not None else f"{family}-s{seed:03d}")
    case = Path(root) / case_name
    if case.exists():
        raise FileExistsError(f"refusing to overwrite {case}")
    read_dir = case / "reads"
    truth_dir = case / "hidden-truth"
    read_dir.mkdir(parents=True)
    truth_dir.mkdir()
    rng = random.Random(int.from_bytes(
        hashlib.sha256(f"expanded-v1:{family}:{seed}".encode()).digest()[:8], "big"))
    new_model = truth_model is None and not historical_random
    mixed_model = new_model and family in MIXED_FAMILIES
    if mixed_model:
        from .mixed_truth import haplotypes as truth_model
    elif new_model:
        from .hxb2_truth import haplotypes as hxb2_haplotypes
        truth_model = lambda family, seed: hxb2_haplotypes(family, seed, revision=2)
    if historical_random:
        if truth_model is not None:
            raise ValueError("cannot mix HXB2 and legacy truth generators")
        # Historical-only v1 reproduction; never qualified under Intent 008.
        genomes, fractions = haplotypes(rng, family)
        decoy = template(rng, "clonal")
        ancestry = None
    else:
        genomes, fractions, decoy, ancestry = truth_model(family, seed)
    fragment_count = molecule_count if umi_mode is not None else 13
    if family != "pcr_jackpot":
        reusable = []
    elif umi_mode is not None and umi_insert_range is not None:
        # Broadened insert mixture for the UMI experiment: each original
        # molecule keeps one (start, insert) for all its amplified copies.
        lower, upper = umi_insert_range
        reusable = []
        for _ in range(fragment_count):
            insert = rng.randrange(lower, upper + 1)
            reusable.append(
                (rng.randrange(len(genomes[0]) - insert + 1), insert))
    else:
        reusable = [(rng.randrange(len(genomes[0])-FRAGMENT+1), FRAGMENT)
                    for _ in range(fragment_count)]
    if umi_ladder_region is not None:
        start, end = umi_ladder_region
        if end > len(genomes[0]):
            raise ValueError("UMI ladder region exceeds the truth")
        amplified = UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)
        for index in range(amplified):
            _, insert = reusable[index]
            if insert > end - start:
                raise ValueError("UMI ladder region is shorter than a fragment")
            reusable[index] = (rng.randrange(start, end - insert + 1), insert)
    umi_molecules = None
    umi_rng = None
    mutated_umi = None
    if umi_mode is not None:
        umi_rng = _umi_rng(seed)
        umis = _distinct_umis(umi_rng, molecule_count)
        umi_molecules = _umi_molecules(
            reusable, umis, umi_pool, len(genomes[0]))
        if umi_pool == "umi-error":
            mutated_umi = _mutate_umi(umis[0], umi_rng)
    low_target = None
    if new_model and family == "low_depth":
        total, low_target = low_depth_pair_count(len(genomes[0]), seed, pairs)
    elif umi_molecules is not None and umi_pool == "independent":
        total = len(umi_molecules)
    else:
        total = max(20, pairs//4) if family == "low_depth" else (
            3*pairs if family == "ultradeep" else pairs)
    mixture_schedule = None
    if umi_molecules is not None and umi_pool == UMI_MIXTURE_POOL:
        mixture_schedule = _mixture_schedule(seed, len(umi_molecules), total)
    first, second = [], []
    labels = []
    counts = [0] * len(genomes)
    starts = set()
    contaminants = chimeras = 0
    for i in range(total):
        index = rng.choices(range(len(genomes)), weights=fractions)[0]
        counts[index] += 1
        genome = genomes[index]
        contaminated = family == "contaminated" and rng.random() < 0.035
        if contaminated:
            genome = decoy
            contaminants += 1
        umi = molecule = None
        if umi_molecules is not None:
            if umi_pool == "independent":
                molecule = i
            elif umi_pool == "clonal":
                molecule = 0
            elif umi_pool == UMI_MIXTURE_POOL:
                molecule = mixture_schedule[i]
            else:
                molecule = rng.randrange(len(umi_molecules))
            start, insert, umi = umi_molecules[molecule]
            if umi_pool == "umi-error" and rng.random() < 0.10:
                umi = mutated_umi
            labels.append({"pair": i, "molecule": molecule, "umi": umi,
                           "fragment_start": start, "fragment_insert": insert})
        else:
            start, insert = choose_fragment(
                rng, genome, family, reusable=reusable)
        starts.add((start, insert, index))
        r1 = genome[start:start+READ_LENGTH]
        r2 = rc(genome[start+insert-READ_LENGTH:start+insert])
        if rng.random() < (0.08 if family == "strand_bias" else 0.5):
            # Ordinary paired-end fragments are sampled from both strands.
            # The biased library has only 8% reverse-strand fragment starts.
            r1, r2 = r2, r1
        if family == "discordant_pairs" and rng.random() < 0.08:
            new_start = rng.randrange(len(genome)-READ_LENGTH+1)
            r2 = rc(genome[new_start:new_start+READ_LENGTH])
            chimeras += 1
        r1, q1 = read_errors(r1, family, rng, mate=1, start=start,
                             calibrated=new_model)
        r2, q2 = read_errors(r2, family, rng, mate=2,
                             start=start+insert-READ_LENGTH,
                             calibrated=new_model)
        if family == "adapter_tails":
            # A shared technical tail can falsely join unrelated templates.
            r1, r2 = r1[:-18] + "AGATCGGAAGAGCACACG", r2[:-18] + "AGATCGGAAGAGCACACG"
        name = f"synthetic:{family}:{seed}:{i:08d}"
        # A UMI is a trailing comment token after the CASAVA descriptor, so
        # existing consumers still see the same two header fields.
        umi_token = f" UB:Z:{umi}" if umi is not None else ""
        # MiCall fastq_g2p parses the Illumina CASAVA read descriptor as
        # a separate whitespace-delimited token; no wrapper rewrites reads.
        first.append(f"@{name} 1:N:0:1{umi_token}\n{r1}\n+\n{q1}\n")
        second.append(f"@{name} 2:N:0:1{umi_token}\n{r2}\n+\n{q2}\n")
    fq1, fq2 = read_dir / "R1.fastq.gz", read_dir / "R2.fastq.gz"
    truth = truth_dir / "haplotypes.fasta"
    _write_gzip(fq1, first)
    _write_gzip(fq2, second)
    truth.write_text("".join(
        f">haplotype_{i+1}\n{genome}\n" for i, genome in enumerate(genomes)))
    labels_path = None
    if umi_molecules is not None:
        labels_path = truth_dir / "molecule-labels.json"
        labels_path.write_text(json.dumps({
            "schema": "ivanka.expanded.pcr-jackpot-umi-labels.v1",
            "mode": umi_mode, "pool": umi_pool, "seed": seed,
            "evaluation_only": True,
            "method": "generator-assigned original-fragment identity",
            "molecules": [
                {"molecule": i, "fragment_start": start,
                 "fragment_insert": insert, "umi": umi}
                for i, (start, insert, umi) in enumerate(umi_molecules)],
            "pairs": labels,
        }, indent=2, sort_keys=True) + "\n")
    data = {
        "schema": ("ivanka.expanded.synthetic.multi_viral.v1" if mixed_model
                   else "ivanka.expanded.synthetic.hxb2.v2" if new_model
                   else "ivanka.expanded.synthetic.hxb2.v1" if ancestry is not None
                   else "ivanka.expanded.synthetic.v1"),
        "family": family, "seed": seed,
        **({"truth_model_revision": 3 if mixed_model else 2,
            "read_model_revision": 2, "score_model_revision": 2,
            "quality_profile_sha256": fingerprint(PROFILE),
            "low_depth_target_x": low_target,
            "requested_normal_pairs": pairs,
            "nominal_coverage_x": round(total * 2 * READ_LENGTH /
                                        len(genomes[0]), 4),
            "fragment_sampling_model": "prespecified_three_mode_v1"}
           if new_model else {}),
        "pairs": total, "read_length": READ_LENGTH, "haplotype_count": len(genomes),
        "nominal_fractions": fractions, "sampled_haplotype_pairs": counts,
        "unique_fragment_coordinates": len(starts), "chimeric_mates": chimeras,
        "contamination_pairs": contaminants, "truth_is_evaluation_only": True,
        "read_files": ["reads/R1.fastq.gz", "reads/R2.fastq.gz"],
        "hidden_truth_file": "hidden-truth/haplotypes.fasta",
        **({("mixed_ancestry" if mixed_model else "hxb2_ancestry"): ancestry}
           if ancestry is not None else {}),
        **({"synthetic_mode": umi_mode, "umi_pool": umi_pool,
            "umi_length": UMI_LENGTH,
            "umi_molecule_count": len(umi_molecules),
            "molecule_labels_file": "hidden-truth/molecule-labels.json",
            "umi_error_rate": 0.10 if umi_pool == "umi-error" else 0.0,
            **({"umi_mixture_ladder": list(UMI_MIXTURE_LADDER),
                "umi_mixture_stratum_molecules": UMI_MIXTURE_STRATUM_MOLECULES,
                "umi_independent_molecules": len(umi_molecules)
                - UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)}
               if umi_pool == UMI_MIXTURE_POOL else {}),
            **({"umi_insert_range": list(umi_insert_range)}
               if umi_insert_range is not None else {}),
            **({"umi_ladder_region": list(umi_ladder_region)}
               if umi_ladder_region is not None else {})}
           if umi_molecules is not None else {}),
        "sha256": {str(path.relative_to(case)): fingerprint(path)
                   for path in (fq1, fq2, truth,
                                *((labels_path,) if labels_path else ()))},
    }
    (case / "manifest.json").write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
    return data


def generate_cohort(root, seeds=16, pairs=10000, *,
                    truth_model=None, historical_random=False,
                    split="development", resume=False):
    root = Path(root)
    if root.exists() and any(root.iterdir()) and not resume:
        raise FileExistsError(f"refusing nonempty cohort {root}")
    root.mkdir(parents=True, exist_ok=True)
    if resume and (root / "cohort.json").exists():
        from .hxb2_cohort import verify_cohort
        verify_cohort(root, expected=len(ACTIVE_FAMILIES) * seeds)
        existing = json.loads((root / "cohort.json").read_text())
        if (existing.get("split") != split
                or existing.get("normal_pairs") != pairs
                or existing.get("seeds_per_family") != seeds):
            raise ValueError("resumed cohort parameters differ")
        return existing
    if split not in ("development", "validation"):
        raise ValueError("unknown synthetic cohort split")
    if split == "validation" and (historical_random or truth_model is not None):
        raise ValueError("holdout requires versioned HXB2 generator")
    seed_start = 900 if split == "validation" else 0
    families = FAMILIES if truth_model is not None or historical_random else ACTIVE_FAMILIES
    records = []
    for family in families:
        for seed in range(seed_start, seed_start + seeds):
            case = root / f"{family}-s{seed:03d}"
            if resume and case.exists():
                from .hxb2_truth import validate
                if not (case / "manifest.json").is_file():
                    raise ValueError(f"incomplete synthetic case requires audit: {case}")
                previous = json.loads((case / "manifest.json").read_text())
                if (previous.get("family") != family
                        or previous.get("seed") != seed
                        or previous.get("requested_normal_pairs") != pairs
                        or not validate(case)):
                    raise ValueError(f"resumed synthetic case is not verified: {case}")
                records.append(previous)
            else:
                records.append(generate_case(root, family, seed, pairs,
                                             truth_model=truth_model,
                                             historical_random=historical_random))
    manifest = {"schema": ("ivanka.expanded.cohort.v1"
                           if historical_random else
                           "ivanka.expanded.cohort.hxb2.v1" if truth_model
                           else "ivanka.expanded.cohort.hxb2.v4"),
                "families": list(families),
                "seeds_per_family": seeds, "samples": len(records),
                "seed_start": seed_start, "split": split,
                "normal_pairs": pairs,
                **({"quality_profile_sha256": fingerprint(PROFILE)}
                   if not historical_random and truth_model is None else {}),
                "cases": [{"id": f"{x['family']}-s{x['seed']:03d}",
                           "sha256": x["sha256"]} for x in records]}
    pending = root / "cohort.json.pending"
    with pending.open("w" if resume else "x") as out:
        json.dump(manifest, out, indent=2, sort_keys=True)
        out.write("\n")
    pending.replace(root / "cohort.json")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seeds", type=int, default=16)
    parser.add_argument("--pairs", type=int, default=10000)
    parser.add_argument("--resume", action="store_true",
                        help="verify completed cases and resume interrupted generation")
    parser.add_argument("--split", choices=("development", "validation"),
                        default="development")
    parser.add_argument("--historical-random-only", action="store_true",
                        help="reproduce ineligible v1 diagnostics; never qualify")
    args = parser.parse_args()
    if not (1 <= args.seeds <= 128):
        parser.error("--seeds must be 1..128")
    cohort = generate_cohort(args.out, args.seeds, args.pairs,
                             historical_random=args.historical_random_only, split=args.split,
                             resume=args.resume)
    print(json.dumps({"samples": cohort["samples"],
                      "families": len(cohort["families"])}, sort_keys=True))


if __name__ == "__main__":
    main()
