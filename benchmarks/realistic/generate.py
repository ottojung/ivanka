"""Generate one realistic synthetic case (Intent 027, milestone 3).

A case is a design (hiv_nfl, hiv_v3, hcv_<genotype>, hla_b), a depth, a read
length (251 or 301), within-patient diversity and contamination. Reads are
written as reads/R1.fastq.gz and reads/R2.fastq.gz; the generating
haplotypes, their frequencies and every parameter go to hidden-truth/, which
only scoring may open.
"""
import gzip
import hashlib
import io
import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import model, truth

COMP = str.maketrans("ACGTN", "TGCAN")


def rc(seq):
    return seq.translate(COMP)[::-1]


@dataclass(frozen=True)
class Spec:
    design: str
    depth: float
    read_length: int = 251
    divergence: float = 0.05      # patient master versus the public reference
    haplotypes: int = 3           # within-patient quasispecies size
    within: float = 0.01          # diversity between haplotypes
    contamination: dict = field(default_factory=lambda: {"phix": 0.01, "human_mito": 0.005,
                                                         "cross_sample": 0.005,
                                                         "adapter_dimer": 0.002})
    seed: int = 0

    def name(self):
        token = json.dumps(asdict(self), sort_keys=True)
        return f"{self.design}-r{self.read_length}-d{self.depth:g}-s{self.seed:03d}-" + \
            hashlib.sha256(token.encode()).hexdigest()[:8]


def _rng(spec, part):
    token = json.dumps(asdict(spec), sort_keys=True) + ":" + part
    return random.Random(int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big"))


def _fragment(rng, design, genome_length):
    """(start, insert) of one sequenced fragment."""
    if design == "hiv_v3":  # Amplicon: every fragment is the whole product.
        return 0, genome_length
    insert = model.nfl_insert(rng) if design == "hiv_nfl" else model.overlap_insert(rng)
    insert = min(insert, genome_length)
    return rng.randrange(genome_length - insert + 1), insert


def _read(rng, fragment, mate, length):
    """One mate: errors on the fragment end, adapter read-through, then quality."""
    quals = model.qualities(rng, mate, length)
    body = model.sequencing_errors(rng, fragment[:length + 8], quals)[:length]
    if len(body) < length:
        body += (model.ADAPTER + "".join(rng.choice("ACGT") for _ in range(length)))[
            :length - len(body)]
    return body, "".join(chr(q + 33) for q in quals)


def generate(root, spec):
    case = Path(root) / spec.name()
    (case / "reads").mkdir(parents=True)
    (case / "hidden-truth").mkdir()
    truth.verify()
    rng_truth = _rng(spec, "truth")
    haps, freqs = truth.patient(rng_truth, spec.design, spec.divergence, spec.haplotypes,
                                spec.within)
    others = [d for d in ("hiv_nfl", "hcv_1a", "hcv_3a") if d != spec.design]
    cross = truth.mutate(rng_truth, truth.template(rng_truth.choice(others)).replace("N", "A"), 0.05)
    sources = {"phix": truth.contaminant("phix"), "human_mito": truth.contaminant("human_mito"),
               "cross_sample": cross}
    target = max(len(h) for h in haps)
    pairs = model.pairs_for_depth(spec.depth, target, spec.read_length)
    rng = _rng(spec, "reads")
    counts = {"haplotype": [0] * len(haps), **{k: 0 for k in spec.contamination}}
    first, second = [], []
    for i in range(pairs):
        roll, kind = rng.random(), None
        for name, share in spec.contamination.items():
            if roll < share:
                kind = name
                break
            roll -= share
        if kind == "adapter_dimer":
            fragment = ""
        elif kind is not None:
            source = sources[kind]
            start, insert = _fragment(rng, "hiv_nfl", len(source))
            fragment = source[start:start + insert]
        else:
            index = rng.choices(range(len(haps)), weights=freqs)[0]
            counts["haplotype"][index] += 1
            genome = haps[index]
            start, insert = _fragment(rng, spec.design, len(genome))
            fragment = genome[start:start + insert]
        if kind is not None:
            counts[kind] += 1
        if rng.random() < 0.5:
            fragment = rc(fragment)
        s1, q1 = _read(rng, fragment, 1, spec.read_length)
        s2, q2 = _read(rng, rc(fragment), 2, spec.read_length)
        name = f"realistic:{i:08d}"
        first.append(f"@{name} 1:N:0:1\n{s1}\n+\n{q1}\n")
        second.append(f"@{name} 2:N:0:1\n{s2}\n+\n{q2}\n")
    for mate, records in (("R1", first), ("R2", second)):
        with (case / "reads" / f"{mate}.fastq.gz").open("xb") as handle:
            with gzip.GzipFile(fileobj=handle, mode="wb", filename="", mtime=0) as gz:
                with io.TextIOWrapper(gz, encoding="ascii", newline="\n") as text:
                    text.writelines(records)
    (case / "hidden-truth" / "haplotypes.fasta").write_text("".join(
        f">h{i} frequency={f:.6f}\n{h}\n" for i, (h, f) in enumerate(zip(haps, freqs))))
    manifest = {"schema": "ivanka.realistic.case.v1", "spec": asdict(spec), "pairs": pairs,
                "read_counts": counts, "assumptions": model.ASSUMPTIONS,
                "sha256": {p: hashlib.sha256((case / p).read_bytes()).hexdigest()
                           for p in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                                     "hidden-truth/haplotypes.fasta")}}
    (case / "hidden-truth" / "manifest.json").write_text(json.dumps(manifest, indent=1,
                                                                     sort_keys=True) + "\n")
    return case
