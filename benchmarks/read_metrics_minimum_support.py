"""Minimum-support threshold sensitivity for the support metrics; not a gate.

The k-mer and continuity evaluators call a read k-mer reliable when its
distinct-molecule support reaches ``Config.min_pairs``.  That absolute count is
a policy choice: a lower threshold admits low-depth evidence, a higher one
demands more independent molecules.  This module chooses no threshold.  It
re-runs the same frozen evaluators on one shared original-pair sample at an
explicit ladder of thresholds and reports, per value, which thresholds produce
each distinct outcome, so the choice can be made from exact evidence instead
of from one arbitrary setting.

The evaluators, their schemas and their implementation digests are untouched:
only the diagnostic ``Config`` differs between runs.  These reports are not
proofs, carry no stage identity, and never enter the signed publication
snapshot.  The production threshold, every gate, ranking and qualification
policy are unchanged.
"""
import argparse
from dataclasses import asdict, replace
import json

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks.read_metrics_oracle import (
    Config, bounded_fasta, original_pair_sample,
)

SCHEMA = "read-metrics-minimum-support-v1"
POLICY = "minimum-support-sensitivity-diagnostic-v1"
THRESHOLDS = (1, 2, 3, 5, 10)
MAX_THRESHOLDS = 32
FAMILIES = (
    ("kmer", kmer),
    ("continuity", continuity),
)
LIMITATIONS = (
    "a threshold ladder is analysis metadata, not a metric identity: one "
    "signed snapshot value per metric still carries exactly one policy-bound "
    "threshold",
    "values at non-production thresholds are not proofs and are never "
    "published, ranked or compared as arm scores",
    "the bottom-k original-pair sample is deterministic but finite; "
    "threshold crossings inherit its sampling variance",
    "one shared fixture set cannot calibrate an absolute threshold for a "
    "library of different depths and insert sizes",
)


def _thresholds(thresholds, production):
    """Validate the requested ladder and add the production threshold."""
    if type(production) is not int or production < 1:
        raise ValueError("production threshold must be a positive integer")
    if not isinstance(thresholds, (tuple, list)):
        raise ValueError("thresholds must be a tuple or list")
    if not 1 <= len(thresholds) <= MAX_THRESHOLDS:
        raise ValueError("threshold count is outside the bounded range")
    if not all(type(value) is int and value >= 1 for value in thresholds):
        raise ValueError("thresholds must be positive integers")
    if any(left >= right for left, right in zip(thresholds, thresholds[1:])):
        raise ValueError("thresholds must be strictly increasing")
    ladder = tuple(sorted(set(thresholds) | {production}))
    if len(ladder) > MAX_THRESHOLDS:
        raise ValueError("threshold count is outside the bounded range")
    return ladder


def _summary(reports, production):
    """Per-value outcome sets, stability flags and consecutive changes."""
    names = set()
    for report in reports.values():
        names.update(report["values"])
    out = {}
    for value in sorted(names):
        by_threshold = {
            str(threshold): report["values"].get(value)
            for threshold, report in reports.items()
        }
        available = [item for item in by_threshold.values() if item is not None]
        distinct = sorted(set(available))
        ordered = sorted(reports)
        changes = [
            {
                "from": left,
                "to": right,
                "from_value": by_threshold[str(left)],
                "to_value": by_threshold[str(right)],
            }
            for left, right in zip(ordered, ordered[1:])
            if by_threshold[str(left)] != by_threshold[str(right)]
        ]
        out[value] = {
            "by_threshold": by_threshold,
            "distinct": distinct,
            "measured": bool(distinct),
            "stable": len(distinct) <= 1,
            "threshold_dependent": len(distinct) > 1,
            "production_threshold": production,
            "production_value": by_threshold[str(production)],
            "changes": changes,
        }
    return out


def evaluate(contigs, pairs, cfg=Config(), thresholds=THRESHOLDS):
    """Score the support families at every threshold on one shared sample.

    ``contigs`` and ``pairs`` have exactly the frozen evaluator shapes.  The
    production threshold is always evaluated even when the caller's ladder
    omits it.  Missing is never zero: an unavailable value stays ``None`` at
    every threshold, while a measured zero stays ``0``.
    """
    ladder = _thresholds(thresholds, cfg.min_pairs)
    # Every threshold must score the identical inputs: a one-shot iterable
    # would otherwise be consumed by the first evaluator call.  The bounded
    # FASTA reader and pair sample cap both materializations.
    contigs, pairs = list(contigs), list(pairs)
    families = {}
    summary = {}
    for name, module in FAMILIES:
        reports = {}
        for threshold in ladder:
            report = module.evaluate(
                contigs, pairs, replace(cfg, min_pairs=threshold))
            module.validate(report)
            reports[threshold] = report
        families[name] = {
            str(threshold): report for threshold, report in reports.items()
        }
        summary[name] = _summary(reports, cfg.min_pairs)
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "thresholds": list(ladder),
        "production_threshold": cfg.min_pairs,
        "families": families,
        "summary": summary,
        "limitations": list(LIMITATIONS),
    }


