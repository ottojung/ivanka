"""Bounded synthetic-only ground-truth calibration of the likelihood metrics.

Known truth is used only to construct assembly controls, never passed as
evaluation metadata.  The exact fixed-prior and abundance likelihoods are
scored on the generating sequences and on deterministic damages of them, so
their ordering can be checked against truth instead of only against
hand-written fixtures.  This complements the support-metric calibration,
which covers the k-mer, continuity and paired-consistency families.

Values are read through the publication boundary, so every retained number is
a mean pair negative log likelihood (NLL, nats per pair, lower is better) with
missing evidence kept as ``None``.  No sequences, paths, read names or
individual placements are printed.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import random

from benchmarks import read_metrics_abundance_mle as abundance
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_stage_policy as stage
from benchmarks import read_metrics_support_calibration as support
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample,
)

LIMITATIONS = (
    "bounded deterministic sample; controls are homologous damages of the "
    "generating sequences, not independent assemblies; the likelihoods "
    "measure read support under a documented generative model, not base "
    "correctness; the fixed-prior and abundance models differ by construction; "
    "no composite score and no qualification claim")

# Only aggregate key subsets are retained in the evidence.  Every retained
# value is already an aggregate over the sample.
CONFIG_KEYS = (
    "k", "min_q", "min_pairs", "insert_min", "insert_max", "max_pairs",
    "max_assembly_bases", "adapter_trim_min",
)


def controls(truth):
    """Named assembly controls derived only from the generating sequences.

    The support calibration supplies the shared controls.  One extra random
    contig is appended here because the Founder text explicitly asks that an
    arbitrary extra contig not be rewarded: whether it lowers the uniform
    value for this sample is recorded as an observation (it can, when the
    reads came from that contig), and its effect on the fitted and exact
    values is recorded alongside.
    """
    truth = list(truth)
    out = dict(support.controls(truth))
    rng = random.Random(161803)
    length = max(1, len(truth[0])) if truth else 1
    extra = "".join(rng.choice("ACGT") for _ in range(length))
    out["extra_random_contig"] = truth + [extra]
    return out


def measure(seqs, reads, cfg):
    """Aggregate NLL values for one assembly control at the public boundary.

    The exact family is the fixed-prior pair marginal with the seeded
    comparison disabled so no upper bound is mistaken for a measurement.
    The abundance family reports the certified in-sample fit, the same-model
    uniform value and, when at least two pairs allow it, the held-out
    cross-fitted value.  Missing values stay ``None``.
    """
    exact_report = stage._v2_likelihood_report(
        exact.evaluate(seqs, reads, cfg, compare_seeded=False))
    raw_abundance = abundance.evaluate(seqs, reads, cfg)
    abundance_report = stage._v2_abundance_likelihood_report(raw_abundance)
    fitted, held, uniform = stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS
    return {
        "exact": {
            "status": exact_report["status"],
            "pairs": exact_report["counts"]["pairs"],
            "mean_pair_nll": exact_report["values"]["exact_mean_pair_nll"],
        },
        "abundance": {
            "status": abundance_report["status"],
            "pairs": abundance_report["counts"]["pairs"],
            "components": raw_abundance["components"],
            "fitted_mean_pair_nll": abundance_report["values"][fitted],
            "cross_fitted_mean_pair_nll": abundance_report["values"][held],
            "uniform_mean_pair_nll": abundance_report["values"][uniform],
        },
    }


def _equal(left, right):
    """True/False only when both sides are present; None marks unavailable."""
    if left is None or right is None:
        return None
    return left == right


def _at_least(left, right):
    """True/False only when both sides are numbers; None marks unavailable."""
    if left is None or right is None:
        return None
    return left >= right


def _at_most(left, right, tolerance=0.0):
    if left is None or right is None:
        return None
    return left <= right + tolerance


def _all(results):
    """False dominates, then unavailable, then True."""
    if any(result is False for result in results):
        return False
    if any(result is None for result in results):
        return None
    return True


def _exact_nll(row):
    return row["exact"]["mean_pair_nll"]


def _abundance(row, key):
    return row["abundance"][key]


def _same(name, rows):
    """Every aggregate NLL and the component count are equal."""
    truth, control = rows["truth"], rows[name]
    return _all([
        _equal(truth["exact"]["status"], control["exact"]["status"]),
        _equal(_exact_nll(truth), _exact_nll(control)),
        _equal(truth["abundance"]["status"], control["abundance"]["status"]),
        _equal(_abundance(truth, "fitted_mean_pair_nll"),
               _abundance(control, "fitted_mean_pair_nll")),
        _equal(_abundance(truth, "uniform_mean_pair_nll"),
               _abundance(control, "uniform_mean_pair_nll")),
        _equal(_abundance(truth, "cross_fitted_mean_pair_nll"),
               _abundance(control, "cross_fitted_mean_pair_nll")),
        _equal(truth["abundance"]["components"],
               control["abundance"]["components"]),
        _equal(truth["exact"]["pairs"], control["exact"]["pairs"]),
        _equal(truth["abundance"]["pairs"], control["abundance"]["pairs"]),
    ])


def _invariants(rows):
    """Guaranteed truth-derived relations; None means unavailable.

    Reverse-complement and exact-duplicate controls are equalities because
    the evaluators canonicalise contig orientation and collapse exact
    duplicates.  The fitted NLL is at most the uniform NLL of the same model
    (within the same 1e-8 tolerance the publication boundary allows) because
    the uniform weights are one feasible point of the fit.
    """
    return {
        "reverse_complement_exact": _same("reverse_complement", rows),
        "duplicate_rc_exact": _same("duplicate_rc", rows),
        "fitted_not_worse_than_uniform": _all([
            _at_most(_abundance(row, "fitted_mean_pair_nll"),
                     _abundance(row, "uniform_mean_pair_nll"), 1e-8)
            for row in rows.values()]),
    }


def _observed(rows):
    """Directional relations recorded, not guaranteed, for this case.

    A deletion or substitution usually looks worse than truth, fragmentation
    usually raises the held-out NLL, dropping a variant usually cannot help,
    and an unrelated extra contig usually cannot help.  They are not theorems:
    a shorter or split assembly can occasionally score better on a finite
    sample - and an extra contig that the reads actually came from *will*
    improve the uniform value, because uniform weight also spreads over its
    own strong emission - so the report records the outcome with the raw
    values instead of treating a reversal as a failure.
    """
    truth = rows["truth"]
    observed = {
        "extra_contig_uniform_not_better": _at_least(
            _abundance(rows["extra_random_contig"], "uniform_mean_pair_nll"),
            _abundance(truth, "uniform_mean_pair_nll")),
        "deletion_exact_not_better": _at_least(
            _exact_nll(rows["deletion_10pct"]), _exact_nll(truth)),
        "deletion_fitted_not_better": _at_least(
            _abundance(rows["deletion_10pct"], "fitted_mean_pair_nll"),
            _abundance(truth, "fitted_mean_pair_nll")),
        "substitution_exact_not_better": _at_least(
            _exact_nll(rows["substitution_1pct"]), _exact_nll(truth)),
        "substitution_fitted_not_better": _at_least(
            _abundance(rows["substitution_1pct"], "fitted_mean_pair_nll"),
            _abundance(truth, "fitted_mean_pair_nll")),
        "fragmented_held_out_not_better": _at_least(
            _abundance(rows["fragmented"], "cross_fitted_mean_pair_nll"),
            _abundance(truth, "cross_fitted_mean_pair_nll")),
    }
    if "one_variant" in rows:
        observed["one_variant_exact_not_better"] = _at_least(
            _exact_nll(rows["one_variant"]), _exact_nll(truth))
        observed["one_variant_fitted_not_better"] = _at_least(
            _abundance(rows["one_variant"], "fitted_mean_pair_nll"),
            _abundance(truth, "fitted_mean_pair_nll"))
    return observed


def calibration(case, cfg):
    """One case: read the shared original-pair sample and score controls."""
    reads, total = original_pair_sample(case / "reads/R1.fastq.gz",
                                        case / "reads/R2.fastq.gz",
                                        cfg.max_pairs)
    truth = list(bounded_fasta(case / "hidden-truth/haplotypes.fasta",
                               cfg.max_assembly_bases))
    rows = {name: measure(seqs, reads, cfg)
            for name, seqs in controls(truth).items()}
    return {
        "case": case.name,
        "sampled_pairs": len(reads),
        "original_pairs": total,
        "config": {key: getattr(cfg, key) for key in CONFIG_KEYS},
        "controls": rows,
        "checks": _invariants(rows),
        "observed": _observed(rows),
        "limitations": LIMITATIONS,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, nargs="+")
    parser.add_argument("--max-pairs", type=int, default=20)
    args = parser.parse_args()
    cfg = replace(Config(), max_pairs=args.max_pairs)
    for case in args.case:
        print(json.dumps(calibration(case, cfg), sort_keys=True,
                         allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
