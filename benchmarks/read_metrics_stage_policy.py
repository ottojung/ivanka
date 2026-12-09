"""Native-vs-final stage reporting and production likelihood policy.

Diagnostic helper only, not a qualification gate. Uses the frozen v1
oracle evaluator and configuration without modifying pinned science.
All stages share one deterministic original-pair sample; missing stays
distinct from zero. Reference-blind, bounded streaming memory.
"""

from dataclasses import asdict

import math

from benchmarks import read_metrics_continuity as continuity_support
from benchmarks import read_metrics_kmer_support as kmer_support
from benchmarks import read_metrics_paired_consistency as paired_consistency
from benchmarks import read_metrics_exact_factorized as exact_likelihood
from benchmarks import read_metrics_abundance_mle as abundance_likelihood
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
V2_SNAPSHOT_KEYS = ("molecule_kmer_recall", "molecule_kmer_precision")

# Additive v2 continuity extension, separate from the v2 k-mer keys above:
# the continuity evaluator has its own validated schema and proof family,
# so its evidence rides on a distinct record slot ("v2_continuity") behind
# its own opt-in flag. Missing stays distinct from zero in both extensions.
V2_CONTINUITY_SNAPSHOT_KEYS = continuity_support.VALUES

# Additive v2 paired-consistency extension, separate from the v1 keys and
# the v2 k-mer extension: the paired-consistency evaluator has its own
# validated schema and proof family, so its evidence rides on a distinct
# record slot ("v2_paired_consistency") behind its own opt-in flag.
# Missing stays distinct from zero.
V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS = paired_consistency.VALUES

# Additive v2 likelihood extension, separate from the v1 keys and all other
# v2 extensions: the exact fixed-prior and abundance-weighted evaluators have
# their own validated schemas and proof families, so their evidence rides on
# a distinct record slot ("v2_likelihood") behind its own opt-in flag.
# Missing (including budget refusal and uncertified fits) stays distinct
# from zero. Never a composite or a gate.
V2_LIKELIHOOD_SNAPSHOT_KEYS = (
    "exact_mean_pair_nll",
    "abundance_fitted_mean_pair_nll",
    "abundance_cross_fitted_mean_pair_nll",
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


def describe_v2_snapshot_policy():
    """Human-readable v2 snapshot extension; a diagnostic, never a gate.

    Describes the promoted v2 values from the experimental
    ``read-metrics-kmer-support-v2`` evaluator. It is additive to the frozen
    v1 policy above; the two are never combined into a composite and neither
    is a qualification input.
    """
    shared = {
        "model": (
            "exact set fraction, not a likelihood and not a fitted "
            "heuristic; ambiguous windows are excluded from word sets and "
            "counted separately"
        ),
        "evaluator": "benchmarks/read_metrics_kmer_support.py",
        "min_pairs_note": (
            "reliable means at least min_pairs distinct original molecules "
            "(exact duplicate pairs collapse to one molecule)"
        ),
    }
    return {
        "schema": kmer_support.SCHEMA,
        "policy": kmer_support.POLICY,
        "config": asdict(Config()),
        "metrics": {
            "molecule_kmer_recall": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "distinct reliable read k-mers, where reliable means at "
                    "least min_pairs distinct original molecules (exact "
                    "duplicate pairs collapse to one molecule)"
                ),
                "missing": (
                    "unavailable with no sampled pairs or no reliable read "
                    "k-mers; zero means no reliable read k-mer was recovered"
                ),
                **shared,
            },
            "molecule_kmer_precision": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": "distinct canonical ACGT assembly k-mers",
                "missing": (
                    "unavailable with no sampled pairs, no reliable read "
                    "k-mers, or an empty assembly denominator; zero means no "
                    "assembly k-mer was supported by a reliable read k-mer"
                ),
                **shared,
            },
        },
    }


