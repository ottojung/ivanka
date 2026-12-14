"""Original-pair sample-size sensitivity for the read metrics; not a gate.

The five reference-independent metrics are computed on one deterministic
bottom-k sample of at most ``Config.max_pairs`` original read pairs.  The
sample size is a policy choice: a smaller sample is cheaper but noisier, a
larger one costs more work.  This module chooses no sample size.  It re-runs
the unchanged evaluators on nested prefixes of one bottom-k sample and
reports, per value, the exact outcome at every requested size, so the choice
can be made from evidence instead of one arbitrary setting.

The evaluators, their schemas and their implementation digests are untouched:
only the diagnostic ``Config.max_pairs`` differs between rows, which is the
sample bound itself.  These reports are not proofs, carry no stage identity
and never enter the signed publication snapshot.  The production sample
policy, every gate, ranking and qualification policy are unchanged.
"""
import argparse
from dataclasses import asdict, replace
import json
import math

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_oracle as oracle
from benchmarks import read_metrics_paired_consistency as paired
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample,
)

SCHEMA = "read-metrics-sampling-sensitivity-v1"
POLICY = "sampling-sensitivity-diagnostic-v1"
SIZES = (100, 250, 500, 1000)
MAX_SIZES = 32
SUPPORT_FAMILIES = (
    ("oracle", oracle),
    ("kmer", kmer),
    ("continuity", continuity),
    ("paired", paired),
)
EXACT_FAMILY = "exact"
EXACT_VALUES = (
    "exact_mean_pair_nll",
    "seeded_mean_pair_nll_upper_bound",
    "mean_seed_truncation_gap",
)
EXACT_ROW_KEYS = {
    "schema", "config", "pairs", "components", "cell_budget",
    "charged_cells", "exact_status", "seeded_status",
    "exact_mean_pair_nll", "seeded_mean_pair_nll_upper_bound",
    "mean_seed_truncation_gap", "max_pair_seed_truncation_gap",
    "qualification_claim",
}
ORACLE_ROW_KEYS = {
    "schema", "config", "counts", "values",
    "seeded_likelihood_status", "likelihood_status",
}
ORACLE_COUNT_KEYS = {
    "pairs", "compatible_pairs", "adapter_trimmed_mates",
    "reliable_kmers", "assembly_kmers", "shared_kmers",
    "reliable_links", "assembly_kmers_observed_below_threshold",
    "tolerant_compatible_pairs", "tolerant_ambiguous_pairs",
}
ORACLE_VALUE_KEYS = {
    "read_kmer_recall", "read_kmer_precision",
    "read_supported_continuity_nt", "exact_paired_read_consistency",
    "paired_read_consistency", "paired_read_ambiguity",
    "oracle_mean_pair_nll", "seeded_mean_pair_nll_upper_bound",
}
ORACLE_FRACTION_KEYS = {
    "read_kmer_recall", "read_kmer_precision",
    "exact_paired_read_consistency", "paired_read_consistency",
    "paired_read_ambiguity",
}
ORACLE_NLL_KEYS = {
    "oracle_mean_pair_nll", "seeded_mean_pair_nll_upper_bound",
}
FAMILIES = tuple(name for name, _ in SUPPORT_FAMILIES) + (EXACT_FAMILY,)
LIMITATIONS = (
    "the ladder is analysis metadata, not a metric identity: one signed "
    "snapshot value per metric still comes from exactly one sample policy",
    "values at non-production sizes are not proofs and are never published, "
    "ranked or compared as arm scores",
    "the ladder is one nested deterministic bottom-k sample, not independent "
    "replicates: it shows sensitivity to the sample bound but claims no "
    "confidence interval or standard error",
    "the bottom-k sample is deterministic but finite; a stable value on this "
    "ladder does not prove the value is stable on another library",
    "the exact fixed-prior likelihood is bounded by its own cell allowance; a "
    "refusal at a larger size is missing evidence, never a worse zero",
    "the abundance mixture is a separate fitted model family and is not "
    "included here",
    "one shared fixture set cannot calibrate an absolute sample size for a "
    "library of different depth and insert sizes",
)


