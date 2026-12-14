"""Original-pair sample-size sensitivity for the abundance likelihood; not a gate.

The abundance mixture is the fitted member of the likelihood family: it
weights every distinct contig and scores the sampled pairs under the
documented generative model.  Like the support metrics it is computed on one
deterministic bottom-k sample of at most ``Config.max_pairs`` original read
pairs, so its values depend on the sample bound.  The support families have a
sample-size sensitivity report; the abundance mixture was explicitly excluded
there because the cross-fitted fold assignment depends on sampled pair order
and the fit has its own matrix budget.  This module supplies that evidence
without choosing a sample size.

It re-runs the unchanged abundance evaluator on nested prefixes of one
bottom-k sample and reports, per published value, the exact outcome at every
requested size.  Only the diagnostic ``Config.max_pairs`` differs between
rows, which is the sample bound itself.  Rows are read through the ordinary
publication boundary, so every retained number is a mean pair negative log
likelihood in nats per sampled original pair (lower is better) and a missing
value stays ``None``, never zero.  Reports are not proofs, carry no stage
identity and never enter the signed publication snapshot.  The production
sample policy, every gate, ranking and qualification policy are unchanged.
"""
import argparse
from dataclasses import asdict, replace
import json
import math

from benchmarks import read_metrics_abundance_mle as abundance
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample,
)