def describe_v2_continuity_policy():
    """Human-readable v2 continuity extension; a diagnostic, never a gate.

    Describes the promoted v2 values from the experimental
    ``read-metrics-continuity-support-v2`` evaluator. It is additive to the
    frozen v1 policy and to the v2 k-mer extension above; the three are
    never combined into a composite and none is a qualification input.
    Read-only links do not establish long-range phase across repeats or
    variants; that limitation is documented, not solved, here.
    """
    shared = {
        "model": (
            "maximal duplicate-free assembly segments of reliable k-mers "
            "joined by reliable (k+1)-mers, credited longest first; "
            "identical segments count once and a genuine variant is "
            "credited only for its distinguishing k-mers; a repeat breaks "
            "a segment and an unsupported join ends it"
        ),
        "evaluator": "benchmarks/read_metrics_continuity.py",
        "min_pairs_note": (
            "reliable means at least min_pairs distinct original molecules "
            "(exact duplicate pairs collapse to one molecule)"
        ),
        "limitation": (
            "read-only links do not establish long-range phase across "
            "repeats or variants; overlapping but distinct contigs each "
            "contribute their novel k-mer spans, so a fragmented correct "
            "assembly can exceed its contiguous span: read the total with "
            "the longest segment and the two fractions, never alone"
        ),
    }
    return {
        "schema": continuity_support.SCHEMA,
        "policy": continuity_support.POLICY,
        "config": asdict(Config()),
        "metrics": {
            "nonredundant_supported_nt": {
                "unit": "nt",
                "direction": "higher",
                "denominator": (
                    "union of assembly bases covered by credited novel "
                    "reliable read k-mers, merged across adjacent or "
                    "overlapping blocks so a false join adds no phantom "
                    "length"
                ),
                "missing": (
                    "unavailable with no sampled pairs or no usable read "
                    "k-mer; zero means no reliable read k-mer was "
                    "recovered in supported order"
                ),
                **shared,
            },
            "longest_supported_segment_nt": {
                "unit": "nt",
                "direction": "higher",
                "denominator": (
                    "longest maximal duplicate-free supported segment "
                    "span in nt"
                ),
                "missing": (
                    "unavailable with no usable read k-mer; zero means "
                    "unsupported; never report alone, always with the "
                    "total and the two coverage fractions"
                ),
                **shared,
            },
            "assembly_supported_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "distinct canonical assembly k-mers in supported "
                    "segments / distinct assembly k-mers"
                ),
                "missing": (
                    "unavailable for an empty assembly or no usable read "
                    "k-mer; zero means nothing supported; low depth can "
                    "leave correct sequence unsupported"
                ),
                **shared,
            },
            "read_word_covered_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "reliable distinct read k-mers in supported segments "
                    "/ distinct reliable read k-mers"
                ),
                "missing": (
                    "unavailable if no reliable read word; zero means "
                    "reliable words exist but none were reconstructed in "
                    "supported order; low depth below the reliability "
                    "threshold is missing here, not absence"
                ),
                **shared,
            },
        },
    }