def _sizes(sizes, production, available):
    """Validate the requested ladder and clamp it to the available sample.

    The production sample size (``min(Config.max_pairs, original pairs)``) is
    always included so the current policy point is never missing from the
    evidence.  Requested sizes are clamped to the available sample because a
    smaller library cannot supply more pairs; the requested ladder is
    recorded in the report alongside the effective ladder that is evaluated.
    """
    if type(production) is not int or production < 1:
        raise ValueError("production sample size must be a positive integer")
    if type(available) is not int or available < 0:
        raise ValueError("available pair count must be a nonnegative integer")
    if not isinstance(sizes, (tuple, list)):
        raise ValueError("sizes must be a tuple or list")
    if not 1 <= len(sizes) <= MAX_SIZES:
        raise ValueError("sample-size count is outside the bounded range")
    if not all(type(value) is int and value >= 1 for value in sizes):
        raise ValueError("sample sizes must be positive integers")
    if any(left >= right for left, right in zip(sizes, sizes[1:])):
        raise ValueError("sample sizes must be strictly increasing")
    effective = sorted({min(value, available) for value in sizes}
                       | {min(production, available)})
    if len(effective) > MAX_SIZES:
        raise ValueError("sample-size count is outside the bounded range")
    return tuple(effective)


def _row_values(name, report):
    if name == EXACT_FAMILY:
        return {key: report.get(key) for key in EXACT_VALUES}
    return report["values"]


def _summary(rows, production):
    """Per-value outcome sets, stability flags and consecutive changes.

    ``rows`` maps an integer sample size to its already flattened value
    mapping, so a family's own value names stay distinct from another's.
    """
    names = set()
    for values in rows.values():
        names.update(values)
    out = {}
    for name in sorted(names):
        by_size = {
            str(size): rows[size].get(name) for size in sorted(rows)
        }
        available = [item for item in by_size.values() if item is not None]
        distinct = sorted(set(available))
        ordered = sorted(rows)
        changes = [
            {
                "from": left,
                "to": right,
                "from_value": by_size[str(left)],
                "to_value": by_size[str(right)],
            }
            for left, right in zip(ordered, ordered[1:])
            if by_size[str(left)] != by_size[str(right)]
        ]
        out[name] = {
            "by_size": by_size,
            "distinct": distinct,
            "measured": bool(distinct),
            "stable": len(distinct) <= 1,
            "sample_size_dependent": len(distinct) > 1,
            "production_size": production,
            "production_value": by_size[str(production)],
            "missing_sizes": [size for size in ordered
                              if by_size[str(size)] is None],
            "changes": changes,
        }
    return out


def _family_summary(families):
    """Summarize every family from its own rows, never mixing value names."""
    out = {}
    for name, rows in families.items():
        flattened = {int(size): _row_values(name, row)
                     for size, row in rows.items()}
        out[name] = _summary(flattened, max(flattened))
    return out


def evaluate(contigs, ranked_pairs, original_pair_count, cfg=Config(),
             sizes=SIZES, cell_budget=exact.DEFAULT_CELL_BUDGET):
    """Score every family at each sample size on one nested bottom-k sample.

    ``ranked_pairs`` is the complete bottom-k sample in rank order, exactly
    as ``original_pair_sample`` returns it: shorter samples are its prefixes.
    ``original_pair_count`` is the number of pairs in the source before
    sampling.  The production sample size is always evaluated.  Missing is
    never zero: an unavailable value stays ``None`` at every size.
    """
    if type(cell_budget) is not int or cell_budget < 0:
        raise ValueError("invalid exact likelihood cell budget")
    ranked_pairs = list(ranked_pairs)
    contigs = list(contigs)
    if type(original_pair_count) is not int or original_pair_count < 0:
        raise ValueError("invalid original pair count")
    if len(ranked_pairs) > original_pair_count:
        raise ValueError("ranked sample exceeds the original pair count")
    if len(ranked_pairs) != min(cfg.max_pairs, original_pair_count):
        raise ValueError(
            "ranked pairs are not the complete bottom-k sample for the config")
    ladder = _sizes(sizes, cfg.max_pairs, len(ranked_pairs))
    production = min(cfg.max_pairs, original_pair_count)
    families = {name: {} for name in FAMILIES}
    for size in ladder:
        sampled = ranked_pairs[:size]
        row_cfg = replace(cfg, max_pairs=max(1, size))
        for name, module in SUPPORT_FAMILIES:
            report = module.evaluate(contigs, sampled, row_cfg)
            if name != "oracle":
                module.validate(report)
            families[name][str(size)] = report
        families[EXACT_FAMILY][str(size)] = exact.evaluate(
            contigs, sampled, row_cfg, cell_budget=cell_budget)
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "requested_sizes": list(sizes),
        "sizes": list(ladder),
        "production_size": production,
        "available_pairs": len(ranked_pairs),
        "original_pair_count": original_pair_count,
        "families": families,
        "summary": _family_summary(families),
        "limitations": list(LIMITATIONS),
    }


