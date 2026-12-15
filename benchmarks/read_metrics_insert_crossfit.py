"""Experimental insert-bin and contig-abundance cross-fitted likelihood.

This is a bounded analysis of one likelihood model variant, not a
qualification metric: it makes no qualification claim, carries no stage
identity and never enters the signed publication snapshot.  It exists to
measure a paired-fragment model whose insert-length prior is a fitted
categorical distribution over fixed bins instead of the single uniform
range used by the published exact and abundance likelihoods.

Generative model
----------------
For one sampled original pair of adapter-trimmed reads, a fragment is an
inward pair: the left mate starts at ``s`` and the reverse-complemented
right mate ends at ``e``, with insert ``e + len(right) - s`` inside the
configured inclusive range and the whole fragment inside one contig.  The
prior is uniform over the two contig orientations and over every feasible
``(insert, start)`` placement in its bin.  Emission is the shared Phred
substitution model (qualities clamped to Q2-Q60, observed ``N`` bases
carrying no information, ambiguous expected bases emitting uniform ACGT).
The insert range is partitioned into at most six near-equal bins; a bin's
component is its placement sum divided by twice its placement count, so
each bin is a sub-probability distribution and seed truncation can only
lower it.  A fixed 1% independent uniform component covers unmapped or
foreign pairs and bins with no feasible placement.

The mixture is contig weights on the simplex times bin weights on the
simplex, plus the fixed noise fraction.  Two round-robin folds are assigned
by sampled pair order; contig and (in the joint arm) bin weights are fitted
by MAP EM under a symmetric Dirichlet(2) prior on the training folds, and a
held-out pair is scored only by the fit that excludes its fold.  The
abundance-only arm fixes the bin weights uniform.  Reported values are mean
negative log likelihoods in nats per sampled original pair, lower better,
averaged over every sampled pair.  They are upper bounds on the exact NLL
of the stated model because seed truncation retains only placements with
an exact non-ambiguous seed block.

Denominator, missing and ambiguity
----------------------------------
The denominator is every pair in the shared deterministic bottom-k sample,
including unmapped or foreign pairs and exact duplicate pairs.  A value is
``None`` (unavailable), never zero, when fewer than two pairs are sampled or
when a cell/candidate budget refuses the calculation.  An empty or
nonviable assembly with at least two pairs is measured as pure noise.
Exact duplicate contigs and exact reverse complements collapse to one
canonical component; exact duplicate read pairs stay in the denominator but
contribute identical scores to the means.  Ambiguous assembly bases are
carried as ``N`` and emit uniform ACGT; ambiguous observed read bases are
ignored by the emission; reads with symbols outside ACGTN are refused.
"""
import argparse
from bisect import bisect_left
from dataclasses import asdict, replace
import json
import math

import numpy as np

from benchmarks.read_metrics_crossfit import noise_log_probability
from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, CandidateBudgetExceeded, Config, bounded_fasta, canonical,
    emission, fragment_count, logadd, original_pair_sample, rc, seed_starts,
    trim_adapter,
)

SCHEMA = "read-metrics-insert-crossfit-experimental-v2"
POLICY = "read-metrics-insert-crossfit-experimental-v2"
VALUES = (
    "uniform_nll_upper_bound",
    "abundance_only_heldout_nll_upper_bound",
    "joint_heldout_nll_upper_bound",
)
COUNTS = ("pairs", "components", "bins", "folds")
STATUSES = ("measured", "insufficient_pairs", "budget_exceeded")
BIN_COUNT = 6
MAX_CONTIGS = 128
MAX_CELLS = 768000
FOLDS = 2
LIMITATIONS = (
    "experimental analysis only: no qualification claim, stage identity, "
    "proof family or signed-snapshot slot; never ranked or published as an "
    "arm score",
    "seed truncation keeps the full per-component normalizer only for "
    "placements with an exact seed block, so every value is an NLL upper "
    "bound for the stated model, not an exact likelihood",
    "MAP EM under a symmetric Dirichlet(2) prior, not maximum likelihood; "
    "convergence is a maximum weight-change test, not an objective-gap "
    "certificate, so an unconverged fit is retained with converged=false",
    "the noise fraction is fixed at the configured value, never fitted",
    "two folds assigned by sampled pair order; cross-fitting holds out "
    "mixture weights, not the assembly, which may have used every read",
    "insert bins are a fixed near-equal partition of the configured range, "
    "not an empirical insert distribution, and the bin weights are only "
    "identified up to the placement support of the sampled pairs",
    "no minimum read support: one pair is insufficient rather than a "
    "measured zero, and there is no threshold, gate or ranking",
    "bounded by the contig, cell and seeded-candidate budgets; a refusal is "
    "unavailable, never zero",
    "not comparable with the exact or abundance likelihood families: the "
    "prior, mixture and fitting scheme differ",
)