def validate(report):
    """Recheck schema, ladder, every row and the recomputed summary."""
    base = {"schema", "policy", "qualification_claim", "config",
            "thresholds", "production_threshold", "families", "summary",
            "limitations"}
    if (not isinstance(report, dict) or set(report) not in (
            base, base | {"sampling"})
            or report.get("qualification_claim") is not False
            or report.get("schema") != SCHEMA or report.get("policy") != POLICY
            or not isinstance(report.get("config"), dict)
            or not isinstance(report.get("families"), dict)
            or not isinstance(report.get("summary"), dict)
            or report.get("limitations") != list(LIMITATIONS)):
        raise ValueError("invalid minimum-support report")
    try:
        cfg = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid minimum-support configuration") from error
    if report["config"] != asdict(cfg):
        raise ValueError("minimum-support configuration is not canonical")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] < 0):
            raise ValueError("invalid minimum-support sampling record")
    thresholds = report["thresholds"]
    if (not isinstance(thresholds, list)
            or _thresholds(thresholds, cfg.min_pairs) != tuple(thresholds)
            or report["production_threshold"] != cfg.min_pairs):
        raise ValueError("invalid minimum-support ladder")
    if set(report["families"]) != {name for name, _ in FAMILIES}:
        raise ValueError("invalid minimum-support families")
    if set(report["summary"]) != {name for name, _ in FAMILIES}:
        raise ValueError("invalid minimum-support summaries")
    denominators = set()
    for name, module in FAMILIES:
        rows = report["families"][name]
        if not isinstance(rows, dict) or set(rows) != {
                str(threshold) for threshold in thresholds}:
            raise ValueError("invalid minimum-support family rows")
        reports = {}
        for threshold in thresholds:
            row = rows[str(threshold)]
            module.validate(row)
            config = row.get("config", {})
            if config.get("min_pairs") != threshold:
                raise ValueError("minimum-support row threshold differs")
            if {key: value for key, value in config.items()
                    if key != "min_pairs"} != {
                        key: value for key, value in report["config"].items()
                        if key != "min_pairs"}:
                raise ValueError("minimum-support rows differ in configuration")
            denominators.add((row["counts"]["pairs"],
                              row["counts"]["distinct_molecules"]))
            reports[threshold] = row
        if len({(row["schema"], row["policy"]) for row in reports.values()}) != 1:
            raise ValueError("minimum-support rows mix report revisions")
        if report["summary"].get(name) != _summary(reports, cfg.min_pairs):
            raise ValueError("minimum-support summary differs from rows")
    if len(denominators) != 1:
        raise ValueError("minimum-support rows use different samples")
    if "sampling" in report:
        pairs = next(iter(denominators))[0]
        total = report["sampling"]["original_pair_count"]
        if pairs != min(cfg.max_pairs, total):
            raise ValueError("minimum-support sampling record differs from rows")
    return report


def describe_minimum_support_policy():
    """Document the declared minima and the sensitivity semantics."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "support_families": {
            "kmer": {
                "threshold": "Config.min_pairs",
                "production": Config().min_pairs,
                "unit": "distinct original molecules",
                "molecule": "one byte-identical trimmed pair is one molecule",
                "reliability": "read k-mer support at least the threshold",
            },
            "continuity": {
                "threshold": "Config.min_pairs",
                "production": Config().min_pairs,
                "unit": "distinct original molecules",
                "molecule": "one byte-identical trimmed pair is one molecule",
                "reliability": (
                    "reliable k-mers and reliable (k+1)-mer links at "
                    "support at least the threshold"),
            },
        },
        "paired_consistency": (
            "no minimum beyond one distinct molecule: a single molecule can "
            "place, and the pair denominator is explicit"),
        "ladder": {
            "default": list(THRESHOLDS),
            "maximum": MAX_THRESHOLDS,
            "production_always_evaluated": True,
        },
        "summary": (
            "per value: every threshold outcome, the sorted distinct "
            "available outcomes, measured (at least one available outcome), "
            "stable (at most one distinct outcome), threshold_dependent "
            "(more than one), the production outcome and each consecutive "
            "change"),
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
        "--thresholds", default=",".join(str(value) for value in THRESHOLDS),
        help="comma-separated strictly increasing distinct-molecule counts")
    defaults = Config()
    for name, value in asdict(defaults).items():
        parser.add_argument(
            "--" + name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    assembly, reads1, reads2 = (
        args.pop(key) for key in ("assembly", "reads1", "reads2"))
    thresholds = tuple(int(item) for item in args.pop("thresholds").split(","))
    cfg = Config(**args)
    pairs, total = original_pair_sample(reads1, reads2, cfg.max_pairs)
    report = evaluate(
        bounded_fasta(assembly, cfg.max_assembly_bases), pairs, cfg, thresholds)
    report["sampling"] = {"method": "bottom-k", "original_pair_count": total}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
