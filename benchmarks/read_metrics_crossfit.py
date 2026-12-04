"""Experimental cross-fitted abundance likelihood; not a qualification metric.

Hold out original read pairs when estimating mixture weights. For each contig
and observed read lengths, the fragment prior is uniform over feasible inward
fragments and the two orientations. A contig with no feasible fragment emits
uniform noise. Seed truncation retains the full per-component normalizer, so
reported loss is an upper bound at the fitted weights, not an exact likelihood.
"""
import argparse
import json
import math
from bisect import bisect_left
from dataclasses import asdict, replace

import numpy as np

from benchmarks.read_metrics_oracle import (
    AMBIGUOUS,
    DNA,
    CandidateBudgetExceeded,
    Config,
    bounded_fasta,
    canonical,
    emission,
    fragment_count,
    logadd,
    original_pair_sample,
    rc,
    seed_starts,
    trim_adapter,
)

SCHEMA = "read-metrics-crossfit-experimental-v1"
MAX_COMPONENTS = 128
MAX_MATRIX_CELLS = 128000
FOLDS = 2


def component_log_probability(seq, left, right, cfg, remaining):
    """Seed-truncated marginal of one normalized component, in log space."""
    a, aq = left
    b, bq = right
    n = fragment_count(seq, len(a), len(b), cfg)
    if not n:
        return noise_log_probability(left, right)
    total = -math.inf
    for oriented in (seq, rc(seq)):
        starts = seed_starts(oriented, a, cfg.seed_blocks, remaining)
        ends = seed_starts(oriented, rc(b), cfg.seed_blocks, remaining)
        right_scores = {}
        for start in starts:
            lo = max(start, start+len(a)-len(b),
                     start+cfg.insert_min-len(b))
            hi = start+cfg.insert_max-len(b)
            j = bisect_left(ends, lo)
            if j == len(ends) or ends[j] > hi:
                continue
            first = emission(a, aq, oriented[start:start+len(a)])
            while j < len(ends) and ends[j] <= hi:
                remaining[0] -= 1
                if remaining[0] < 0:
                    raise CandidateBudgetExceeded
                end = ends[j]
                if end not in right_scores:
                    right_scores[end] = emission(
                        b, bq, rc(oriented[end:end+len(b)]))
                total = logadd(total, first+right_scores[end])
                j += 1
    return total-math.log(2*n)


def noise_log_probability(left, right):
    return -sum(c != "N" for c in left[0]+right[0])*math.log(4)


def component_matrix(contigs, pairs, cfg):
    """Bound memory and work independently of the candidate assembly."""
    unique = set()
    bases = 0
    for seq in contigs:
        seq = seq.upper().translate(AMBIGUOUS)
        bases += len(seq)
        if bases > cfg.max_assembly_bases or set(seq) - (DNA | {"N"}):
            raise ValueError("invalid assembly or assembly base budget exceeded")
        if seq:
            unique.add(canonical(seq))
    if len(unique) > MAX_COMPONENTS:
        raise CandidateBudgetExceeded
    seqs = sorted(unique)
    matrix, noise = [], []
    remaining = [cfg.seeded_candidate_budget]
    for left, right in pairs:
        if len(noise) >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        if (len(noise)+1)*len(seqs) > MAX_MATRIX_CELLS:
            raise CandidateBudgetExceeded
        for seq, qual in (left, right):
            if (not seq or len(seq) != len(qual) or set(seq) - (DNA | {"N"})
                    or any(not 33 <= ord(q) <= 126 for q in qual)):
                raise ValueError("invalid paired read")
        left, right = (trim_adapter(x, cfg.adapter_trim_min) for x in (left, right))
        noise.append(noise_log_probability(left, right))
        matrix.append([component_log_probability(s, left, right, cfg, remaining)
                       for s in seqs])
    return np.asarray(matrix, dtype=float).reshape(len(noise), len(seqs)), np.asarray(noise)


