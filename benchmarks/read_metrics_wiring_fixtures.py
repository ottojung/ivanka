"""Immutable read-metric fixtures shared by the stage-policy v2 wiring tests.

The continuity, k-mer, likelihood, paired-consistency and abundance-likelihood
wiring modules build byte-identical genomes, pair sets and configs (seed
20261208 for the first two, 20261209 for the last three) in ``setUp``, and
every test method of a module recomputed the same deterministic oracle
report.  The oracle is pure, so the report is computed once per seed for the
whole test process and handed out as a copy; callers may keep treating their
fixture as private mutable state.  The same treatment covers the other pure
per-seed evaluations that dominated those ``setUp`` methods (the exact
likelihood and the abundance MLE); cheap evaluations stay recomputed.
"""
from copy import deepcopy
from functools import cache
import random

from benchmarks.assembler_bench import abundance_likelihood as _mle
from benchmarks.read_metrics_abundance_mle import evaluate as _abundance_evaluate
from benchmarks.read_metrics_exact_factorized import evaluate as _exact_evaluate
from benchmarks.read_metrics_oracle import Config, evaluate, rc

QUAL = "I"


@cache
def _oracle_case(seed):
    rng = random.Random(seed)
    genome = "".join(rng.choice("ACGT") for _ in range(80))
    cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                 insert_max=16, max_pairs=200)
    pairs = tuple(
        ((genome[i:i + 10], QUAL * 10),
         (rc(genome[i + 6:i + 16]), QUAL * 10))
        for i in range(len(genome) - 15)
    )
    return genome, cfg, pairs, evaluate([genome], pairs, cfg)


def oracle_case(seed):
    """Return ``(genome, cfg, pairs, oracle report)`` for one fixed seed."""
    genome, cfg, pairs, report = _oracle_case(seed)
    return genome, cfg, list(pairs), deepcopy(report)


@cache
def _exact_case(seed):
    genome, cfg, pairs, _report = _oracle_case(seed)
    return _exact_evaluate([genome], list(pairs), cfg)


def exact_report(seed):
    """Return a copy of the pure exact-likelihood report for one fixed seed."""
    return deepcopy(_exact_case(seed))


@cache
def _abundance_case(seed):
    genome, cfg, pairs, report = _oracle_case(seed)
    kw = dict(cell_budget=_mle.CELL_BUDGET,
              max_matrix_entries=_mle.MATRIX_LIMIT, folds=_mle.FOLDS,
              max_iterations=_mle.MAX_ITERATIONS,
              tolerance=_mle.TOLERANCE)
    fitted = _abundance_evaluate([genome], list(pairs), cfg, **kw)
    return genome, cfg, pairs, report, fitted, kw


def abundance_case(seed):
    """Return ``(genome, cfg, pairs, oracle, abundance report, kw)`` per seed."""
    genome, cfg, pairs, report, fitted, kw = _abundance_case(seed)
    return (genome, cfg, list(pairs), deepcopy(report),
            deepcopy(fitted), dict(kw))
