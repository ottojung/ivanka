"""Native-vs-final stage reporting and production likelihood policy.

Diagnostic helper only, not a qualification gate. Uses the frozen v1
oracle evaluator and configuration without modifying pinned science.
All stages share one deterministic original-pair sample; missing stays
distinct from zero. Reference-blind, bounded streaming memory.
"""

from dataclasses import asdict

from benchmarks.read_metrics_oracle import Config, evaluate

PRODUCTION_POLICY_VERSION = "read-metrics-production-v1"

PRODUCTION_STAGES = ("covered", "uncovered")

SNAPSHOT_KEYS = (
    "seeded_mean_pair_nll_upper_bound",
    "read_kmer_recall",
    "read_kmer_precision",
    "read_supported_continuity_nt",
    "paired_read_consistency",
)


def production_config():
    """Frozen diagnostic production policy: current v1 defaults, not a gate."""
    return Config()


def require_production_config(cfg):
    """Refuse silently comparing differently configured evaluations."""
    if asdict(cfg) != asdict(Config()):
        raise ValueError("read metric production policy differs")


def describe_production_likelihood_policy():
    """Human-readable production likelihood policy; approximate labeled exactly."""
    return {
        "schema": PRODUCTION_POLICY_VERSION,
        "config": asdict(Config()),
        "generative_model": (
            "Conditional on observed read lengths: choose a distinct viable "
            "canonical contig uniformly; choose a fragment uniformly among "
            "allowed insert lengths and start positions; choose one of two "
            "DNA orientations uniformly; emit each called base with "
            "quality-dependent substitution errors (Q clamped to [2,60], "
            "N observed bases marginalized, ambiguous expected bases emit "
            "uniform ACGT); mix with a fixed 1% independent uniform noise "
            "component for unmapped/foreign pairs. Empty or nonviable "
            "assemblies use the pure-noise model. Exact reverse-complement "
            "duplicates are collapsed before scoring and earn no reward."
        ),
        "approximations": (
            "The exact oracle sums over all placements in log space. The "
            "scalable seeded score omits placements without one exact ACGT "
            "seed per mate but keeps the full fragment normalizer, so its "
            "mean negative log likelihood is an UPPER BOUND on the exact "
            "model value at the same parameters, never an exact likelihood. "
            "No fitted abundance, insert-size, indel, or coverage-bias model."
        ),
        "metrics": {
            "seeded_mean_pair_nll_upper_bound": {
                "unit": "nats / pair", "direction": "lower",
                "denominator": "all sampled original pairs",
                "missing": "unavailable when no pairs or placement budget exceeded",
            },
            "read_kmer_recall": {
                "unit": "fraction", "direction": "higher",
                "denominator": "distinct reliable read k-mers",
                "missing": "unavailable when no reliable words; zero means unsupported",
            },
            "read_kmer_precision": {
                "unit": "fraction", "direction": "higher",
                "denominator": "distinct assembly k-mers",
                "missing": "unavailable for empty denominator or no reliable words",
            },
            "read_supported_continuity_nt": {
                "unit": "nt", "direction": "higher",
                "denominator": "distinct reliable read k-mers",
                "missing": "unavailable when no reliable words; zero means unsupported",
            },
            "paired_read_consistency": {
                "unit": "fraction", "direction": "higher",
                "denominator": "all sampled original pairs",
                "missing": "unavailable when no pairs or placement budget exceeded",
            },
        },
    }


def evaluate_stages(stages, pairs, cfg=None):
    """Score native contigs and final consensuses separately on shared pairs.

    `stages` maps a stage name (for example "native", "covered", "uncovered")
    to its contig/consensus sequences. Every stage is evaluated with the
    identical original-pair sample and configuration; no stage may
    resample or select its own reads. Missing remains distinct from zero:
    an empty stage scores recall/consistency zero, while zero pairs make
    every value unavailable. Reference-blind and bounded like `evaluate`.
    """
    if cfg is None:
        cfg = Config()
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    results = {}
    for name, contigs in stages.items():
        if not isinstance(name, str) or not name:
            raise ValueError("invalid stage name")
        results[name] = evaluate(contigs, pairs, cfg)
    counts = {name: report["counts"]["pairs"] for name, report in results.items()}
    if len(set(counts.values())) != 1:
        raise ValueError("stage denominators differ; use one shared pair sample")
    return results