def _check_exact_row(row, size, cfg):
    """Shape-check one exact row; the evaluator has no public validator.

    The row must carry the evaluator's complete field set with internally
    consistent statuses, values, gaps and cell accounting.  This is a
    structural check only: it does not recompute any likelihood.
    """
    if not isinstance(row, dict) or set(row) != EXACT_ROW_KEYS:
        raise ValueError("invalid exact likelihood row")
    if row.get("schema") != exact.SCHEMA:
        raise ValueError("invalid exact likelihood row")
    if row.get("config") != asdict(replace(cfg, max_pairs=max(1, size))):
        raise ValueError("exact likelihood row configuration differs")
    if type(row.get("pairs")) is not int or row["pairs"] != size:
        raise ValueError("exact likelihood row denominator differs")
    for key in ("components", "cell_budget", "charged_cells"):
        if type(row.get(key)) is not int or row[key] < 0:
            raise ValueError("invalid exact likelihood accounting")
    status = row.get("exact_status")
    if status not in ("measured", "budget_exceeded", "no_reads"):
        raise ValueError("invalid exact likelihood status")
    seeded = row.get("seeded_status")
    if seeded not in ("measured", "budget_exceeded", "no_reads",
                      "not_requested"):
        raise ValueError("invalid seeded likelihood status")
    for key in EXACT_VALUES + ("max_pair_seed_truncation_gap",):
        value = row.get(key)
        if value is not None and (type(value) not in (float, int)
                                 or not math.isfinite(value) or value < 0):
            raise ValueError("invalid exact likelihood value")
    exact_value = row["exact_mean_pair_nll"]
    seeded_value = row["seeded_mean_pair_nll_upper_bound"]
    gap = row["mean_seed_truncation_gap"]
    max_gap = row["max_pair_seed_truncation_gap"]
    both_measured = status == "measured" and seeded == "measured"
    if size == 0:
        if (status != "no_reads" or seeded != "no_reads"
                or exact_value is not None or seeded_value is not None
                or gap is not None or max_gap is not None):
            raise ValueError("empty exact likelihood row is not missing")
    else:
        # evaluate() is always called with the seeded comparison requested,
        # so a nonempty row is measured or budget-refused, never no_reads
        # or not_requested.
        if status not in ("measured", "budget_exceeded"):
            raise ValueError("exact likelihood row status differs")
        if seeded not in ("measured", "budget_exceeded"):
            raise ValueError("seeded likelihood row status differs")
        if (status == "measured") != (exact_value is not None):
            raise ValueError("exact likelihood value differs from status")
        if (seeded == "measured") != (seeded_value is not None):
            raise ValueError("seeded likelihood value differs from status")
        if both_measured:
            if gap is None or max_gap is None:
                raise ValueError("measured likelihoods lack truncation gap")
            if seeded_value < exact_value - 1e-8:
                raise ValueError("seeded bound is below the exact marginal")
            if gap > max_gap + 1e-9 + 1e-9 * max_gap:
                raise ValueError("max truncation gap below its mean")
        elif gap is not None or max_gap is not None:
            raise ValueError("truncation gap requires both measured values")
        if status == "measured" and row["charged_cells"] > row["cell_budget"]:
            raise ValueError("measured exact row exceeds its cell budget")
        if status == "budget_exceeded" and (
                row["charged_cells"] <= row["cell_budget"]):
            raise ValueError("budget refusal did not exceed its cell budget")
    if row.get("qualification_claim") is not False:
        raise ValueError("exact likelihood row claims qualification")