def log_mixture(matrix, noise, weights, noise_fraction):
    """Stable log probabilities and component responsibilities."""
    weighted = matrix + np.log(weights)[None, :] + math.log1p(-noise_fraction)
    baseline = noise + math.log(noise_fraction)
    maximum = np.maximum(weighted.max(axis=1), baseline)
    summed = np.exp(weighted-maximum[:, None]).sum(axis=1) + np.exp(baseline-maximum)
    logs = maximum + np.log(summed)
    return logs, np.exp(weighted-logs[:, None])


def fit_weights(matrix, noise, noise_fraction, pseudocount=1., max_iterations=100,
                tolerance=1e-8):
    """MAP EM with symmetric Dirichlet(alpha=1+pseudocount) prior.

    Fixed noise fraction is not fitted. Each training observation may be
    explained by noise; its missing component responsibilities are not
    forced into any assembly component.
    """
    if not (pseudocount > 0 and max_iterations >= 1 and tolerance > 0):
        raise ValueError("invalid fitting parameters")
    k = matrix.shape[1]
    weights = np.full(k, 1/k)
    for iteration in range(1, max_iterations+1):
        _, responsibility = log_mixture(matrix, noise, weights, noise_fraction)
        counts = responsibility.sum(axis=0) + pseudocount
        next_weights = counts/counts.sum()
        delta = np.max(np.abs(next_weights-weights))
        weights = next_weights
        if delta <= tolerance:
            return weights, iteration, True
    return weights, max_iterations, False


def crossfit(matrix, noise, noise_fraction):
    """Deterministic interleaving of the shared hash-ranked original sample."""
    n, k = matrix.shape
    if n != len(noise):
        raise ValueError("inconsistent sample sizes")
    if n < FOLDS:
        return {"status": "insufficient_pairs", "pairs": n, "components": k,
                "heldout_nll_upper_bound": None, "uniform_nll_upper_bound": None}
    if k == 0:
        loss = float(-noise.mean())
        return {"status": "measured", "pairs": n, "components": k,
                "heldout_nll_upper_bound": loss, "uniform_nll_upper_bound": loss,
                "folds": []}
    uniform = np.full(k, 1/k)
    baseline, _ = log_mixture(matrix, noise, uniform, noise_fraction)
    folds, heldout_total = [], 0.
    for fold in range(FOLDS):
        heldout = np.arange(n) % FOLDS == fold
        training = ~heldout
        weights, iterations, converged = fit_weights(
            matrix[training], noise[training], noise_fraction)
        logs, _ = log_mixture(matrix[heldout], noise[heldout], weights, noise_fraction)
        heldout_total -= float(logs.sum())
        folds.append({"train_pairs": int(training.sum()),
                      "heldout_pairs": int(heldout.sum()),
                      "iterations": iterations, "converged": converged,
                      "heldout_nll_upper_bound": float(-logs.mean()),
                      "weight_min": float(weights.min()),
                      "weight_max": float(weights.max())})
    return {"status": "measured", "pairs": n, "components": k,
            "heldout_nll_upper_bound": heldout_total/n,
            "uniform_nll_upper_bound": float(-baseline.mean()), "folds": folds}


def evaluate(contigs, pairs, cfg=None):
    if cfg is None:
        cfg = Config()
    try:
        matrix, noise = component_matrix(contigs, pairs, cfg)
        result = crossfit(matrix, noise, cfg.noise)
    except CandidateBudgetExceeded:
        result = {"status": "budget_exceeded", "heldout_nll_upper_bound": None,
                  "uniform_nll_upper_bound": None}
    return {"schema": SCHEMA, "config": asdict(cfg), **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assembly", "reads1", "reads2"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--max-pairs", type=int, default=1000)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs)
    pairs, total = original_pair_sample(args.reads1, args.reads2, cfg.max_pairs)
    result = evaluate(bounded_fasta(args.assembly, cfg.max_assembly_bases), pairs, cfg)
    print(json.dumps({**result, "original_pairs": total}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
