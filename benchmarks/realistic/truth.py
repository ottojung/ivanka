"""Patient truth for the realistic cohort: a diverged master and its quasispecies.

Designs follow the real benchmark projects: HIV near-full-length (NFLHIVDNA),
the HIV V3 amplicon (V3LOOP), the HCV NS5b amplicon (MidHCV) for genotypes
1a to 6a, and diploid HLA-B. All sequences come from pinned public references.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent / "references"
EXPANDED = Path(__file__).parent.parent / "expanded" / "references"
HCV = {"1a": "AF009606.1", "1b": "AJ238799.1", "2a": "AB047639.1", "2b": "D10988.1",
       "3a": "D17763.1", "4a": "Y11604.1", "5a": "Y13184.1", "6a": "Y12083.1"}
# MiCall NS5b region reference used to place the amplicon in each genome.
NS5B = {"1a": "HCV1A-H77-NS5b", "1b": "HCV1B-Con1-NS5b", "2a": "HCV2-JFH-1-NS5b",
        "2b": "HCV2-JFH-1-NS5b", "3a": "HCV3-S52-NS5b", "4a": "HCV4-ED43-NS5b",
        "5a": "HCV5-SA13-NS5b", "6a": "HCV6-EUHK2-NS5b"}
NS5B_AMPLICON = 1600   # MidHCV consensus lengths in the physical cohort reach about 1.6 kb.
V3_AMPLICON = (6990, 7330)  # HXB2 zero-based; about 340 nt, the observed insert peak.
CONTAMINANTS = {"phix": "NC_001422.1", "human_mito": "NC_012920.1"}


def _fasta(path):
    return "".join(l.strip() for l in path.read_text().splitlines()
                   if l and not l.startswith(">")).upper()


def verify():
    manifest = json.loads((HERE / "manifest.json").read_text())
    for name, digest in manifest["files"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != digest:
            raise ValueError("unpinned realistic reference " + name)


def regions():
    return json.loads((HERE / "micall-regions-8458f9e5.json").read_text())["regions"]


CODONS = {a + b + c: aa for (a, b, c), aa in zip(
    ((x, y, z) for x in "TCAG" for y in "TCAG" for z in "TCAG"),
    "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG")}


def translate(seq):
    return "".join(CODONS.get(seq[i:i + 3], "X") for i in range(0, len(seq) - 2, 3))


def locate_protein(genome, protein):
    """Nucleotide start of the region whose translation best matches PROTEIN."""
    best = None
    for frame in range(3):
        offset = locate(translate(genome[frame:]), protein, k=5)
        votes = locate.votes
        if best is None or votes > best[0]:
            best = (votes, frame + 3 * offset)
    return best[1]


def locate(genome, probe, k=15):
    """Start of PROBE in GENOME by the most frequent k-mer offset (no alignment library)."""
    votes = {}
    index = {}
    for i in range(len(genome) - k + 1):
        index.setdefault(genome[i:i + k], []).append(i)
    for j in range(len(probe) - k + 1):
        for i in index.get(probe[j:j + k], ()):
            votes[i - j] = votes.get(i - j, 0) + 1
    if not votes:
        locate.votes = 0
        return 0
    best = max(votes, key=lambda x: (votes[x], -x))
    locate.votes = votes[best]
    return best


def template(design):
    """The reference stretch a design samples from, before patient divergence."""
    if design == "hiv_nfl":
        return _fasta(EXPANDED / "K03455.1.fasta")
    if design == "hiv_v3":
        start, end = V3_AMPLICON
        return _fasta(EXPANDED / "K03455.1.fasta")[start:end]
    if design.startswith("hcv_"):
        genotype = design[4:]
        genome = _fasta(HERE / f"{HCV[genotype]}.fasta")
        probe = regions()[NS5B[genotype]].upper()  # NS5b protein
        start = locate_protein(genome, probe)
        centre = start + 3 * len(probe) // 2
        begin = max(0, min(len(genome) - NS5B_AMPLICON, centre - NS5B_AMPLICON // 2))
        return genome[begin:begin + NS5B_AMPLICON]
    if design == "hla_b":
        return regions()["HLA-B-seed"].upper()
    raise ValueError("unknown design " + design)


def contaminant(name):
    return _fasta(HERE / f"{CONTAMINANTS[name]}.fasta")


def mutate(rng, seq, rate):
    """Substitute about RATE of the bases at distinct random positions."""
    seq = list(seq)
    for i in rng.sample(range(len(seq)), round(rate * len(seq))):
        seq[i] = rng.choice("ACGT".replace(seq[i], "") if seq[i] in "ACGT" else "ACGT")
    return "".join(seq)


def quasispecies(rng, master, count, within):
    """COUNT haplotypes on a two-level tree around MASTER, with broken-stick frequencies."""
    if count == 1:
        return [master], [1.0]
    clade = mutate(rng, master, within / 2)
    haplotypes = [master if i % 2 == 0 else clade for i in range(count)]
    haplotypes = [mutate(rng, h, within / 2) for h in haplotypes]
    weights, remaining = [], 1.0
    for _ in range(count - 1):
        share = remaining * rng.uniform(0.3, 0.7)
        weights.append(share)
        remaining -= share
    weights.append(remaining)
    return haplotypes, sorted(weights, reverse=True)


def patient(rng, design, divergence, count, within):
    """Haplotypes and frequencies of one sample; HLA-B is two alleles near 50:50."""
    master = mutate(rng, template(design).replace("N", "A"), divergence)
    if design == "hla_b":
        other = mutate(rng, master, max(within, 0.01))
        first = rng.uniform(0.45, 0.55)
        return [master, other], [first, 1 - first]
    return quasispecies(rng, master, count, within)
