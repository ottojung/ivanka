"""Freeze scientific computation and sampling for the v1 public metric keys.

Provenance readers can evolve without changing scientific semantics. Changing
a pinned evaluator or stage parser requires a new explicitly reviewed policy;
different science must never silently share a public comparison key.
"""
from dataclasses import asdict
import math

from benchmarks.read_metrics_oracle import Config

SCIENCE = {
    "benchmarks.read_metrics_oracle": "7af6c13c3378922d4733781c054f89f3eb205f7973c8c6028455cec75b0f5267",
    "benchmarks.snv_q15_fastq": "5dbe28f6b3482f34038b4d9f3c0c3cb247da84c5ad4157c21460eee356cd5718",
    "benchmarks.uncovered_consensus": "97a397dbd58519a8b5e739849f0cc2b17f20c548a2782d39d15a8e2e25a845e8",
}
COUNT_KEYS = ("pairs", "reliable_kmers", "assembly_kmers", "shared_kmers",
              "tolerant_compatible_pairs")


def require_implementation(implementation, config):
    if config != asdict(Config()) or any(
            implementation.get(key) != pin for key, pin in SCIENCE.items()):
        raise ValueError("read metric scientific implementation or policy differs")


def validate_counts(counts, values, n):
    """Enforce common denominators and missingness in every measured stage."""
    if (set(counts) != set(COUNT_KEYS)
            or not all(type(counts[k]) is int and counts[k] >= 0 for k in COUNT_KEYS[:-1])
            or counts["pairs"] != n):
        raise ValueError("invalid read metric stage count denominator")
    r, a, c, p = (counts[k] for k in COUNT_KEYS[1:])
    if (c > min(r, a) or (p is not None and (type(p) is not int or not 0 <= p <= n))
            or values["read_kmer_recall"] != (c/r if r else None)
            or values["read_kmer_precision"] != (c/a if r and a else None)
            or values["paired_read_consistency"] != (p/n if p is not None and n else None)):
        raise ValueError("read metric fraction differs from counts")
    # The tolerant pairing and seeded likelihood share the same bounded
    # placement enumeration. Neither can be partially reported after overflow.
    if ((values["seeded_mean_pair_nll_upper_bound"] is None) != (p is None or n == 0)
            or (values["read_supported_continuity_nt"] is None) != (r == 0)):
        raise ValueError("read metric missingness differs from measurement")
    continuity = values["read_supported_continuity_nt"]
    if continuity is not None and (type(continuity) not in (int, float)
            or not math.isfinite(continuity) or not 0 <= continuity <= Config().max_assembly_bases):
        raise ValueError("invalid supported continuity length")