def _check_oracle_row(row, size, cfg):
    """Shape-check one frozen v1 oracle row; it has no public validator."""
    if not isinstance(row, dict) or set(row) != ORACLE_ROW_KEYS:
        raise ValueError("invalid oracle row")
    if row.get("schema") != "read-metrics-oracle-v1":
        raise ValueError("invalid oracle row")
    if row.get("config") != asdict(replace(cfg, max_pairs=max(1, size))):
        raise ValueError("oracle row configuration differs")
    counts, values = row.get("counts"), row.get("values")
    if (not isinstance(counts, dict) or set(counts) != ORACLE_COUNT_KEYS
            or not isinstance(values, dict)
            or set(values) != ORACLE_VALUE_KEYS):
        raise ValueError("invalid oracle row")
    if type(counts["pairs"]) is not int or counts["pairs"] != size:
        raise ValueError("oracle row denominator differs")
    for key, value in counts.items():
        if key == "pairs":
            continue
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("invalid oracle count")
    for key in ("seeded_likelihood_status", "likelihood_status"):
        if row.get(key) not in ("measured", "budget_exceeded", "no_reads"):
            raise ValueError("invalid oracle likelihood status")
        if (row[key] == "no_reads") != (size == 0):
            raise ValueError("oracle likelihood status differs from sample")
    for key, value in values.items():
        if value is None:
            continue
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError("invalid oracle value")
        if key in ORACLE_FRACTION_KEYS and not 0 <= value <= 1:
            raise ValueError("invalid oracle fraction")
        if key in ORACLE_NLL_KEYS and value < 0:
            raise ValueError("invalid oracle likelihood value")
        if key == "read_supported_continuity_nt" and value < 0:
            raise ValueError("invalid oracle continuity value")
    # Status must agree with the values it gates, and the shared-k-mer
    # denominator identities the evaluator builds must hold.
    likelihood = row["likelihood_status"]
    seeded_status = row["seeded_likelihood_status"]
    if size == 0:
        if (values["oracle_mean_pair_nll"] is not None
                or values["seeded_mean_pair_nll_upper_bound"] is not None
                or counts["tolerant_compatible_pairs"] is None
                or counts["tolerant_ambiguous_pairs"] is None):
            raise ValueError("empty oracle row is not missing")
    else:
        if (likelihood == "measured") != (
                values["oracle_mean_pair_nll"] is not None):
            raise ValueError("oracle likelihood value differs from status")
        if (seeded_status == "measured") != (
                values["seeded_mean_pair_nll_upper_bound"] is not None):
            raise ValueError("oracle seeded value differs from status")
        if ((seeded_status == "budget_exceeded")
                != (counts["tolerant_compatible_pairs"] is None)
                or (seeded_status == "budget_exceeded")
                != (counts["tolerant_ambiguous_pairs"] is None)):
            raise ValueError("oracle tolerant counts differ from status")
    if (counts["shared_kmers"] > counts["reliable_kmers"]
            or counts["shared_kmers"] > counts["assembly_kmers"]
            or counts["compatible_pairs"] > counts["pairs"]
            or counts["assembly_kmers_observed_below_threshold"]
            > counts["assembly_kmers"]):
        raise ValueError("oracle count identity differs")
    if counts["tolerant_compatible_pairs"] is not None and (
            counts["tolerant_compatible_pairs"] > counts["pairs"]
            or counts["tolerant_ambiguous_pairs"]
            > counts["tolerant_compatible_pairs"]):
        raise ValueError("oracle tolerant count identity differs")
    # The fractions are exact ratios of the counts above; the continuity
    # average and the likelihoods cannot be re-derived from counts and are
    # range-checked only.
    def ratio(numerator, denominator):
        return numerator / denominator if denominator else None

    expected_fractions = {
        "read_kmer_recall": ratio(counts["shared_kmers"],
                                  counts["reliable_kmers"]),
        "read_kmer_precision": (
            counts["shared_kmers"] / counts["assembly_kmers"]
            if counts["assembly_kmers"] and counts["reliable_kmers"]
            else None),
        "exact_paired_read_consistency": ratio(counts["compatible_pairs"],
                                               counts["pairs"]),
        "paired_read_consistency": (
            counts["tolerant_compatible_pairs"] / counts["pairs"]
            if counts["pairs"]
            and counts["tolerant_compatible_pairs"] is not None else None),
        "paired_read_ambiguity": (
            counts["tolerant_ambiguous_pairs"] / counts["pairs"]
            if counts["pairs"]
            and counts["tolerant_ambiguous_pairs"] is not None else None),
    }
    for key, expected in expected_fractions.items():
        if values[key] != expected:
            raise ValueError("oracle fraction differs from its counts")