def snapshot_values(stages):
    """Flatten receipt-bound stage records into snapshot display values.

    `stages` maps a production stage name to a collector record shaped
    like ``{"status": "measured" | "unavailable", "report": evaluate(...) | None}``;
    extra collector keys such as digests or provenance are ignored.
    Returns ``{stage_metric: value-or-None}`` using the covered/uncovered
    snapshot categories: a measured stage contributes its five public
    values, while an unavailable stage contributes None for every key, so
    missing stays distinct from zero. Measured stages must share one pair
    denominator. Native contigs are diagnostic-only and must be reported
    separately: any non-production stage name raises instead of leaking
    into snapshot diagnostics. Fail-closed on malformed records.
    """
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    for name in PRODUCTION_STAGES:
        if name not in stages:
            raise ValueError(f"snapshot stage {name!r} is absent")
    values = {}
    denominators = set()
    for name, record in stages.items():
        if name not in PRODUCTION_STAGES:
            raise ValueError(f"stage {name!r} is not a snapshot production stage")
        if not isinstance(record, dict):
            raise ValueError(f"invalid stage record for {name!r}")
        status = record.get("status")
        if status == "unavailable":
            if record.get("report") is not None:
                raise ValueError(f"unavailable stage {name!r} carries a report")
            for key in SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
        elif status == "measured":
            report = record.get("report")
            if not isinstance(report, dict) or not isinstance(report.get("values"), dict):
                raise ValueError(f"measured stage {name!r} lacks a report")
            if (not isinstance(report.get("counts"), dict)
                    or type(report["counts"].get("pairs")) is not int
                    or report["counts"]["pairs"] < 0):
                raise ValueError(f"measured stage {name!r} lacks a pair denominator")
            for key in SNAPSHOT_KEYS:
                if key not in report["values"]:
                    raise ValueError(f"stage {name!r} report lacks {key!r}")
                values[f"{name}_{key}"] = report["values"][key]
            denominators.add(report["counts"]["pairs"])
        else:
            raise ValueError(f"invalid status for stage {name!r}")
    if len(denominators) > 1:
        raise ValueError("stage denominators differ; use one shared pair sample")
    return values


def proof_snapshot_values(stages):
    """Map publication-proof stages onto snapshot display values.

    `stages` maps a production stage name to a publication-proof record
    shaped like ``{"status", "values", "counts", ...}``; extra proof keys
    such as source pins or provenance are ignored. Measured stages must
    carry the full five public values and a pair denominator; unavailable
    stages contribute nothing, so missing stays absent from the display
    rather than zero. Returns exactly the mapping the publication layer
    has always attached to case diagnostics. Fail-closed on shape or
    denominator mismatch, exactly like snapshot_values: native, unknown,
    or absent stages, malformed records, and divergent denominators
    raise instead of inventing values. Reference-blind and bounded.
    """
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    for name in PRODUCTION_STAGES:
        if name not in stages:
            raise ValueError(f"snapshot stage {name!r} is absent")
    records = {}
    for name, record in stages.items():
        if name not in PRODUCTION_STAGES:
            raise ValueError(f"stage {name!r} is not a snapshot production stage")
        if not isinstance(record, dict):
            raise ValueError(f"invalid stage record for {name!r}")
        status = record.get("status")
        if status == "unavailable":
            if record.get("values") != {} or record.get("counts") != {}:
                raise ValueError(f"unavailable stage {name!r} carries values or counts")
            records[name] = {"status": "unavailable", "report": None}
        elif status == "measured":
            values = record.get("values")
            counts = record.get("counts")
            if not isinstance(values, dict) or not isinstance(counts, dict):
                raise ValueError(f"measured stage {name!r} lacks values or counts")
            if set(values) != set(SNAPSHOT_KEYS):
                raise ValueError(f"measured stage {name!r} has unexpected value keys")
            records[name] = {
                "status": "measured",
                "report": {"values": values, "counts": counts},
            }
        else:
            raise ValueError(f"invalid status for stage {name!r}")
    return {
        key: value
        for key, value in snapshot_values(records).items()
        if value is not None
    }