def insert_bins(cfg):
    """Partition the configured inclusive range into near-equal fixed bins."""
    size = cfg.insert_max - cfg.insert_min + 1
    n = min(BIN_COUNT, size)
    return [(cfg.insert_min + i * size // n, cfg.insert_min + (i + 1) * size // n - 1)
            for i in range(n)]


def component_bins(seq, left, right, cfg, bins, remaining):
    """Per-bin sub-probability of one pair on one contig under uniform placements."""
    a, aq = left
    b, bq = right
    counts = [fragment_count(seq, len(a), len(b), replace(cfg, insert_min=lo, insert_max=hi))
              for lo, hi in bins]
    accum = [-math.inf] * len(bins)
    if not any(counts):
        return [noise_log_probability(left, right)] * len(bins)
    highs = [hi for _, hi in bins]
    for oriented in (seq, rc(seq)):
        starts = seed_starts(oriented, a, cfg.seed_blocks, remaining)
        ends = seed_starts(oriented, rc(b), cfg.seed_blocks, remaining)
        right_scores = {}
        for start in starts:
            lo = max(start, start + len(a) - len(b), start + cfg.insert_min - len(b))
            hi = start + cfg.insert_max - len(b)
            j = bisect_left(ends, lo)
            if j == len(ends) or ends[j] > hi:
                continue
            first = emission(a, aq, oriented[start:start + len(a)])
            while j < len(ends) and ends[j] <= hi:
                remaining[0] -= 1
                if remaining[0] < 0:
                    raise CandidateBudgetExceeded
                end = ends[j]
                if end not in right_scores:
                    right_scores[end] = emission(b, bq, rc(oriented[end:end + len(b)]))
                insert = end + len(b) - start
                idx = bisect_left(highs, insert)
                if idx >= len(bins) or not bins[idx][0] <= insert <= bins[idx][1] or not counts[idx]:
                    raise ValueError("invalid fragment bin")
                accum[idx] = logadd(accum[idx], first + right_scores[end])
                j += 1
    noise = noise_log_probability(left, right)
    return [value - math.log(2 * n) if n else noise
            for value, n in zip(accum, counts, strict=True)]


def _assembly_sequences(contigs, cfg):
    """Distinct non-empty canonical contigs; validates symbols and base budget."""
    unique, bases = set(), 0
    for seq in contigs:
        seq = seq.upper().translate(AMBIGUOUS)
        bases += len(seq)
        if bases > cfg.max_assembly_bases or set(seq) - (DNA | {"N"}):
            raise ValueError("invalid assembly or assembly base budget exceeded")
        if seq:
            unique.add(canonical(seq))
    return sorted(unique)


def component_matrix(seqs, pairs, cfg, bins):
    """Pair rows of per-bin component log probabilities plus the noise row."""
    rows, noise = [], []
    remaining = [cfg.seeded_candidate_budget]
    for left, right in pairs:
        if len(noise) >= cfg.max_pairs:
            raise ValueError("pair budget exceeded")
        if (len(noise) + 1) * len(seqs) * len(bins) > MAX_CELLS:
            raise CandidateBudgetExceeded
        for seq, qual in (left, right):
            if (not seq or len(seq) != len(qual) or set(seq) - (DNA | {"N"})
                    or any(not 33 <= ord(q) <= 126 for q in qual)):
                raise ValueError("invalid paired read")
        left, right = (trim_adapter(x, cfg.adapter_trim_min) for x in (left, right))
        noise.append(noise_log_probability(left, right))
        rows.append([component_bins(s, left, right, cfg, bins, remaining) for s in seqs])
    return (np.asarray(rows, dtype=float).reshape(len(noise), len(seqs), len(bins)),
            np.asarray(noise, dtype=float))


def log_mixture(matrix, noise, contig_weights, bin_weights, noise_fraction):
    """Per-pair mixture log probabilities and placement responsibilities."""
    weighted = (matrix + np.log(contig_weights)[None, :, None]
                + np.log(bin_weights)[None, None, :] + math.log1p(-noise_fraction))
    baseline = noise + math.log(noise_fraction)
    maximum = np.maximum(weighted.max(axis=(1, 2)), baseline)
    shifted = np.exp(weighted - maximum[:, None, None])
    sums = shifted.sum(axis=(1, 2)) + np.exp(baseline - maximum)
    logs = maximum + np.log(sums)
    return logs, np.exp(weighted - logs[:, None, None])


def _matrix(matrix, noise):
    """Validate one finite-noise, non-NaN mixture matrix and its noise vector."""
    matrix = np.asarray(matrix, dtype=float)
    noise = np.asarray(noise, dtype=float)
    if (matrix.ndim != 3 or noise.ndim != 1
            or matrix.shape[0] != noise.shape[0] or not matrix.shape[2]
            or np.isnan(matrix).any() or np.isposinf(matrix).any()
            or not np.isfinite(noise).all()):
        raise ValueError("inconsistent mixture dimensions")
    return matrix, noise


def _fraction(value):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 < value < 1):
        raise ValueError("noise fraction must be strictly between zero and one")
    return float(value)