SCHEMA = "read-metrics-abundance-sensitivity-v1"
POLICY = "abundance-sensitivity-diagnostic-v1"
SIZES = (100, 250, 500, 1000)
MAX_SIZES = 32
LIMITATIONS = (
    "the ladder is analysis metadata, not a metric identity: one signed "
    "snapshot value per metric still comes from exactly one sample policy",
    "values at non-production sizes are not proofs and are never published, "
    "ranked or compared as arm scores",
    "the ladder is one nested deterministic bottom-k sample, not independent "
    "replicates: it shows sensitivity to the sample bound but claims no "
    "confidence interval or standard error",
    "the cross-fitted fold assignment is round-robin over sampled pair order, "
    "so a smaller prefix is not a sub-fold of the larger sample and the "
    "cross-fitted series can move for that reason alone",
    "the in-sample fitted value is optimistic by construction; the "
    "cross-fitted value is the honest held-out counterpart and is missing "
    "with fewer than two pairs",
    "the matrix budget bounds the evaluated sample; a refused calculation "
    "aborts the ladder instead of inventing a row",
    "the bottom-k sample is deterministic but finite; a stable value on this "
    "ladder does not prove the value is stable on another library",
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


def _summary(rows, production):
    """Per-value outcome sets, stability flags and consecutive changes.

    ``rows`` maps an integer sample size to its already validated value
    mapping from the publication boundary, so missing stays ``None`` and a
    measured zero is kept.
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


def evaluate(contigs, ranked_pairs, original_pair_count, cfg=Config(),
             sizes=SIZES, matrix_entries=abundance.DEFAULT_MAX_MATRIX_ENTRIES,
             folds=abundance.DEFAULT_FOLDS):
    """Score the abundance mixture at each sample size on one nested sample.

    ``ranked_pairs`` is the complete bottom-k sample in rank order, exactly
    as ``original_pair_sample`` returns it: shorter samples are its prefixes.
    ``original_pair_count`` is the number of pairs in the source before
    sampling.  The production sample size is always evaluated.  Missing is
    never zero: an unavailable value stays ``None`` at every size.  A
    calculation refused by the matrix budget raises instead of producing a
    row.  ``folds`` is the publication boundary's pinned five-fold split or
    one (no cross-fit), because the boundary refuses any other fold count.
    """
    if type(matrix_entries) is not int or matrix_entries < 1:
        raise ValueError("invalid abundance matrix budget")
    if folds not in (1, abundance.DEFAULT_FOLDS) or type(folds) is not int:
        raise ValueError(
            "abundance folds must be the pinned five-fold split or one")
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
    rows = {}
    for size in ladder:
        sampled = ranked_pairs[:size]
        row_cfg = replace(cfg, max_pairs=max(1, size))
        raw = abundance.evaluate(
            contigs, sampled, row_cfg,
            max_matrix_entries=matrix_entries, folds=folds)
        rows[str(size)] = {
            "raw": raw,
            "mapped": stage._v2_abundance_likelihood_report(raw),
        }
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "matrix_entries_budget": matrix_entries,
        "folds": folds,
        "requested_sizes": list(sizes),
        "sizes": list(ladder),
        "production_size": production,
        "available_pairs": len(ranked_pairs),
        "original_pair_count": original_pair_count,
        "rows": rows,
        "summary": _summary(
            {int(size): row["mapped"]["values"]
             for size, row in rows.items()},
            production),
        "limitations": list(LIMITATIONS),
    }


def validate(report):
    """Recheck schema, ladder, every row and the recomputed summary."""
    base = {"schema", "policy", "qualification_claim", "config",
            "matrix_entries_budget", "folds", "requested_sizes", "sizes",
            "production_size", "available_pairs", "original_pair_count",
            "rows", "summary", "limitations"}
    if (not isinstance(report, dict) or set(report) not in (
            base, base | {"sampling"})
            or report.get("qualification_claim") is not False
            or report.get("schema") != SCHEMA or report.get("policy") != POLICY
            or not isinstance(report.get("config"), dict)
            or not isinstance(report.get("rows"), dict)
            or not isinstance(report.get("summary"), dict)
            or report.get("limitations") != list(LIMITATIONS)):
        raise ValueError("invalid abundance-sensitivity report")
    try:
        cfg = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid abundance-sensitivity configuration") from error
    if (report["config"] != asdict(cfg)
            or any(type(report["config"][name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("abundance-sensitivity configuration is not canonical")
    available = report["available_pairs"]
    total = report["original_pair_count"]
    if (type(available) is not int or type(total) is not int
            or available < min(1, total) or available > total
            or available != min(cfg.max_pairs, total)):
        raise ValueError("invalid abundance-sensitivity sample counts")
    sizes = report["sizes"]
    requested = report["requested_sizes"]
    if (not isinstance(requested, list) or not requested
            or any(type(size) is not int or size < 1 for size in requested)
            or any(left >= right for left, right
                   in zip(requested, requested[1:]))):
        raise ValueError("invalid abundance-sensitivity requested ladder")
    try:
        effective = _sizes(requested, cfg.max_pairs, available)
    except ValueError as error:
        raise ValueError("invalid abundance-sensitivity requested ladder") from error
    if (not isinstance(sizes, list) or not sizes
            or any(type(size) is not int for size in sizes)
            or sizes != sorted(set(sizes))
            or any(not 0 <= size <= available for size in sizes)
            or sizes[-1] != available
            or tuple(sizes) != effective
            or type(report["production_size"]) is not int
            or report["production_size"] != available):
        raise ValueError("invalid abundance-sensitivity ladder")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] != total):
            raise ValueError("invalid abundance-sensitivity sampling record")
    budget = report["matrix_entries_budget"]
    folds = report["folds"]
    if type(budget) is not int or budget < 1 or type(folds) is not int or folds < 1:
        raise ValueError("invalid abundance-sensitivity bounds")
    if set(report["rows"]) != {str(size) for size in sizes}:
        raise ValueError("invalid abundance-sensitivity rows")
    components = set()
    values_by_size = {}
    for size in sizes:
        row = report["rows"][str(size)]
        if not isinstance(row, dict) or set(row) != {"raw", "mapped"}:
            raise ValueError("invalid abundance-sensitivity row shape")
        raw, mapped = row["raw"], row["mapped"]
        if not isinstance(raw, dict):
            raise ValueError("invalid abundance-sensitivity raw row")
        expected_config = asdict(replace(cfg, max_pairs=max(1, size)))
        if raw.get("config") != expected_config:
            raise ValueError("abundance-sensitivity row configuration differs")
        if raw.get("pairs") != size:
            raise ValueError("abundance-sensitivity row denominator differs")
        if raw.get("max_matrix_entries") != budget:
            raise ValueError("abundance-sensitivity row budget differs")
        if raw.get("folds") is not None:
            raise ValueError("abundance-sensitivity row carries an unknown fold field")
        cross = raw.get("cross_fitted")
        if (cross is None) != (size < 2 or folds == 1):
            raise ValueError("abundance-sensitivity cross-fit presence differs")
        if cross is not None and cross.get("folds") != min(folds, size):
            raise ValueError("abundance-sensitivity cross-fit fold count differs")
        if stage._v2_abundance_likelihood_report(raw) != mapped:
            raise ValueError("abundance-sensitivity row differs from its boundary")
        if (not isinstance(mapped, dict)
                or set(mapped) != {"status", "counts", "values"}
                or mapped["counts"] != {"pairs": size}
                or set(mapped["values"]) != set(
                    stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS)):
            raise ValueError("invalid abundance-sensitivity mapped row")
        for value in mapped["values"].values():
            if value is not None and (type(value) not in (int, float)
                                      or not math.isfinite(value) or value < 0):
                raise ValueError("invalid abundance-sensitivity value")
        components.add(raw.get("components"))
        feasible = raw.get("feasible_pair_counts")
        if (not isinstance(feasible, list)
                or len(feasible) != raw.get("components")
                or any(type(item) is not int or not 0 <= item <= size
                       for item in feasible)
                or raw.get("components_with_feasible_pair")
                != sum(1 for item in feasible if item > 0)
                or raw.get("always_infeasible_components")
                != sum(1 for item in feasible if item == 0)):
            raise ValueError(
                "abundance-sensitivity feasible pair counts differ")
        values_by_size[size] = mapped["values"]
    if len(components) != 1:
        raise ValueError(
            "abundance-sensitivity rows have different component counts")
    if any(report["rows"][str(size)]["raw"].get("matrix_entries")
           != size * next(iter(components)) for size in sizes):
        raise ValueError("abundance-sensitivity matrix size differs")
    if report["summary"] != _summary(values_by_size,
                                     report["production_size"]):
        raise ValueError("abundance-sensitivity summary differs from rows")
    return report


def describe_abundance_sensitivity_policy():
    """Document the abundance sample-size sensitivity semantics."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "sample": (
            "one deterministic bottom-k original-pair sample; the rows are "
            "nested prefixes, so every smaller row is a subset of the "
            "production row"),
        "family": (
            "abundance-weighted mixture with the fixed 1% noise component: "
            "the certified in-sample fit, the same-model uniform weights and "
            "the held-out cross-fitted value"),
        "units": "nats / pair (mean pair negative log likelihood)",
        "direction": "lower is better",
        "denominator": (
            "sampled original pairs in the shared deterministic bottom-k "
            "sample; the cross-fitted value scores each pair once from "
            "weights fitted without its round-robin fold"),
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
            "None is unavailable, never zero; no sampled pairs is missing for "
            "every value, fewer than two pairs makes only the cross-fitted "
            "value missing, and a measured zero is kept"),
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
    parser.add_argument("--matrix-entries", type=int,
                        default=abundance.DEFAULT_MAX_MATRIX_ENTRIES)
    parser.add_argument("--folds", type=int, default=abundance.DEFAULT_FOLDS)
    defaults = Config()
    for name, value in asdict(defaults).items():
        parser.add_argument(
            "--" + name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    assembly, reads1, reads2 = (
        args.pop(key) for key in ("assembly", "reads1", "reads2"))
    sizes = tuple(int(item) for item in args.pop("sizes").split(","))
    matrix_entries = args.pop("matrix_entries")
    folds = args.pop("folds")
    cfg = Config(**args)
    pairs, total = original_pair_sample(reads1, reads2, cfg.max_pairs)
    report = evaluate(
        bounded_fasta(assembly, cfg.max_assembly_bases), pairs, total, cfg,
        sizes, matrix_entries, folds)
    report["sampling"] = {"method": "bottom-k", "original_pair_count": total}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