def _v2_report(evidence):
    """Validate v2 k-mer support evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Provenance fields owned by the v2 proof family
    (schema name, binding digest, implementation pins) are ignored exactly
    as the existing snapshot ignores collector provenance; the payload is
    revalidated by the v2 evaluator so count identities, fractions and
    missingness cannot drift. A claimed qualification is rejected.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 k-mer support evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 k-mer support claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v2 k-mer support evidence lacks counts or values")
    report = {
        "schema": kmer_support.SCHEMA,
        "policy": kmer_support.POLICY,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "policy" in evidence and evidence["policy"] != kmer_support.POLICY:
        raise ValueError("v2 k-mer support policy differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v2 k-mer support proof denominator differs")
    kmer_support.validate(report)
    return report


def _v2_stage_values(stages):
    """Flatten validated v2 evidence; return values and pair denominators.

    ``stages`` maps a production stage name to v2 evidence or None. None is
    a missing artifact, never zero. Every present report must share one pair
    denominator, because each stage scores the identical original-pair
    sample.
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
        if evidence is None:
            for key in V2_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v2_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in V2_SNAPSHOT_KEYS:
            values[f"{name}_{key}"] = report["values"][key]
    if len(denominators) > 1:
        raise ValueError("v2 stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_snapshot_values(stages):
    """Map v2 k-mer support evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to a validated-shape v2 report or
    proof, or None when that stage's v2 artifact is absent. Returns
    ``{stage_<key>: fraction-or-None}`` for every key in
    ``V2_SNAPSHOT_KEYS``. None means missing or undefined evidence and stays
    distinct from a measured zero. This mapping is additive to, never a
    replacement for, the frozen v1 snapshot keys.
    """
    return _v2_stage_values(stages)[0]

def describe_v2_paired_consistency_policy():
    """Human-readable v2 paired-consistency extension; a diagnostic, never a gate.

    Describes the promoted v2 values from the experimental
    ``read-metrics-paired-consistency-v2`` evaluator. It is additive to the
    frozen v1 policy and to the v2 k-mer extension above; the two are never
    combined into a composite and neither is a qualification input.
    Read-only placement does not establish phase, a unique molecule or a
    haplotype.
    """
    shared = {
        "model": (
            "exact joint inward placement count per distinct original "
            "molecule: left mate forward and reverse-complemented right "
            "mate on the same strand, fragment length inside the configured "
            "insert bounds; overlap allowed; every placement enumerated, "
            "never a single best mapping; exact matching is a conservative "
            "lower bound, not a fitted heuristic"
        ),
        "evaluator": "benchmarks/read_metrics_paired_consistency.py",
        "min_pairs_note": (
            "denominator is distinct original molecules (exact duplicate "
            "trimmed pairs collapse to one molecule; both mates and "
            "qualities included)"
        ),
        "limitation": (
            "read-only placement does not establish phase, a unique "
            "molecule or a haplotype; exact matching can miss a correct "
            "molecule when sequencing errors remove the exact relation; "
            "the tolerant v1 seeded diagnostic remains the error-tolerant "
            "view"
        ),
    }
    return {
        "schema": paired_consistency.SCHEMA,
        "policy": paired_consistency.POLICY,
        "config": asdict(Config()),
        "metrics": {
            "joint_placement_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": "distinct sampled original molecules",
                "missing": "unavailable with no sampled pairs; zero means no support",
                **shared,
            },
            "unique_placement_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": "distinct sampled original molecules",
                "missing": "unavailable with no sampled pairs; zero means no unique placement",
                **shared,
            },
            "ambiguous_placement_fraction": {
                "unit": "fraction",
                "direction": "lower",
                "denominator": "distinct sampled original molecules",
                "missing": "unavailable with no sampled pairs; zero means no ambiguous placement",
                **shared,
            },
            "mate_concordant_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": "distinct sampled original molecules",
                "missing": "unavailable with no sampled pairs; zero means no concordant mates",
                **shared,
            },
        },
    }