def fit(matrix, noise, noise_fraction, *, fit_bins=True, pseudocount=1.,
        max_iterations=100, tolerance=1e-8):
    """MAP EM under independent symmetric Dirichlet priors (alpha=2)."""
    matrix, noise = _matrix(matrix, noise)
    noise_fraction = _fraction(noise_fraction)
    _, k, b = matrix.shape
    if not k or not b or not (pseudocount > 0 and max_iterations >= 1 and tolerance > 0):
        raise ValueError("invalid joint fitting parameters")
    w, v = np.full(k, 1 / k), np.full(b, 1 / b)
    for i in range(1, max_iterations + 1):
        _, resp = log_mixture(matrix, noise, w, v, noise_fraction)
        counts = resp.sum(axis=(0, 2)) + pseudocount
        next_w = counts / counts.sum()
        next_v = v
        if fit_bins:
            counts = resp.sum(axis=(0, 1)) + pseudocount
            next_v = counts / counts.sum()
        delta = max(np.max(np.abs(next_w - w)), np.max(np.abs(next_v - v)))
        w, v = next_w, next_v
        if delta <= tolerance:
            return w, v, i, True
    return w, v, max_iterations, False


def crossfit(matrix, noise, noise_fraction):
    """Two-fold held-out NLL upper bounds for uniform, abundance-only and joint fits."""
    matrix, noise = _matrix(matrix, noise)
    noise_fraction = _fraction(noise_fraction)
    n, k, b = matrix.shape
    counts = {"pairs": n, "components": k, "bins": b}
    if n < FOLDS:
        return {**counts, "status": "insufficient_pairs", "folds": [],
                **dict.fromkeys(VALUES)}
    if not k:
        value = float(-noise.mean())
        return {**counts, "status": "measured", "folds": [],
                **dict.fromkeys(VALUES, value)}
    w, v = np.full(k, 1 / k), np.full(b, 1 / b)
    base, _ = log_mixture(matrix, noise, w, v, noise_fraction)
    total_abundance = total_joint = 0.
    folds = []
    for i in range(FOLDS):
        heldout = np.arange(n) % FOLDS == i
        train = ~heldout
        info = {"train_pairs": int(train.sum()), "heldout_pairs": int(heldout.sum())}
        for use_bins, label in ((False, "abundance_only"), (True, "joint")):
            fw, fv, iterations, converged = fit(
                matrix[train], noise[train], noise_fraction, fit_bins=use_bins)
            logs, _ = log_mixture(matrix[heldout], noise[heldout], fw, fv, noise_fraction)
            loss = max(0., float(-logs.sum()))
            info[label] = {"iterations": iterations, "converged": bool(converged),
                           "heldout_nll_upper_bound": loss / int(heldout.sum()),
                           "contig_weights": [float(x) for x in fw],
                           "bin_weights": [float(x) for x in fv]}
            if use_bins:
                total_joint += loss
            else:
                total_abundance += loss
        folds.append(info)
    return {**counts, "status": "measured", "folds": folds,
            "uniform_nll_upper_bound": max(0., float(-base.mean())),
            "abundance_only_heldout_nll_upper_bound": total_abundance / n,
            "joint_heldout_nll_upper_bound": total_joint / n}


