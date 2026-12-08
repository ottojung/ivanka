"""Native-vs-final stage reporting and production likelihood policy.

Diagnostic helper only, not a qualification gate. Uses the frozen v1
oracle evaluator and configuration without modifying pinned science.
All stages share one deterministic original-pair sample; missing stays
distinct from zero. Reference-blind, bounded streaming memory.
"""

from dataclasses import asdict

from benchmarks import read_metrics_continuity as continuity_support
from benchmarks import read_metrics_kmer_support as kmer_support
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

# Additive v2 extension, deliberately separate from SNAPSHOT_KEYS: the v1
# public proof family, collector code identity and publication schema are
# frozen, while v2 evidence has its own validated schema and proof family.
# Names match the existing covered_/uncovered_ v2 catalogue and website keys.
# Each family keeps its own evaluator and proof family; this registry only
# assigns display keys, so adding a family never rewrites another family's
# report or the frozen v1 surface.
V2_FAMILIES = (
    ("kmer", kmer_support, (
        "molecule_kmer_recall",
        "molecule_kmer_precision",
    )),
    ("continuity", continuity_support, (
        "nonredundant_supported_nt",
        "longest_supported_segment_nt",
        "assembly_supported_fraction",
        "read_word_covered_fraction",
    )),
)
V2_FAMILY = {name: (module, keys) for name, module, keys in V2_FAMILIES}
V2_SNAPSHOT_KEYS = tuple(key for _, _, keys in V2_FAMILIES for key in keys)
V2_POLICY_SCHEMA = "read-metrics-v2-snapshot"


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


def describe_v2_snapshot_policy():
    """Human-readable v2 snapshot extension; a diagnostic, never a gate.

    Describes the promoted v2 values from the experimental per-family
    evaluators. It is additive to the frozen v1 policy above; families are
    never combined into a composite and none is a qualification input.
    """
    molecule_note = (
        "reliable means at least min_pairs distinct original molecules "
        "(exact duplicate pairs collapse to one molecule)"
    )
    families = {
        "kmer": {
            "schema": kmer_support.SCHEMA,
            "policy": kmer_support.POLICY,
            "evaluator": "benchmarks/read_metrics_kmer_support.py",
            "model": (
                "exact set fraction, not a likelihood and not a fitted "
                "heuristic; ambiguous windows are excluded from word sets "
                "and counted separately"
            ),
            "min_pairs_note": molecule_note,
            "metrics": {
                "molecule_kmer_recall": {
                    "unit": "fraction",
                    "direction": "higher",
                    "denominator": (
                        "distinct reliable read k-mers, where reliable means "
                        "at least min_pairs distinct original molecules "
                        "(exact duplicate pairs collapse to one molecule)"
                    ),
                    "missing": (
                        "unavailable with no sampled pairs or no reliable "
                        "read k-mers; zero means no reliable read k-mer was "
                        "recovered"
                    ),
                },
                "molecule_kmer_precision": {
                    "unit": "fraction",
                    "direction": "higher",
                    "denominator": "distinct canonical ACGT assembly k-mers",
                    "missing": (
                        "unavailable with no sampled pairs, no reliable read "
                        "k-mers, or an empty assembly denominator; zero "
                        "means no assembly k-mer was supported by a "
                        "reliable read k-mer"
                    ),
                },
            },
        },
        "continuity": {
            "schema": continuity_support.SCHEMA,
            "policy": continuity_support.POLICY,
            "evaluator": "benchmarks/read_metrics_continuity.py",
            "model": (
                "exact set/count construction, not a likelihood: maximal "
                "duplicate-free runs of reliable k-mers joined by reliable "
                "(k+1)-mer links, credited longest first so duplicates and "
                "shared backbone count once; a repeat or unsupported join "
                "breaks a run, and read-only links do not establish phase"
            ),
            "min_pairs_note": molecule_note,
            "metrics": {
                "nonredundant_supported_nt": {
                    "unit": "nt",
                    "direction": "higher",
                    "denominator": (
                        "none (base-union total over distinct canonical "
                        "assembly sequences)"
                    ),
                    "missing": (
                        "unavailable with no sampled pairs or no usable read "
                        "k-mer; zero means no supported run was credited at "
                        "the reliability threshold"
                    ),
                },
                "longest_supported_segment_nt": {
                    "unit": "nt",
                    "direction": "higher",
                    "denominator": "none (maximum over supported runs)",
                    "missing": (
                        "unavailable with no sampled pairs or no usable read "
                        "k-mer; zero means no supported run reached the "
                        "reliability threshold"
                    ),
                },
                "assembly_supported_fraction": {
                    "unit": "fraction",
                    "direction": "higher",
                    "denominator": (
                        "distinct canonical ACGT assembly k-mers"
                    ),
                    "missing": (
                        "unavailable for an empty assembly or no usable read "
                        "k-mer; zero means no assembly k-mer lies in a "
                        "supported run"
                    ),
                },
                "read_word_covered_fraction": {
                    "unit": "fraction",
                    "direction": "higher",
                    "denominator": "distinct reliable read k-mers",
                    "missing": (
                        "unavailable with no reliable read k-mer; zero means "
                        "no reliable read k-mer was reconstructed in a "
                        "supported run"
                    ),
                },
            },
        },
    }
    return {
        "schema": V2_POLICY_SCHEMA,
        "policy": V2_POLICY_SCHEMA,
        "config": asdict(Config()),
        "families": families,
        "metrics": {
            key: {**fields, "family": family}
            for family, description in families.items()
            for key, fields in description["metrics"].items()
        },
    }