def _v2_paired_consistency_report(evidence):
    """Validate v2 paired-consistency evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Provenance fields owned by the v2 proof family
    (schema name, binding digest, implementation pins) are ignored exactly
    as the existing snapshot ignores collector provenance; the payload is
    revalidated by the v2 evaluator so count identities, fractions and
    missingness cannot drift. A claimed qualification is rejected.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 paired consistency evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 paired consistency claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v2 paired consistency evidence lacks counts or values")
    report = {
        "schema": paired_consistency.SCHEMA,
        "policy": paired_consistency.POLICY,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "policy" in evidence and evidence["policy"] != paired_consistency.POLICY:
        raise ValueError("v2 paired consistency policy differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v2 paired consistency proof denominator differs")
    paired_consistency.validate(report)
    return report


def _v2_paired_consistency_stage_values(stages):
    """Flatten validated v2 paired-consistency evidence; return values and denominators.

    ``stages`` maps a production stage name to v2 paired-consistency evidence
    or None. None is a missing artifact, never zero. Every present report must
    share one pair denominator, because each stage scores the identical
    original-pair sample.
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
        if evidence is None:
            for key in V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v2_paired_consistency_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            values[f"{name}_{key}"] = report["values"][key]
    if len(denominators) > 1:
        raise ValueError("v2 paired-consistency stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_paired_consistency_snapshot_values(stages):
    """Map v2 paired-consistency evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to a validated-shape v2
    paired-consistency report or proof, or None when that stage's v2 artifact
    is absent. Returns ``{stage_<key>: value-or-None}`` for every key in
    ``V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS``. None means missing or undefined
    evidence and stays distinct from a measured zero. This mapping is
    additive to, never a replacement for, the frozen v1 snapshot keys and the
    v2 k-mer keys.
    """
    return _v2_paired_consistency_stage_values(stages)[0]



def _v2_continuity_report(evidence):
    """Validate v2 continuity support evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Provenance fields owned by the v2 proof family
    (schema name, binding digest, implementation pins) are ignored exactly
    as the existing snapshot ignores collector provenance; the payload is
    revalidated by the v2 evaluator so count identities, fractions and
    missingness cannot drift. A claimed qualification is rejected.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 continuity support evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 continuity support claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v2 continuity support evidence lacks counts or values")
    report = {
        "schema": continuity_support.SCHEMA,
        "policy": continuity_support.POLICY,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "policy" in evidence and evidence["policy"] != continuity_support.POLICY:
        raise ValueError("v2 continuity support policy differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v2 continuity support proof denominator differs")
    continuity_support.validate(report)
    return report


def _v2_continuity_stage_values(stages):
    """Flatten validated v2 continuity evidence; return values and denominators.

    ``stages`` maps a production stage name to v2 continuity evidence or
    None. None is a missing artifact, never zero. Every present report must
    share one pair denominator, because each stage scores the identical
    original-pair sample.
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
        if evidence is None:
            for key in V2_CONTINUITY_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v2_continuity_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in V2_CONTINUITY_SNAPSHOT_KEYS:
            values[f"{name}_{key}"] = report["values"][key]
    if len(denominators) > 1:
        raise ValueError("v2 continuity stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_continuity_snapshot_values(stages):
    """Map v2 continuity evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to a validated-shape v2
    continuity report or proof, or None when that stage's v2 artifact is
    absent. Returns ``{stage_<key>: value-or-None}`` for every key in
    ``V2_CONTINUITY_SNAPSHOT_KEYS``. None means missing or undefined
    evidence and stays distinct from a measured zero. This mapping is
    additive to, never a replacement for, the frozen v1 snapshot keys and
    the v2 k-mer keys.
    """
    return _v2_continuity_stage_values(stages)[0]


def describe_v2_likelihood_policy():
    """Human-readable v2 likelihood extension; a diagnostic, never a gate.

    Describes the promoted v2 values combining the experimental exact
    fixed-prior evaluator (``read_metrics_exact_factorized``) and the
    abundance-weighted evaluator (``read_metrics_abundance_mle``). It is
    additive to the frozen v1 policy and to every other v2 extension; the
    values are never combined into a composite and none is a qualification
    input. The seeded v1 upper bound remains the only likelihood in the
    frozen v1 keys; the exact value here is the untruncated marginal, the
    fitted value is an in-sample numerical optimum with an explicit gap
    certificate, and the cross-fitted value is scored out-of-fold. None of
    the three is an exact real-arithmetic proof, and the cross-fitted value
    is not a held-out assembly test because the assembly itself may have
    used the reads.
    """
    shared = {
        "model": (
            "fixed finite substitution-only model with quality-dependent "
            "errors, fixed 1% uniform noise, and pure-noise fallback; exact "
            "sums every feasible fragment in log space while abundance fits "
            "nonnegative simplex weights on the same per-pair marginals"
        ),
        "evaluators": (
            "benchmarks/read_metrics_exact_factorized.py and "
            "benchmarks/read_metrics_abundance_mle.py"
        ),
        "min_pairs_note": (
            "denominator is all sampled original pairs in the shared "
            "deterministic bottom-k sample (at most max_pairs); native and "
            "final stages share the identical sample"
        ),
        "limitation": (
            "read-only likelihood does not establish phase, a unique "
            "molecule or a haplotype; duplicate contigs earn no reward; "
            "uncertified fits and budget refusals are unavailable, never "
            "zero; ordinary floating-point arithmetic, not exact real "
            "arithmetic"
        ),
    }
    return {
        "exact_schema": exact_likelihood.SCHEMA,
        "abundance_schema": abundance_likelihood.SCHEMA,
        "abundance_model": abundance_likelihood.MODEL,
        "config": asdict(Config()),
        "metrics": {
            "exact_mean_pair_nll": {
                "unit": "nats / pair",
                "direction": "lower",
                "denominator": "all sampled original pairs",
                "missing": (
                    "unavailable with no sampled pairs, unverified source, "
                    "or exact computation budget exceeded; zero is never "
                    "emitted"
                ),
                **shared,
            },
            "abundance_fitted_mean_pair_nll": {
                "unit": "nats / pair",
                "direction": "lower",
                "denominator": "all sampled original pairs",
                "missing": (
                    "unavailable for missing source, no pairs, matrix or "
                    "cell budget refusal, or uncertified numerical "
                    "optimization; zero is never emitted"
                ),
                **shared,
            },
            "abundance_cross_fitted_mean_pair_nll": {
                "unit": "nats / pair",
                "direction": "lower",
                "denominator": "all sampled original pairs",
                "missing": (
                    "unavailable for missing source, fewer than two pairs, "
                    "budget refusal, or any uncertified training fold; "
                    "zero is never emitted; not a held-out assembly test"
                ),
                **shared,
            },
        },
    }


def _canonical_config(config):
    """Return the canonical Config dict or raise on any drift."""
    if not isinstance(config, dict):
        raise ValueError("invalid likelihood configuration")
    try:
        parsed = Config(**config)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid likelihood configuration") from error
    if (config != asdict(parsed)
            or any(type(config[name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("likelihood configuration is not canonical")
    return parsed


def _check_sampling(sampling, pairs, max_pairs):
    if (not isinstance(sampling, dict)
            or set(sampling) != {"method", "original_pair_count"}
            or sampling["method"] != "bottom-k"
            or type(sampling["original_pair_count"]) is not int
            or sampling["original_pair_count"] < 0
            or pairs != min(max_pairs, sampling["original_pair_count"])):
        raise ValueError("invalid likelihood sampling record")


def _validate_exact_report(report):
    """Structural validation for the exact fixed-prior report."""
    if not isinstance(report, dict):
        raise ValueError("invalid exact likelihood evidence")
    if report.get("qualification_claim", False) is not False:
        raise ValueError("exact likelihood claims qualification")
    if report.get("schema") != exact_likelihood.SCHEMA:
        raise ValueError("exact likelihood schema differs from the evaluator")
    cfg = _canonical_config(report.get("config"))
    pairs = report.get("pairs")
    if type(pairs) is not int or pairs < 0 or pairs > cfg.max_pairs:
        raise ValueError("invalid exact likelihood pair denominator")
    status = report.get("exact_status")
    if status not in ("measured", "budget_exceeded", "no_reads"):
        raise ValueError("invalid exact likelihood status")
    value = report.get("exact_mean_pair_nll")
    if status == "measured":
        if (type(value) not in (float, int) or not math.isfinite(value)
                or value < 0):
            raise ValueError("invalid exact likelihood value")
    elif value is not None:
        raise ValueError("exact likelihood value must be missing when not measured")
    if "sampling" in report:
        _check_sampling(report["sampling"], pairs, cfg.max_pairs)
    return cfg, pairs


def _validate_abundance_report(report):
    """Structural validation for the abundance-weighted report."""
    if not isinstance(report, dict):
        raise ValueError("invalid abundance likelihood evidence")
    if report.get("qualification_claim", False) is not False:
        raise ValueError("abundance likelihood claims qualification")
    if report.get("schema") != abundance_likelihood.SCHEMA:
        raise ValueError("abundance likelihood schema differs from the evaluator")
    cfg = _canonical_config(report.get("config"))
    pairs = report.get("pairs")
    if type(pairs) is not int or pairs < 0 or pairs > cfg.max_pairs:
        raise ValueError("invalid abundance likelihood pair denominator")
    fitted = report.get("fitted")
    if not isinstance(fitted, dict):
        raise ValueError("abundance likelihood lacks a fitted summary")
    if fitted.get("status") not in ("fitted", "no_components", "no_reads"):
        raise ValueError("invalid abundance fitted status")
    mean_ll = fitted.get("mean_log_likelihood")
    if type(mean_ll) not in (float, int) or (
            pairs and not math.isfinite(mean_ll)):
        raise ValueError("invalid abundance fitted mean log likelihood")
    if fitted.get("status") == "fitted":
        if not isinstance(fitted.get("converged"), bool):
            raise ValueError("invalid abundance convergence flag")
        if fitted.get("optimum_status") not in (
                "certified_to_tolerance", "uncertified"):
            raise ValueError("invalid abundance optimum status")
    else:
        if ("converged" in fitted
                and not isinstance(fitted.get("converged"), bool)):
            raise ValueError("invalid abundance convergence flag")
        if ("optimum_status" in fitted
                and fitted.get("optimum_status") not in (
                    "certified_to_tolerance", "uncertified")):
            raise ValueError("invalid abundance optimum status")
    cross = report.get("cross_fitted")
    if cross is not None:
        if not isinstance(cross, dict):
            raise ValueError("invalid abundance cross-fitted summary")
        mean_held = cross.get("mean_held_out_log_likelihood")
        if (type(mean_held) not in (float, int)
                or not math.isfinite(mean_held)):
            raise ValueError("invalid abundance cross-fitted value")
        if not isinstance(cross.get("all_training_fits_converged"), bool):
            raise ValueError("invalid abundance cross-fit convergence flag")
    if "sampling" in report:
        _check_sampling(report["sampling"], pairs, cfg.max_pairs)
    return cfg, pairs


def _v2_likelihood_report(evidence):
    """Validate combined exact+abundance evidence and return canonical values.

    Accepts ``{"exact": exact_report_or_None,
    "abundance": abundance_report_or_None}`` plus an optional ``"sampling"``
    record. Provenance fields owned by a proof family (binding digests,
    implementation pins) are ignored after the denominator cross-check, but
    the two evaluator reports are structurally revalidated so count
    identities, NLL missingness and certification cannot drift. A claimed
    qualification is rejected. At least one sub-report must be present;
    absent components yield None values, never zero.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 likelihood evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 likelihood claims qualification")
    allowed = {"exact", "abundance", "sampling", "config", "pairs",
               "schema", "policy", "binding_sha256", "implementation",
               "provenance", "source", "stage", "status", "counts", "values"}
    unknown = set(evidence) - allowed
    if unknown:
        raise ValueError(f"unexpected v2 likelihood field {sorted(unknown)[0]!r}")
    exact = evidence.get("exact")
    abundance = evidence.get("abundance")
    if exact is None and abundance is None:
        raise ValueError("v2 likelihood evidence lacks exact and abundance")
    exact_cfg = exact_pairs = None
    abundance_cfg = abundance_pairs = None
    if exact is not None:
        exact_cfg, exact_pairs = _validate_exact_report(exact)
    if abundance is not None:
        abundance_cfg, abundance_pairs = _validate_abundance_report(abundance)
    cfgs = [c for c in (exact_cfg, abundance_cfg) if c is not None]
    if len(cfgs) == 2 and asdict(cfgs[0]) != asdict(cfgs[1]):
        raise ValueError("exact and abundance configs differ; use one shared sample")
    cfg = cfgs[0]
    pair_sets = {p for p in (exact_pairs, abundance_pairs) if p is not None}
    if len(pair_sets) > 1:
        raise ValueError("exact/abundance pair denominators differ; use one shared pair sample")
    pairs = next(iter(pair_sets))
    if type(evidence.get("config"), dict) if "config" in evidence else False:
        if evidence["config"] != asdict(cfg):
            raise ValueError("v2 likelihood config differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != pairs:
        raise ValueError("v2 likelihood proof denominator differs")
    if "counts" in evidence:
        counts = evidence["counts"]
        if not isinstance(counts, dict) or counts.get("pairs") != pairs:
            raise ValueError("v2 likelihood proof denominator differs")
    if "sampling" in evidence:
        _check_sampling(evidence["sampling"], pairs, cfg.max_pairs)
    values = dict.fromkeys(V2_LIKELIHOOD_SNAPSHOT_KEYS)
    if exact is not None:
        if exact.get("exact_status") == "measured":
            values["exact_mean_pair_nll"] = float(exact["exact_mean_pair_nll"])
        else:
            values["exact_mean_pair_nll"] = None
    else:
        values["exact_mean_pair_nll"] = None
    if abundance is not None:
        fitted = abundance["fitted"]
        if ((fitted.get("status") == "fitted" and fitted.get("converged")
                and fitted.get("optimum_status") == "certified_to_tolerance"
                and math.isfinite(fitted["mean_log_likelihood"]))
                or (fitted.get("status") == "no_components"
                    and pairs > 0
                    and math.isfinite(fitted["mean_log_likelihood"]))):
            nll = -float(fitted["mean_log_likelihood"])
            values["abundance_fitted_mean_pair_nll"] = nll if nll >= 0 else None
            if values["abundance_fitted_mean_pair_nll"] is None:
                raise ValueError("invalid abundance fitted value")
        else:
            values["abundance_fitted_mean_pair_nll"] = None
        cross = abundance.get("cross_fitted")
        if (isinstance(cross, dict) and cross.get("all_training_fits_converged")
                and math.isfinite(cross["mean_held_out_log_likelihood"])):
            nll = -float(cross["mean_held_out_log_likelihood"])
            values["abundance_cross_fitted_mean_pair_nll"] = nll if nll >= 0 else None
            if values["abundance_cross_fitted_mean_pair_nll"] is None:
                raise ValueError("invalid abundance cross-fitted value")
        else:
            values["abundance_cross_fitted_mean_pair_nll"] = None
    else:
        values["abundance_fitted_mean_pair_nll"] = None
        values["abundance_cross_fitted_mean_pair_nll"] = None
    if "values" in evidence and evidence["values"] != values:
        raise ValueError("v2 likelihood proof values differ")
    return {"counts": {"pairs": pairs}, "values": values}


def _v2_likelihood_stage_values(stages):
    """Flatten validated v2 likelihood evidence; return values and denominators.

    ``stages`` maps a production stage name to v2 likelihood evidence or
    None. None is a missing artifact, never zero. Every present report must
    share one pair denominator, because each stage scores the identical
    original-pair sample.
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
        if evidence is None:
            for key in V2_LIKELIHOOD_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v2_likelihood_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in V2_LIKELIHOOD_SNAPSHOT_KEYS:
            values[f"{name}_{key}"] = report["values"][key]
    if len(denominators) > 1:
        raise ValueError("v2 likelihood stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_likelihood_snapshot_values(stages):
    """Map v2 likelihood evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to a validated-shape v2
    likelihood evidence bundle or None when that stage's v2 artifact is
    absent. Returns ``{stage_<key>: value-or-None}`` for every key in
    ``V2_LIKELIHOOD_SNAPSHOT_KEYS``. None means missing, refused or
    uncertified evidence and stays distinct from a measured zero. This
    mapping is additive to, never a replacement for, the frozen v1 snapshot
    keys and every other v2 extension.
    """
    return _v2_likelihood_stage_values(stages)[0]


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


def snapshot_values(
    stages, include_v2=False, include_v2_continuity=False,
    include_v2_paired_consistency=False, include_v2_likelihood=False,
):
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
    a record may carry ``"v2"`` evidence (a v2 k-mer support report or proof)
    and the V2_SNAPSHOT_KEYS appear as ``{stage}_{key}``. An absent v2
    artifact defaults to None, never zero, so old snapshots stay readable;
    the default False keeps the frozen v1 mapping byte-identical. Present v2
    evidence must share the v1 pair denominator and one denominator across
    stages.

    With ``include_v2_continuity=True`` the additive v2 continuity
    extension is flattened independently: a record may carry
    ``"v2_continuity"`` evidence (a v2 continuity support report or proof)
    and the V2_CONTINUITY_SNAPSHOT_KEYS appear as ``{stage}_{key}``. An
    absent artifact defaults to None, never zero; all flags default to
    False so the frozen v1 mapping and the v2 k-mer mapping stay
    byte-identical unless explicitly requested. Present continuity evidence
    must share the v1 pair denominator and one denominator across stages.

    With ``include_v2_paired_consistency=True`` the additive v2 paired-
    consistency extension is flattened independently: a record may carry
    ``"v2_paired_consistency"`` evidence (a v2 paired-consistency report or
    proof) and the V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS appear as
    ``{stage}_{key}``. An absent artifact defaults to None, never zero;
    all flags default to False so the frozen v1 mapping and the v2 k-mer
    mapping stay byte-identical unless explicitly requested. Present paired-
    consistency evidence must share the v1 pair denominator and one
    denominator across stages.

    With ``include_v2_likelihood=True`` the additive v2 likelihood
    extension is flattened independently: a record may carry
    ``"v2_likelihood"`` evidence (a combined exact+abundance bundle) and
    the V2_LIKELIHOOD_SNAPSHOT_KEYS appear as ``{stage}_{key}``. An absent
    artifact defaults to None, never zero; all flags default to False so
    every earlier mapping stays byte-identical unless explicitly requested.
    Present likelihood evidence must share the v1 pair denominator and one
    denominator across stages. Budget refusals and uncertified fits are
    missing, never zero.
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
            if include_v2_continuity and record.get("v2_continuity") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v2 continuity evidence")
            if include_v2_paired_consistency and record.get("v2_paired_consistency") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v2 paired-consistency evidence")
            if include_v2_likelihood and record.get("v2_likelihood") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v2 likelihood evidence")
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
    if include_v2_continuity:
        extra, continuity_denominators = _v2_continuity_stage_values(
            {name: record.get("v2_continuity") for name, record in stages.items()}
        )
        if continuity_denominators and not continuity_denominators <= denominators:
            raise ValueError("v2 continuity stage denominator differs from the v1 shared sample")
        values.update(extra)
    if include_v2_paired_consistency:
        extra, pc_denominators = _v2_paired_consistency_stage_values(
            {name: record.get("v2_paired_consistency") for name, record in stages.items()}
        )
        if pc_denominators and not pc_denominators <= denominators:
            raise ValueError("v2 paired-consistency stage denominator differs from the v1 shared sample")
        values.update(extra)
    if include_v2_likelihood:
        extra, lk_denominators = _v2_likelihood_stage_values(
            {name: record.get("v2_likelihood") for name, record in stages.items()}
        )
        if lk_denominators and not lk_denominators <= denominators:
            raise ValueError("v2 likelihood stage denominator differs from the v1 shared sample")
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