def _report(cfg, bins, status, counts, values, folds):
    return {"schema": SCHEMA, "policy": POLICY, "qualification_claim": False,
            "config": asdict(cfg), "insert_bins": [list(b) for b in bins],
            "status": status, "counts": counts,
            "values": {name: values.get(name) for name in VALUES},
            "folds": folds}


def evaluate(contigs, pairs, cfg=None):
    """Score one assembly against one original-pair sample under the stated model."""
    cfg = cfg or Config()
    if not isinstance(cfg, Config):
        raise ValueError("invalid read metric configuration")
    pairs = list(pairs)
    if len(pairs) > cfg.max_pairs:
        raise ValueError("pair budget exceeded")
    bins = insert_bins(cfg)
    seqs = _assembly_sequences(contigs, cfg)
    counts = {"pairs": len(pairs), "components": len(seqs), "bins": len(bins),
              "folds": 0}
    if len(seqs) > MAX_CONTIGS:
        return _report(cfg, bins, "budget_exceeded", counts, {}, [])
    try:
        matrix, noise = component_matrix(seqs, pairs, cfg, bins)
    except CandidateBudgetExceeded:
        return _report(cfg, bins, "budget_exceeded", counts, {}, [])
    result = crossfit(matrix, noise, cfg.noise)
    counts = {name: result[name] for name in COUNTS if name in result}
    counts["folds"] = len(result["folds"])
    return _report(cfg, bins, result["status"], counts, result, result["folds"])


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, ValueError):
        return False


def _simplex(weights, size):
    return (isinstance(weights, list) and len(weights) == size
            and all(_number(x) and x >= 0 for x in weights)
            and math.isclose(math.fsum(weights), 1., rel_tol=1e-12, abs_tol=1e-12))