def validate(report):
    """Recheck schema, ladder, every row and the recomputed summary."""
    base = {"schema", "policy", "qualification_claim", "config",
            "requested_sizes", "sizes", "production_size",
            "available_pairs", "original_pair_count", "families",
            "summary", "limitations"}
    if (not isinstance(report, dict) or set(report) not in (
            base, base | {"sampling"})
            or report.get("qualification_claim") is not False
            or report.get("schema") != SCHEMA or report.get("policy") != POLICY
            or not isinstance(report.get("config"), dict)
            or not isinstance(report.get("families"), dict)
            or not isinstance(report.get("summary"), dict)
            or report.get("limitations") != list(LIMITATIONS)):
        raise ValueError("invalid sampling-sensitivity report")
    try:
        cfg = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid sampling-sensitivity configuration") from error
    if report["config"] != asdict(cfg):
        raise ValueError("sampling-sensitivity configuration is not canonical")
    available = report["available_pairs"]
    total = report["original_pair_count"]
    if (type(available) is not int or type(total) is not int
            or available < min(1, total) or available > total
            or available != min(cfg.max_pairs, total)):
        raise ValueError("invalid sampling-sensitivity sample counts")
    sizes = report["sizes"]
    requested = report["requested_sizes"]
    if (not isinstance(requested, list) or not requested
            or any(type(size) is not int or size < 1 for size in requested)
            or any(left >= right for left, right
                   in zip(requested, requested[1:]))):
        raise ValueError("invalid sampling-sensitivity requested ladder")
    try:
        effective = _sizes(requested, cfg.max_pairs, available)
    except ValueError as error:
        raise ValueError("invalid sampling-sensitivity requested ladder") from error
    if (not isinstance(sizes, list) or not sizes
            or sizes != sorted(set(sizes))
            or any(type(size) is not int or not 0 <= size <= available
                   for size in sizes)
            or sizes[-1] != available
            or tuple(sizes) != effective
            or type(report["production_size"]) is not int
            or report["production_size"] != available):
        raise ValueError("invalid sampling-sensitivity ladder")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] != total):
            raise ValueError("invalid sampling-sensitivity sampling record")
    if set(report["families"]) != set(FAMILIES):
        raise ValueError("invalid sampling-sensitivity families")
    if set(report["summary"]) != set(FAMILIES):
        raise ValueError("invalid sampling-sensitivity summaries")
    molecule_identities = {size: set() for size in sizes}
    trim_identities = {size: set() for size in sizes}
    assembly_identities = {size: set() for size in sizes}
    for name, module in SUPPORT_FAMILIES:
        rows = report["families"][name]
        if not isinstance(rows, dict) or set(rows) != {
                str(size) for size in sizes}:
            raise ValueError("invalid sampling-sensitivity family rows")
        revisions = set()
        for size in sizes:
            row = rows[str(size)]
            if name == "oracle":
                _check_oracle_row(row, size, cfg)
            else:
                module.validate(row)
            revisions.add((row.get("schema"), row.get("policy")))
            expected = asdict(replace(cfg, max_pairs=max(1, size)))
            if row.get("config") != expected:
                raise ValueError("sampling-sensitivity row configuration differs")
            if row["counts"]["pairs"] != size:
                raise ValueError("sampling-sensitivity row denominator differs")
            # Every family at one size must score the identical nested
            # prefix: same sampled pairs, same distinct molecules and
            # adapter trims (sample-only counts), and the same distinct
            # assembly k-mer denominator.  A family swapped in from a
            # different sample with the same configuration and pair count
            # is refused here, not only by its own evaluator.
            trim_identities[size].add(row["counts"]["adapter_trimmed_mates"])
            if "assembly_kmers" in row["counts"]:
                assembly_identities[size].add(row["counts"]["assembly_kmers"])
            if "distinct_molecules" in row["counts"]:
                molecule_identities[size].add((
                    row["counts"]["pairs"],
                    row["counts"]["distinct_molecules"],
                    row["counts"]["duplicate_pairs"],
                    row["counts"]["adapter_trimmed_mates"],
                ))
        if len(revisions) != 1:
            raise ValueError("sampling-sensitivity rows mix report revisions")
        if (report["summary"].get(name)
                != _family_summary({name: rows})[name]):
            raise ValueError("sampling-sensitivity summary differs from rows")
    for size in sizes:
        if (len(molecule_identities[size]) != 1
                or len(trim_identities[size]) != 1
                or len(assembly_identities[size]) != 1):
            raise ValueError(
                "sampling-sensitivity families use different samples")
    # Nested prefixes grow monotonically: distinct molecules and adapter
    # trims never fall as the sample size rises.
    for field in ("distinct_molecules", "adapter_trimmed_mates"):
        series = [report["families"]["kmer"][str(size)]["counts"][field]
                  for size in sizes]
        if any(right < left for left, right in zip(series, series[1:])):
            raise ValueError("sampling-sensitivity prefixes are not nested")
    rows = report["families"][EXACT_FAMILY]
    if not isinstance(rows, dict) or set(rows) != {str(size) for size in sizes}:
        raise ValueError("invalid exact likelihood rows")
    for size in sizes:
        _check_exact_row(rows[str(size)], size, cfg)
    if (report["summary"].get(EXACT_FAMILY)
            != _family_summary({EXACT_FAMILY: rows})[EXACT_FAMILY]):
        raise ValueError("sampling-sensitivity summary differs from rows")
    return report


