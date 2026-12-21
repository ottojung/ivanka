"""Read and library model of the realistic cohort (Intent 027, milestone 3).

Calibrated from aggregate statistics of the physical libraries where they
exist (read length 251, per-cycle quality quantiles, mate-overlap insert
lengths); every other parameter is a stated assumption, listed in ASSUMPTIONS.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

REFERENCES = Path(__file__).parent / "references"
PROFILE = REFERENCES / "read-profile-2x251-20261221.json"
ADAPTER = "AGATCGGAAGAGCACACGTCTGAACTCCAGTCACATCTCGTATGCCGTCTTCTGCTTG"
ASSUMPTIONS = {
    "read_301_quality": "cycles 252-301 repeat the quantiles of cycle 251 lowered by one "
                        "Phred unit every 10 cycles; no 2x300 library was available",
    "substitution": "a base is replaced with probability 10^(-Q/10) of its sampled quality",
    "indel_per_base": 2e-5,
    "indel_homopolymer_factor": 10,
    "indel_homopolymer_length": 4,
    "nfl_insert_mean": 420,
    "nfl_insert_sd": 110,
}


@lru_cache(maxsize=1)
def profile():
    data = json.loads(PROFILE.read_text())
    if data.get("schema") != "ivanka.realistic.read_profile.v1":
        raise ValueError("unrecognized read profile")
    return data


def cycle_quantiles(mate, length):
    """Eight quality quantiles per cycle for a read of LENGTH (251 or 301)."""
    rows = profile()["cycle_quantiles"][mate - 1]
    if length <= len(rows):
        return rows[:length]
    last = rows[-1]
    extra = [[max(2, q - 1 - i // 10) for q in last] for i in range(length - len(rows))]
    return rows + extra


def qualities(rng, mate, length):
    """Correlated quality bands, as in benchmarks/expanded/read_model.py."""
    rows = cycle_quantiles(mate, length)
    band = rng.randrange(8)
    out = []
    for i, quantiles in enumerate(rows):
        if i and i % 25 == 0 and rng.random() < 0.4:
            band = rng.randrange(8)
        out.append(quantiles[band])
    return out


def overlap_insert(rng):
    """Insert length drawn from the observed mate-overlap histogram."""
    data = profile()
    bins = sorted((int(k), v) for k, v in data["overlap_insert_histogram"].items())
    total = sum(v for _, v in bins)
    pick = rng.randrange(total)
    for start, count in bins:
        if pick < count:
            return start + rng.randrange(data["insert_bin"])
        pick -= count
    raise AssertionError("histogram walk")


def nfl_insert(rng):
    mean, sd = ASSUMPTIONS["nfl_insert_mean"], ASSUMPTIONS["nfl_insert_sd"]
    return max(120, int(rng.gauss(mean, sd)))


def homopolymer_at(seq, i):
    base, left, right = seq[i], i, i
    while left > 0 and seq[left - 1] == base:
        left -= 1
    while right + 1 < len(seq) and seq[right + 1] == base:
        right += 1
    return right - left + 1


def sequencing_errors(rng, seq, quals):
    """Apply quality-driven substitutions and homopolymer-aware indels."""
    out = []
    rate = ASSUMPTIONS["indel_per_base"]
    for i, base in enumerate(seq):
        indel = rate * (ASSUMPTIONS["indel_homopolymer_factor"]
                        if homopolymer_at(seq, i) >= ASSUMPTIONS["indel_homopolymer_length"] else 1)
        roll = rng.random()
        if roll < indel / 2:
            continue  # deletion
        if roll < indel:
            out.append(rng.choice("ACGT"))  # insertion before this base
        q = quals[min(len(out), len(quals) - 1)]
        if rng.random() < 10 ** (-q / 10):
            base = rng.choice("ACGT".replace(base, ""))
        out.append(base)
    return "".join(out)


def pairs_for_depth(depth, target_length, read_length):
    return max(1, math.ceil(depth * target_length / (2 * read_length)))