def validate(report):
    """Check schema, canonical configuration, count identities and missingness."""
    base = {"schema", "policy", "qualification_claim", "config", "insert_bins",
            "status", "counts", "values", "folds"}
    if (not isinstance(report, dict) or set(report) != base
            or (report.get("schema"), report.get("policy")) != (SCHEMA, POLICY)
            or report.get("qualification_claim") is not False):
        raise ValueError("invalid insert-crossfit report")
    if not isinstance(report["config"], dict):
        raise ValueError("invalid insert-crossfit configuration")
    try:
        cfg = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid insert-crossfit configuration") from error
    if (report["config"] != asdict(cfg)
            or any(type(report["config"][name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("insert-crossfit configuration is not canonical")
    bins = insert_bins(cfg)
    if (report["insert_bins"] != [list(b) for b in bins]
            or any(type(x) is not int
                   for pair in report["insert_bins"] for x in pair)):
        raise ValueError("insert-crossfit bins differ from the configuration")
    counts = report["counts"]
    if (not isinstance(counts, dict) or set(counts) != set(COUNTS)
            or any(type(counts[name]) is not int or counts[name] < 0
                   for name in COUNTS)):
        raise ValueError("invalid insert-crossfit count")
    n, k, b = counts["pairs"], counts["components"], counts["bins"]
    if (b != len(bins) or n > cfg.max_pairs
            or counts["folds"] not in (0, FOLDS)):
        raise ValueError("insert-crossfit count identity differs")
    values = report["values"]
    if not isinstance(values, dict) or set(values) != set(VALUES):
        raise ValueError("invalid insert-crossfit values")
    if any(value is not None and not (_number(value) and value >= 0)
           for value in values.values()):
        raise ValueError("invalid insert-crossfit value")
    status, folds = report["status"], report["folds"]
    if status not in STATUSES or not isinstance(folds, list):
        raise ValueError("invalid insert-crossfit status")
    if counts["folds"] != len(folds):
        raise ValueError("insert-crossfit fold count differs")
    if status != "budget_exceeded" and k > MAX_CONTIGS:
        raise ValueError("insert-crossfit contig count exceeds the budget")
    if status in ("insufficient_pairs", "budget_exceeded"):
        if any(value is not None for value in values.values()) or folds:
            raise ValueError("unavailable insert-crossfit report carries values")
        if status == "insufficient_pairs" and n >= FOLDS:
            raise ValueError("insert-crossfit status differs from the pair count")
        return
    if n < FOLDS or any(value is None for value in values.values()):
        raise ValueError("measured insert-crossfit report is incomplete")
    if not k:
        if folds or len(set(values.values())) != 1:
            raise ValueError("empty assembly is not the pure-noise value")
        return
    if len(folds) != FOLDS or counts["folds"] != FOLDS:
        raise ValueError("insert-crossfit fold count differs")
    if any(not isinstance(fold, dict) for fold in folds):
        raise ValueError("invalid insert-crossfit fold")
    expected = [sum(1 for i in range(n) if i % FOLDS == fold)
                for fold in range(FOLDS)]
    if [fold.get("heldout_pairs") for fold in folds] != expected:
        raise ValueError("insert-crossfit fold coverage differs")
    for fold in folds:
        if set(fold) != {"train_pairs", "heldout_pairs", "abundance_only", "joint"}:
            raise ValueError("invalid insert-crossfit fold")
        if (type(fold["train_pairs"]) is not int or fold["train_pairs"] < 0
                or type(fold["heldout_pairs"]) is not int
                or fold["heldout_pairs"] < 1):
            raise ValueError("invalid insert-crossfit fold count")
        if fold["train_pairs"] + fold["heldout_pairs"] != n:
            raise ValueError("insert-crossfit fold denominator differs")
        for label in ("abundance_only", "joint"):
            info = fold[label]
            if (not isinstance(info, dict)
                    or set(info) != {"iterations", "converged",
                                     "heldout_nll_upper_bound",
                                     "contig_weights", "bin_weights"}):
                raise ValueError("invalid insert-crossfit fit")
            if (type(info["iterations"]) is not int
                    or not 1 <= info["iterations"] <= 100
                    or type(info["converged"]) is not bool
                    or (info["converged"] and info["iterations"] > 100)
                    or not (_number(info["heldout_nll_upper_bound"])
                            and info["heldout_nll_upper_bound"] >= 0)
                    or not _simplex(info["contig_weights"], k)
                    or not _simplex(info["bin_weights"], b)):
                raise ValueError("invalid insert-crossfit fit")
            if label == "abundance_only" and any(
                    x != 1 / b for x in info["bin_weights"]):
                raise ValueError("abundance-only arm fitted the insert bins")
    for label, name in (("abundance_only", "abundance_only_heldout_nll_upper_bound"),
                        ("joint", "joint_heldout_nll_upper_bound")):
        total = math.fsum(fold[label]["heldout_nll_upper_bound"]
                          * fold["heldout_pairs"] for fold in folds) / n
        if not math.isclose(values[name], total, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("insert-crossfit value identity differs")


def describe():
    """Self-contained value, count and status contract for this analysis."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "config": asdict(Config()),
        "values": {
            "uniform_nll_upper_bound": {
                "unit": "nats per sampled original pair", "direction": "lower",
                "denominator": "all sampled original pairs",
                "definition": "mean NLL of the mixture with uniform contig and "
                              "bin weights and the fixed noise fraction; with no "
                              "component it is the pure-noise value",
            },
            "abundance_only_heldout_nll_upper_bound": {
                "unit": "nats per sampled original pair", "direction": "lower",
                "denominator": "all sampled original pairs",
                "definition": "cross-fitted held-out mean NLL with contig weights "
                              "fitted on the other fold and bin weights fixed uniform",
            },
            "joint_heldout_nll_upper_bound": {
                "unit": "nats per sampled original pair", "direction": "lower",
                "denominator": "all sampled original pairs",
                "definition": "cross-fitted held-out mean NLL with both contig and "
                              "bin weights fitted on the other fold",
            },
        },
        "counts": {
            "pairs": "sampled original pairs in the shared bottom-k sample",
            "components": "distinct non-empty canonical contig sequences",
            "bins": "fixed near-equal insert-range bins",
            "folds": "completed cross-fit folds (zero unless measured with a component)",
        },
        "status": {
            "measured": "calculation completed; every value is a finite number",
            "insufficient_pairs": "fewer than two sampled pairs; every value None",
            "budget_exceeded": "cell or seeded-candidate budget refused; every value None",
        },
        "limitations": list(LIMITATIONS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assembly", "reads1", "reads2"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--max-pairs", type=int, default=500)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs)
    pairs, total = original_pair_sample(args.reads1, args.reads2, cfg.max_pairs)
    result = evaluate(bounded_fasta(args.assembly, cfg.max_assembly_bases), pairs, cfg)
    validate(result)
    print(json.dumps({**result, "original_pairs": total}, sort_keys=True,
                     allow_nan=False))


if __name__ == "__main__":
    main()