def describe_sampling_sensitivity_policy():
    """Document the sample-size sensitivity semantics."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "sample": (
            "one deterministic bottom-k original-pair sample; the rows are "
            "nested prefixes, so every smaller row is a subset of the "
            "production row"),
        "families": {
            "oracle": "frozen v1 seeded likelihood upper bound and v1 values",
            "kmer": "version 3 k-mer support",
            "continuity": "version 3 continuity support",
            "paired": "version 2 paired consistency (the production default)",
            "exact": (
                "exact fixed-prior pair marginal with the seeded upper "
                "bound and the truncation gap; the abundance mixture is a "
                "separate fitted model and is not included"),
        },
        "ladder": {
            "default": list(SIZES),
            "maximum": MAX_SIZES,
            "production_always_evaluated": True,
            "requested_recorded": True,
            "clamped_to_available_pairs": True,
        },
        "summary": (
            "per value: every size outcome, the sorted distinct available "
            "outcomes, measured (at least one available outcome), stable "
            "(at most one distinct outcome), sample_size_dependent (more "
            "than one), the production outcome, the missing sizes and each "
            "consecutive change"),
        "missingness": (
            "None is unavailable, never zero; an unavailable outcome is "
            "excluded from the distinct set, and a measured zero is kept"),
        "publication": (
            "diagnostic only: reports are not proofs, have no stage "
            "identity and never enter the signed snapshot"),
        "limitations": list(LIMITATIONS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assembly", "reads1", "reads2"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument(
        "--sizes", default=",".join(str(value) for value in SIZES),
        help="comma-separated strictly increasing original-pair sample sizes")
    parser.add_argument("--cell-budget", type=int,
                        default=exact.DEFAULT_CELL_BUDGET)
    defaults = Config()
    for name, value in asdict(defaults).items():
        parser.add_argument(
            "--" + name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    assembly, reads1, reads2 = (
        args.pop(key) for key in ("assembly", "reads1", "reads2"))
    sizes = tuple(int(item) for item in args.pop("sizes").split(","))
    cell_budget = args.pop("cell_budget")
    cfg = Config(**args)
    pairs, total = original_pair_sample(reads1, reads2, cfg.max_pairs)
    report = evaluate(
        bounded_fasta(assembly, cfg.max_assembly_bases), pairs, total, cfg,
        sizes, cell_budget)
    report["sampling"] = {"method": "bottom-k", "original_pair_count": total}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