def _v2_family(evidence):
    """Infer one v2 evidence family from its schema or policy.

    Legacy evidence without either field is treated as k-mer support, which
    preserves the original single-family record shape. Ambiguous evidence is
    rejected rather than guessed.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 evidence")
    matches = [
        name for name, module, _ in V2_FAMILIES
        if evidence.get("schema") == module.SCHEMA
        or evidence.get("policy") == module.POLICY
    ]
    if len(matches) > 1:
        raise ValueError("ambiguous v2 evidence family")
    return matches[0] if matches else "kmer"


def _v2_evidence(evidence):
    """Normalize a record's v2 evidence to ``{family: report-or-proof}``.

    The historical single k-mer report/proof remains accepted unchanged; a
    mapping adds further families. None, including an explicit None value, is
    an absent artifact rather than zero evidence.
    """
    if evidence is None:
        return {}
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 evidence")
    if evidence and set(evidence) <= set(V2_FAMILY) and all(
            value is None or isinstance(value, dict)
            for value in evidence.values()):
        return {name: value for name, value in evidence.items()
                if value is not None}
    return {_v2_family(evidence): evidence}


def _v2_report(evidence, family):
    """Validate one family's v2 evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Provenance fields owned by the v2 proof family
    (schema name, binding digest, implementation pins) are ignored exactly
    as the existing snapshot ignores collector provenance; the payload is
    revalidated by that family's evaluator so count identities, values and
    missingness cannot drift. A claimed qualification is rejected.
    """
    if family not in V2_FAMILY:
        raise ValueError("unknown v2 evidence family")
    module, keys = V2_FAMILY[family]
    if not isinstance(evidence, dict):
        raise ValueError(f"invalid v2 {family} evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError(f"v2 {family} evidence claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError(f"v2 {family} evidence lacks counts or values")
    report = {
        "schema": module.SCHEMA,
        "policy": module.POLICY,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "policy" in evidence and evidence["policy"] != module.POLICY:
        raise ValueError(f"v2 {family} policy differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError(f"v2 {family} proof denominator differs")
    module.validate(report)
    if not set(keys) <= set(report["values"]):
        raise ValueError(f"v2 {family} evidence lacks a snapshot key")
    return report


def _v2_stage_values(stages):
    """Flatten validated v2 evidence; return values and pair denominators.

    ``stages`` maps a production stage name to v2 evidence or None. None is
    a missing artifact, never zero. Every present report must share one pair
    denominator, because each stage scores the identical original-pair
    sample. A family absent from a stage contributes None for its keys only.
    """
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    for name in PRODUCTION_STAGES:
        if name not in stages:
            raise ValueError(f"snapshot stage {name!r} is absent")
    values = {}
    denominators = set()
    for name, evidence in stages.items():
        if name not in PRODUCTION_STAGES:
            raise ValueError(f"stage {name!r} is not a snapshot production stage")
        present = _v2_evidence(evidence)
        for family, _, keys in V2_FAMILIES:
            if family in present:
                report = _v2_report(present[family], family)
                denominators.add(report["counts"]["pairs"])
                for key in keys:
                    values[f"{name}_{key}"] = report["values"][key]
            else:
                for key in keys:
                    values[f"{name}_{key}"] = None
    if len(denominators) > 1:
        raise ValueError("v2 stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_snapshot_values(stages):
    """Map v2 evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to validated-shape v2 evidence
    (one family report/proof or a ``{family: report}`` mapping), or None
    when that stage's v2 artifacts are absent. Returns ``{stage_<key>:
    value-or-None}`` for every key in ``V2_SNAPSHOT_KEYS``. None means
    missing or undefined evidence and stays distinct from a measured zero.
    This mapping is additive to, never a replacement for, the frozen v1
    snapshot keys.
    """
    return _v2_stage_values(stages)[0]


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


def snapshot_values(stages, include_v2=False):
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

    With ``include_v2=True`` the additive v2 extension is also flattened:
    a record may carry ``"v2"`` evidence (one family report/proof or a
    ``{family: report}`` mapping) and the V2_SNAPSHOT_KEYS appear as
    ``{stage}_{key}``. An absent v2 artifact defaults to None, never zero,
    so old snapshots stay readable; the default False keeps the frozen v1
    mapping byte-identical. Present v2 evidence must share the v1 pair
    denominator and one denominator across stages.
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
            if include_v2 and record.get("v2") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v2 evidence")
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
    if include_v2:
        extra, v2_denominators = _v2_stage_values(
            {name: record.get("v2") for name, record in stages.items()}
        )
        if v2_denominators and not v2_denominators <= denominators:
            raise ValueError("v2 stage denominator differs from the v1 shared sample")
        values.update(extra)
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
