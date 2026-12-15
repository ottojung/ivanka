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
from benchmarks import read_metrics_paired_consistency_v3 as paired_consistency_v3
from benchmarks import read_metrics_paired_refinement as paired_refinement
from benchmarks import read_metrics_paired_representation as paired_representation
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
V2_SNAPSHOT_KEYS = (
    "molecule_kmer_recall",
    "molecule_kmer_precision",
    "assembly_kmer_observed_fraction",
    "read_kmer_reliable_fraction",
)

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

# Additive v3 paired-consistency readback: the explicit physical-placement
# revision of the same four values plus the representation count that makes
# mirrored duplicates visible. Keys are namespaced with a v3_ prefix so a
# mapping that requests both versions keeps each value instead of silently
# overwriting the version 2 identity. Missing stays distinct from zero.
V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS = (
    "v3_joint_placement_fraction",
    "v3_unique_placement_fraction",
    "v3_ambiguous_placement_fraction",
    "v3_mate_concordant_fraction",
    "v3_placement_representations",
)

# Additive v2 exact-likelihood extension, separate from the v1 keys and the
# three support extensions above: the exact fixed-prior likelihood has its
# own evaluator report and publication proof family, so its evidence rides
# on a distinct record slot ("v2_likelihood") behind its own opt-in flag.
# The bare metric name is defined once by the proof family
# (assembler_bench.exact_likelihood.METRIC); it is repeated literally here
# because importing that publication module at module scope would close an
# import cycle through read_metrics_publication. Missing stays distinct
# from zero.
V2_LIKELIHOOD_SNAPSHOT_KEYS = ("exact_mean_pair_nll",)

# Additive v2 abundance-likelihood extension, separate from the v1 keys, the
# three support extensions and the fixed-prior likelihood above: fitted
# contig weights have their own evaluator report and publication proof
# family, so its evidence rides on a distinct record slot
# ("v2_abundance_likelihood") behind its own opt-in flag. The bare metric
# names are defined once by that proof family
# (assembler_bench.abundance_likelihood.FIT/HELD); they are repeated
# literally here because importing that publication module at module scope
# would close an import cycle through read_metrics_publication, exactly as
# for the fixed-prior slot above. The third key is the same-model
# uniform-weight value the proof family already validates as a bound (the
# proof field ``uniform_nll``; the evaluator field
# ``uniform_same_model_mean_log_likelihood``): fixed equal weights need no
# fit, so it is published for every completed calculation, here and by the
# proof family as a metric. Missing stays distinct from zero.
_V2_ABUNDANCE_UNIFORM_KEY = "abundance_uniform_mean_pair_nll"
V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS = (
    "abundance_fitted_mean_pair_nll",
    "abundance_cross_fitted_mean_pair_nll",
    _V2_ABUNDANCE_UNIFORM_KEY,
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
    ``read-metrics-kmer-support`` evaluator (v3 reports, retained v2
    reports read identically at the value layer). It is additive to the
    frozen v1 policy above; the two are never combined into a composite
    and neither is a qualification input.
    """
    shared = {
        "model": (
            "exact set fraction, not a likelihood and not a fitted "
            "heuristic; ambiguous windows are excluded from word sets and "
            "counted separately; contigs shorter than k contribute no "
            "k-mer but are counted so a short-only assembly differs from "
            "an empty one"
        ),
        "evaluator": "benchmarks/read_metrics_kmer_support.py",
        "min_pairs_note": (
            "production reliability is k=31 canonical strand-aware k-mers, "
            "Phred >=15 throughout, at least min_pairs=3 distinct original "
            "molecules (exact duplicate pairs collapse to one molecule); "
            "the report's own config carries the exact values"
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
                    "least 3 distinct original molecules at Q15 throughout "
                    "for k=31 (exact duplicate pairs collapse to one "
                    "molecule)"
                ),
                "missing": (
                    "unavailable with no sampled pairs, no usable read "
                    "k-mers, or no reliable read k-mers; zero means no "
                    "reliable read k-mer was recovered"
                ),
                **shared,
            },
            "molecule_kmer_precision": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "distinct canonical ACGT assembly 31-mers "
                    "(short contigs contribute no 31-mer)"
                ),
                "missing": (
                    "unavailable with no sampled pairs, no usable read "
                    "k-mers, no reliable read k-mers, or an empty assembly "
                    "denominator; zero means no assembly k-mer was "
                    "supported by a reliable read k-mer"
                ),
                **shared,
            },
            "assembly_kmer_observed_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "distinct canonical ACGT assembly 31-mers "
                    "(short contigs contribute no 31-mer)"
                ),
                "missing": (
                    "unavailable with no sampled pairs, no usable read "
                    "k-mers, or an empty assembly denominator; zero means no "
                    "assembly k-mer was observed in the sampled reads. "
                    "Unlike precision it needs no reliable word: an assembly "
                    "k-mer seen below the reliability threshold is observed "
                    "(low depth), not absent"
                ),
                **shared,
            },
            "read_kmer_reliable_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": "distinct observed canonical ACGT read k-mers",
                "missing": (
                    "unavailable with no sampled pairs or no usable read "
                    "k-mers; zero means no observed read k-mer reached the "
                    "reliability threshold of 3 distinct molecules. Unlike "
                    "recall, precision and the observed fraction it is "
                    "assembly-independent: an empty assembly denominator "
                    "does not make it missing, and low-depth read words are "
                    "below threshold, not absent. Minimum read support is "
                    "the report's own min_pairs distinct molecules (exact "
                    "duplicate pairs collapse to one molecule)"
                ),
                **shared,
            },
        },
    }


def describe_v2_continuity_policy():
    """Human-readable v2 continuity extension; a diagnostic, never a gate.

    Describes the promoted continuity values from the experimental
    ``read-metrics-continuity-support-v3`` evaluator (retained v2 reports
    keep their own schema). It is additive to the frozen v1 policy and to
    the v2 k-mer extension above; the three are never combined into a
    composite and none is a qualification input. Read-only links do not
    establish long-range phase across repeats or variants; that limitation
    is documented, not solved, here.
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
            "the longest segment and the fractions, never alone"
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
                    "total and the three coverage values"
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
            "junction_supported_fraction": {
                "unit": "fraction",
                "direction": "higher",
                "denominator": (
                    "distinct reliable-link junctions / distinct junctions "
                    "between two reliable assembly k-mers, each junction "
                    "identified by its canonical spanning (k+1)-mer"
                ),
                "missing": (
                    "unavailable when no junction between two reliable "
                    "assembly k-mers is observed (empty assembly, no "
                    "reliable k-mer, or no adjacency); a measured zero "
                    "means at least one junction was observed and none was "
                    "read-link supported; retained v2 evidence has no "
                    "junction value and maps to unavailable, never zero"
                ),
                **shared,
            },
        },
    }


def _require_support_count_contract(report, family):
    """Re-check documented count identities omitted by pinned evaluators.

    The k-mer and continuity evaluator files are pinned by their proof
    families' SCIENCE digests, so their public validators cannot be tightened
    for retained proofs without a versioned science revision.  These
    identities follow from how each evaluator builds its counts, and a
    genuine report always satisfies them; the snapshot boundary re-checks
    them exactly as it already re-checks sampling and configuration
    canonicality.  Rejecting an impossible report changes no value, schema,
    proof or policy.
    """
    counts = report["counts"]
    pairs = counts["pairs"]
    if counts["adapter_trimmed_mates"] > 2 * pairs:
        raise ValueError(f"{family} adapter trim count exceeds sampled mates")
    if pairs == 0 and counts.get("read_rejected_windows", 0):
        raise ValueError(f"{family} no-read sample rejects read windows")
    if family == "k-mer":
        contigs = counts.get("assembly_contigs")
        short = counts.get("assembly_short_contigs")
        if (contigs is not None and short is not None and contigs > short
                and not (counts["assembly_kmers"]
                         or counts["assembly_ambiguous_windows"])):
            raise ValueError("k-mer non-short assembly contig has no window")
    elif family == "continuity":
        supported = counts["supported_assembly_kmers"]
        if (counts["covered_reliable_read_kmers"] != supported
                or counts["credited_novel_kmers"] != supported):
            raise ValueError(
                "continuity supported assembly k-mers differ from credit")
    elif family == "paired":
        if counts["mate_concordant_pairs"] != (
                counts["placed_pairs"] + counts["same_strand_only_pairs"]
                + counts["insert_incompatible_pairs"]):
            raise ValueError("paired mate concordance differs from its classes")
        problems = paired_representation.representation_violations(counts)
        if problems:
            raise ValueError(problems[0])
    else:
        raise ValueError("unknown support count family")


def _v2_report(evidence):
    """Validate v2/v3 k-mer support evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Retained v2 reports validate under the v2 schema with
    all-absent strata when pairs exist but no read word is usable; current
    v3 reports validate under the v3 schema with unavailable strata there
    and distinct-contig counts. Provenance fields owned by the v2 proof family
    (schema name, binding digest, implementation pins) are ignored exactly
    as the existing snapshot ignores collector provenance; the payload is
    revalidated by the evaluator so count identities, fractions and
    missingness cannot drift. A claimed qualification is rejected.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 k-mer support evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 k-mer support claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v2 k-mer support evidence lacks counts or values")
    is_v3 = "assembly_contigs" in counts
    is_proof_payload = any(key in evidence for key in
                           ("binding_sha256", "implementation", "pairs"))
    if not is_proof_payload and ("schema" in evidence or "policy" in evidence):
        schema = evidence.get("schema", kmer_support.SCHEMA if is_v3
                              else kmer_support.V2_SCHEMA)
        policy = evidence.get("policy", kmer_support.POLICY if is_v3
                              else kmer_support.V2_POLICY)
        if is_v3 and (schema != kmer_support.SCHEMA
                      or policy != kmer_support.POLICY):
            raise ValueError("v2 k-mer support policy differs from the evaluator")
        if not is_v3 and (schema != kmer_support.V2_SCHEMA
                          or policy != kmer_support.V2_POLICY):
            raise ValueError("v2 k-mer support policy differs from the evaluator")
    else:
        schema = kmer_support.SCHEMA if is_v3 else kmer_support.V2_SCHEMA
        policy = kmer_support.POLICY if is_v3 else kmer_support.V2_POLICY
    report = {
        "schema": schema,
        "policy": policy,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v2 k-mer support proof denominator differs")
    kmer_support.validate(report)
    # Mirror the sampling and configuration canonicality that the continuity
    # and paired-consistency validators enforce inside their evaluators.
    # The k-mer evaluator file is pinned by the v2 proof family's SCIENCE
    # digest, so retained proofs must keep validating byte-for-byte; the
    # snapshot boundary is where a sampling record that disagrees with the
    # pair denominator, or a mistyped configuration value that merely
    # compares equal to the canonical one, fails closed instead.
    if any(type(report["config"][name]) is not type(value)
           for name, value in asdict(Config()).items()):
        raise ValueError("v2 k-mer support configuration is not canonical")
    if "sampling" in report:
        original = report["sampling"]["original_pair_count"]
        if counts["pairs"] != min(report["config"]["max_pairs"], original):
            raise ValueError("v2 k-mer support sampling record differs from sample")
    _require_support_count_contract(report, "k-mer")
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


def describe_v3_paired_consistency_policy():
    """Human-readable v3 paired-consistency extension; a diagnostic, never a gate.

    Describes the explicit v3 physical-placement readback from the
    experimental ``read-metrics-paired-consistency-v3`` evaluator. It is
    additive to the frozen v1 policy, the v2 k-mer extension and the v2
    paired-consistency policy above; none is combined into a composite and
    none is a qualification input. Read-only placement does not establish
    phase, a unique molecule or a haplotype.
    """
    shared = {
        "model": (
            "exact physical joint inward placement count per distinct "
            "original molecule: one physical placement is identified by its "
            "canonical assembly sequence and fragment interval on the "
            "canonical strand, so opposite-strand representations of one "
            "locus count once; left mate forward and reverse-complemented "
            "right mate on the same canonical strand, fragment length "
            "inside the configured insert bounds and at least the longer "
            "mate; overlap allowed; every physical placement enumerated, "
            "never a single best mapping; exact matching is a conservative "
            "lower bound, not a fitted heuristic"
        ),
        "evaluator": "benchmarks/read_metrics_paired_consistency_v3.py",
        "min_pairs_note": (
            "denominator is distinct original molecules (exact duplicate "
            "trimmed pairs collapse to one molecule; both mates and "
            "qualities included); no minimum read support beyond the shared "
            "sample is introduced"
        ),
        "limitation": (
            "read-only placement does not establish phase, a unique "
            "molecule or a haplotype; exact matching can miss a correct "
            "molecule when sequencing errors remove the exact relation; "
            "the tolerant v1 seeded diagnostic remains the error-tolerant "
            "view; an assembly sequence equal to its own reverse complement "
            "cannot distinguish one locus from a tandem repeat, so the "
            "conservative choice keeps such a pair ambiguous"
        ),
    }
    return {
        "schema": paired_consistency_v3.SCHEMA,
        "policy": paired_consistency_v3.POLICY,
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
            "placement_representations": {
                "unit": "count",
                "direction": "unspecified",
                "denominator": "counted strand representations",
                "missing": (
                    "a measured zero means no pair was represented, "
                    "including a no-read sample; unavailable only when the "
                    "measurement is absent"
                ),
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
    # Mirror the configuration canonicality that the continuity validator
    # enforces inside its evaluator and that the k-mer snapshot boundary
    # enforces in _v2_report. The paired-consistency evaluator file is
    # pinned by the v2 proof family's SCIENCE digest, so retained proofs
    # must keep validating byte-for-byte; the snapshot boundary is where a
    # mistyped configuration value that merely compares equal to the
    # canonical one fails closed instead. Sampling identity already holds
    # via the evaluator's own sampling record check, so only the type
    # binding is added here.
    if any(type(report["config"][name]) is not type(value)
           for name, value in asdict(Config()).items()):
        raise ValueError("v2 paired consistency configuration is not canonical")
    _require_support_count_contract(report, "paired")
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



def _v3_paired_consistency_report(evidence):
    """Validate v3 paired-consistency evidence and return its canonical report.

    Accepts either a raw v3 evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Provenance fields owned by the proof family are
    ignored exactly as the existing snapshot ignores collector provenance;
    the payload is revalidated by the v3 evaluator so count identities,
    fractions and missingness cannot drift. A claimed qualification is
    rejected. A relabelled version 2 report lacks
    ``placement_representations`` and fails closed.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v3 paired consistency evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v3 paired consistency claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v3 paired consistency evidence lacks counts or values")
    report = {
        "schema": paired_consistency_v3.SCHEMA,
        "policy": paired_consistency_v3.POLICY,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "policy" in evidence and evidence["policy"] != paired_consistency_v3.POLICY:
        raise ValueError("v3 paired consistency policy differs from the evaluator")
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v3 paired consistency proof denominator differs")
    paired_consistency_v3.validate(report)
    # Mirror the configuration canonicality enforced for the v2 slot: a
    # mistyped value that merely compares equal to the canonical one fails
    # closed at this boundary.
    if any(type(report["config"][name]) is not type(value)
           for name, value in asdict(Config()).items()):
        raise ValueError("v3 paired consistency configuration is not canonical")
    _require_support_count_contract(report, "paired")
    return report


def _require_paired_v3_refines_v2(label, v2_report, v3_report):
    """Check that v3 is the documented refinement of v2 for one assembly.

    Version 3 only collapses mirrored representations of one physical
    placement. It therefore keeps the sampled pairs, molecule identity,
    ambiguity classification, placed-pair classification, mate concordance
    and every unplaced reason class, can only move a pair from ambiguous to
    unique, and never changes the joint or mate-concordant fraction. The
    relation is shared verbatim with the publication projection. Any other
    relation means the two slots do not describe the same assembly, so the
    readback fails closed instead of combining them.
    """
    problems = paired_refinement.refinement_violations(v2_report, v3_report)
    if problems:
        raise ValueError(
            f"{label} paired-consistency v3 does not refine v2: {problems[0]}")


def _check_paired_versions_agree(label, v2_evidence, v3_evidence):
    """Cross-check one v2/v3 evidence pair when both slots are present."""
    if v2_evidence is None or v3_evidence is None:
        return
    _require_paired_v3_refines_v2(
        label,
        _v2_paired_consistency_report(v2_evidence),
        _v3_paired_consistency_report(v3_evidence),
    )


def _v3_paired_consistency_stage_values(stages):
    """Flatten validated v3 paired-consistency evidence; return values and denominators.

    ``stages`` maps a production stage name to v3 paired-consistency evidence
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
            for key in V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v3_paired_consistency_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in paired_consistency_v3.VALUES:
            values[f"{name}_v3_{key}"] = report["values"][key]
        values[f"{name}_v3_placement_representations"] = (
            report["counts"]["placement_representations"])
    if len(denominators) > 1:
        raise ValueError("v3 paired-consistency stage denominators differ; use one shared pair sample")
    return values, denominators


def v3_paired_consistency_snapshot_values(stages):
    """Map v3 paired-consistency evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to a validated-shape v3
    paired-consistency report or proof, or None when that stage's v3 artifact
    is absent. Returns ``{stage_v3_<key>: value-or-None}`` for every key in
    ``V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS``. The four fractions are None for a
    missing artifact or a no-read sample and are measured zeros for an empty
    assembly with reads; ``placement_representations`` is an integer count
    that is zero when no pair was represented and None only when the artifact
    is absent. This mapping is additive to, never a replacement for, the
    frozen v1 snapshot keys and the v2 families.
    """
    return _v3_paired_consistency_stage_values(stages)[0]



def _v2_continuity_report(evidence):
    """Validate v2/v3 continuity support evidence and return its canonical report.

    Accepts either a raw evaluator report or a stage proof payload
    (``status``, ``counts``, ``values`` plus optional config, sampling and
    provenance keys). Retained v2 evidence validates under the v2 schema
    without a junction value; current v3 evidence carries the junction
    fraction. Provenance fields owned by the proof family (schema name,
    binding digest, implementation pins) are ignored exactly as the existing
    snapshot ignores collector provenance; the payload is revalidated by the
    evaluator so count identities, fractions and missingness cannot drift.
    A claimed qualification is rejected.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 continuity support evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 continuity support claims qualification")
    counts, values = evidence.get("counts"), evidence.get("values")
    if not isinstance(counts, dict) or not isinstance(values, dict):
        raise ValueError("v2 continuity support evidence lacks counts or values")
    if evidence.get("policy") is not None:
        policy = evidence["policy"]
    elif "observed_junctions" in counts or "junction_supported_fraction" in values:
        policy = continuity_support.POLICY
    else:
        policy = continuity_support.HISTORICAL_POLICY
    if policy == continuity_support.POLICY:
        schema = continuity_support.SCHEMA
    elif policy == continuity_support.V2_POLICY:
        schema = continuity_support.V2_SCHEMA
    else:
        raise ValueError("v2 continuity support policy differs from the evaluator")
    is_proof_payload = any(key in evidence for key in
                           ("binding_sha256", "implementation", "pairs"))
    if (not is_proof_payload and evidence.get("schema") is not None
            and evidence["schema"] != schema):
        raise ValueError("v2 continuity support schema differs from its policy")
    report = {
        "schema": schema,
        "policy": policy,
        "qualification_claim": False,
        "config": evidence.get("config", asdict(Config())),
        "status": evidence.get("status"),
        "counts": counts,
        "values": values,
    }
    if "sampling" in evidence:
        report["sampling"] = evidence["sampling"]
    if "pairs" in evidence and evidence["pairs"] != counts.get("pairs"):
        raise ValueError("v2 continuity support proof denominator differs")
    continuity_support.validate(report)
    _require_support_count_contract(report, "continuity")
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
            # Retained v2 evidence predates the junction value; it is
            # unavailable (None), never a measured zero.
            values[f"{name}_{key}"] = report["values"].get(key)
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
    """Human-readable v2 exact-likelihood extension; a diagnostic, never a gate.

    Describes the exact fixed-prior pair marginal already published by the
    ``exact-fixed-prior-pair-marginal-v1`` proof family. It is additive to
    the frozen v1 policy and to the v2 support extensions above; none is
    combined into a composite and none is a qualification input.
    """
    from benchmarks.assembler_bench import exact_likelihood as evidence
    return {
        "schema": evidence.SCHEMA,
        "policy": evidence.POLICY,
        "config": asdict(Config()),
        "metrics": {
            "exact_mean_pair_nll": {
                "unit": "nats / pair",
                "direction": "lower",
                "denominator": (
                    "all sampled original pairs in the shared deterministic "
                    "bottom-k sample; the stage must agree with the v1 pair "
                    "sample"
                ),
                "missing": (
                    "unavailable when the source is missing or unverified, "
                    "there are no sampled pairs, or the exact computation "
                    "budget is exceeded; missing is distinct from zero"
                ),
                "model": (
                    "fixed uniform viable distinct-contig, fragment and "
                    "strand prior; observed read lengths conditioned on; "
                    "Phred substitution errors with Q clamped to [2,60], N "
                    "observed bases marginalized and ambiguous expected "
                    "bases emitting uniform ACGT; fixed 1% independent "
                    "uniform noise component for unmapped or foreign pairs; "
                    "empty or nonviable assemblies use the pure-noise "
                    "model; exact reverse-complement duplicates collapse"
                ),
                "evaluator": "benchmarks/read_metrics_exact_factorized.py",
                "evidence": (
                    "an exact likelihood evaluator report or its "
                    "Otto-signed publication proof payload under the "
                    "record slot v2_likelihood; provenance fields owned by "
                    "the proof family are ignored and the scientific "
                    "payload is revalidated here"
                ),
                "limitation": (
                    "ordinary floating-point arithmetic, not exact real "
                    "arithmetic; fixed prior and noise, with no fitted "
                    "abundance, insert-size, indel or coverage-bias model; "
                    "the abundance-fitted and cross-fitted mixture values "
                    "are a separate model family and are wired only through "
                    "the v2_abundance_likelihood slot, not here"
                ),
            },
        },
    }


def _v2_likelihood_finite(value):
    """Finite numeric check that refuses an oversized integer instead of raising."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _v2_likelihood_proof(proof):
    """Validate one exact-likelihood proof payload; return status, pairs, value.

    The snapshot has no v1 base proof to rebind, so the proof family's
    binding digest, implementation pins and schema name are checked only
    for shape and ignored as provenance, exactly as the other v2
    extensions ignore collector provenance. The status/value/pair/budget
    identities are revalidated, and a budget retry must reconstruct the
    exact prior refusal it upgraded.
    """
    from benchmarks.assembler_bench import exact_likelihood as evidence
    retry = proof.get("schema") == evidence.RETRY_SCHEMA
    expected = evidence.PROOF_KEYS | ({"prior_refusal"} if retry else set())
    if set(proof) != expected:
        raise ValueError("invalid v2 likelihood proof shape")
    if proof.get("policy") != evidence.POLICY:
        raise ValueError("v2 likelihood policy differs from the proof family")
    binding = proof.get("binding_sha256")
    if (not isinstance(binding, str) or len(binding) != 64
            or not set(binding) <= set("0123456789abcdef")):
        raise ValueError("invalid v2 likelihood binding")
    implementation = proof.get("implementation")
    if (not isinstance(implementation, dict) or not implementation
            or not all(isinstance(key, str) and isinstance(value, str)
                       for key, value in implementation.items())):
        raise ValueError("invalid v2 likelihood implementation pins")
    budget = evidence.RETRY_CELL_BUDGET if retry else evidence.CELL_BUDGET
    if type(proof.get("cell_budget")) is not int or proof["cell_budget"] != budget:
        raise ValueError("v2 likelihood cell budget differs from the proof family")
    charged = proof.get("charged_cells")
    if type(charged) is not int or charged < 0:
        raise ValueError("invalid v2 likelihood charged cells")
    n = proof.get("pairs")
    if type(n) is not int or n < 0:
        raise ValueError("invalid v2 likelihood pair denominator")
    if retry:
        prior = proof["prior_refusal"]
        if not evidence.is_budget_retry(prior, proof):
            raise ValueError("invalid v2 likelihood budget retry history")
        _v2_likelihood_proof(prior)
    status, value = proof.get("status"), proof.get("value")
    if status == "measured":
        if (n <= 0 or charged > budget or not _v2_likelihood_finite(value)
                or value < 0):
            raise ValueError("invalid v2 likelihood measurement")
    elif status == "budget_exceeded":
        if not (n > 0 and value is None and charged > budget):
            raise ValueError("invalid v2 likelihood budget refusal")
    elif status == "no_reads":
        if not (not retry and n == 0 and value is None and charged == 0):
            raise ValueError("invalid v2 likelihood missingness")
    else:
        raise ValueError("invalid v2 likelihood status")
    return status, n, value


def _v2_likelihood_evaluator(report):
    """Validate one exact-likelihood evaluator report; return status, pairs, value.

    Mirrors the publication validator's identities without the v1 base:
    canonical configuration, nonnegative counts, an explicit status for
    both the exact and seeded calculations, and a value only when the exact
    calculation completed inside its budget. The seeded value, when both
    are available, remains an upper bound on the exact one.
    """
    from benchmarks import read_metrics_exact_factorized as exact
    if report.get("schema") != exact.SCHEMA:
        raise ValueError("invalid v2 likelihood evaluator schema")
    raw_config = report.get("config")
    try:
        config = Config(**raw_config)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid v2 likelihood configuration") from error
    if (raw_config != asdict(config)
            or any(type(raw_config[name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("v2 likelihood configuration is not canonical")
    if report.get("qualification_claim") is not False:
        raise ValueError("v2 likelihood claims qualification")
    n, charged, budget = (report.get(name) for name in
                          ("pairs", "charged_cells", "cell_budget"))
    if not (type(n) is int and n >= 0 and type(charged) is int and charged >= 0
            and type(budget) is int and budget >= 0):
        raise ValueError("invalid v2 likelihood evaluator counts")
    if report.get("seeded_status") not in (
            "measured", "budget_exceeded", "no_reads", "not_requested"):
        raise ValueError("invalid v2 likelihood seeded status")
    status, value = report.get("exact_status"), report.get("exact_mean_pair_nll")
    if status == "measured":
        if (n <= 0 or charged > budget or not _v2_likelihood_finite(value)
                or value < 0):
            raise ValueError("invalid v2 likelihood evaluator measurement")
    elif status == "budget_exceeded":
        if not (n > 0 and value is None and charged > budget):
            raise ValueError("invalid v2 likelihood evaluator budget refusal")
    elif status == "no_reads":
        if not (n == 0 and value is None and charged == 0):
            raise ValueError("invalid v2 likelihood evaluator missingness")
    else:
        raise ValueError("invalid v2 likelihood evaluator status")
    upper = report.get("seeded_mean_pair_nll_upper_bound")
    if report["seeded_status"] == "measured":
        if n <= 0:
            raise ValueError("v2 likelihood seeded measurement without pairs")
        if not _v2_likelihood_finite(upper) or upper < 0:
            raise ValueError("v2 likelihood lacks a finite seeded upper bound")
        if value is not None and value > upper + 1e-8:
            raise ValueError("v2 likelihood exceeds the seeded upper bound")
    elif upper is not None:
        raise ValueError("v2 likelihood seeded bound without a measurement")
    return status, n, value


def _v2_likelihood_report(evidence):
    """Validate exact-likelihood evidence and return its canonical report.

    Accepts either the exact evaluator report or its publication proof
    payload. A claimed qualification is rejected; unknown schemas and
    malformed status/value combinations fail closed. The returned
    ``counts``/``values`` shape matches the other v2 extensions so the pair
    denominator and missingness rules are shared.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 likelihood evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 likelihood claims qualification")
    from benchmarks.assembler_bench import exact_likelihood as proof
    from benchmarks import read_metrics_exact_factorized as exact
    schema = evidence.get("schema")
    if schema in (proof.SCHEMA, proof.RETRY_SCHEMA):
        status, n, value = _v2_likelihood_proof(evidence)
    elif schema == exact.SCHEMA:
        status, n, value = _v2_likelihood_evaluator(evidence)
    else:
        raise ValueError("unknown v2 likelihood evidence schema")
    return {"status": status, "counts": {"pairs": n},
            "values": {"exact_mean_pair_nll": value}}


def _v2_likelihood_stage_values(stages):
    """Flatten validated v2 likelihood evidence; return values and denominators.

    ``stages`` maps a production stage name to exact-likelihood evidence or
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
    """Map v2 exact-likelihood evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to exact-likelihood evidence (an
    evaluator report or publication proof payload) or None when that
    stage's artifact is absent. Returns ``{stage_<key>: value-or-None}`` for
    every key in ``V2_LIKELIHOOD_SNAPSHOT_KEYS``. None means missing or
    refused evidence and stays distinct from a measured zero. This mapping
    is additive to, never a replacement for, the frozen v1 snapshot keys and
    the v2 support keys.
    """
    return _v2_likelihood_stage_values(stages)[0]


def describe_v2_abundance_likelihood_policy():
    """Human-readable v2 abundance-likelihood extension; a diagnostic, never a gate.

    Describes the abundance-fitted and cross-fitted pair marginals already
    published by the ``exact-component-abundance-mle-v1`` proof family, plus
    the same-model uniform-weight value that family already validates as the
    fitted value's bound. It is additive to the frozen v1 policy, the v2
    support extensions and the fixed-prior likelihood above; none is combined
    into a composite and none is a qualification input, and the fitted and
    fixed-prior families are different mixtures, so their values are never
    compared directly here.
    """
    from benchmarks.assembler_bench import abundance_likelihood as evidence
    shared = {
        "unit": "nats / pair",
        "direction": "lower",
        "denominator": (
            "all sampled original pairs in the shared deterministic "
            "bottom-k sample; the stage must agree with the v1 pair sample"
        ),
        "model": (
            "exact per-pair component marginals under the frozen emission "
            "model (observed read lengths conditioned on, Phred substitution "
            "errors with Q clamped to [2,60], fixed 1% independent uniform "
            "noise component, and the same normalized noise distribution for "
            "a component with no feasible fragment on a pair's lengths) "
            "mixed with nonnegative contig weights on the simplex; the noise "
            "fraction is fixed, never fitted; exact reverse-complement "
            "duplicates collapse to one component and empty assemblies use "
            "pure noise"
        ),
        "evaluator": "benchmarks/read_metrics_abundance_mle.py",
        "evidence": (
            "an abundance evaluator report or its Otto-signed publication "
            "proof payload (including a one-time fit or cross-fit "
            "completion payload) under the record slot "
            "v2_abundance_likelihood; provenance fields owned by the proof "
            "family are ignored and the scientific payload is revalidated "
            "here. The uniform-weight key is derived at this boundary from "
            "the already-validated proof/evaluator uniform fields, exactly "
            "as the proof family publishes it as a metric"
        ),
        "limitation": (
            "ordinary floating-point arithmetic, not exact real arithmetic; "
            "a fitted value is published only when the simplex-gradient gap "
            "certifies the fit to 1e-6 total nats (the fixed uniform-weight "
            "value needs no such certificate), so the fitted value is "
            "the achieved objective within that bound, not the exact "
            "optimum; the fitted value is in-sample and optimistic by "
            "construction, and cross-fitting holds out mixture weights, "
            "not the assembly, which may have used every read; no fitted "
            "noise, insert-size, indel or coverage-bias model; the seeded "
            "fixed-prior upper bound belongs to a different mixture and is "
            "not a bound on these values - the within-family bound "
            "revalidated here is that the fitted value never exceeds the "
            "same-model uniform-weight value"
        ),
    }
    return {
        "schema": evidence.SCHEMA,
        "policy": evidence.POLICY,
        "config": asdict(Config()),
        "metrics": {
            "abundance_fitted_mean_pair_nll": {
                "missing": (
                    "unavailable when the source is missing or unverified, "
                    "there are no sampled pairs, a computation budget is "
                    "exceeded, or the fit is not certified to tolerance; "
                    "missing is distinct from zero"
                ),
                **shared,
            },
            "abundance_cross_fitted_mean_pair_nll": {
                "missing": (
                    "unavailable when the fitted value is unavailable, "
                    "there are fewer than two sampled pairs, or any "
                    "training-fold fit is not certified to tolerance; "
                    "missing is distinct from zero and from the fitted value"
                ),
                **shared,
            },
            _V2_ABUNDANCE_UNIFORM_KEY: {
                "missing": (
                    "unavailable only when the source is missing or "
                    "unverified, there are no sampled pairs, or a "
                    "computation budget is exceeded; a completed "
                    "calculation publishes it even when the fit is "
                    "uncertified, because fixed uniform weights need no "
                    "fit certificate; missing is distinct from zero. With "
                    "no components it is the pure-noise value, matching "
                    "the proof family's uniform field; in an evaluator "
                    "report that derived value additionally needs the fit "
                    "certificate or the cross-fitted corroboration"
                ),
                **shared,
            },
        },
    }


def _v2_abundance_finite(value):
    """Finite numeric check that refuses an oversized integer instead of raising.

    The evaluator reports some means as ``numpy.float64``, which subclasses
    ``float``; booleans and every other type are refused.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _v2_abundance_nonnegative(value):
    return _v2_abundance_finite(value) and value >= 0


def _v2_abundance_nll(log_value):
    """Per-pair NLL from a mean log likelihood, mirroring the proof family.

    A mean log likelihood above the rounding allowance of 1e-8 is not a
    probability mixture and is malformed, never a negative NLL.
    """
    if not _v2_abundance_finite(log_value) or log_value > 1e-8:
        raise ValueError("invalid v2 abundance likelihood log value")
    return float(max(0., -log_value))


def _v2_abundance_primary(proof, evidence):
    """Validate one primary abundance proof; return status, pairs, values.

    Mirrors ``assembler_bench.abundance_likelihood.validate`` without a v1
    base proof to rebind to: the binding digest is checked only for shape
    and ignored as provenance, exactly as the other v2 extensions ignore
    collector provenance, while policy, implementation pins, fit policy,
    pair/component/matrix identities, budgets, gap tolerance and the
    status/value combinations are revalidated.
    """
    fit_key, held_key = evidence.FIT, evidence.HELD
    values = {fit_key: None, held_key: None, _V2_ABUNDANCE_UNIFORM_KEY: None}
    if not isinstance(proof, dict) or set(proof) != evidence.PROOF_KEYS:
        raise ValueError("invalid v2 abundance likelihood proof shape")
    if proof.get("policy") != evidence.POLICY:
        raise ValueError("v2 abundance likelihood policy differs from the proof family")
    binding = proof.get("binding_sha256")
    if (not isinstance(binding, str) or len(binding) != 64
            or not set(binding) <= set("0123456789abcdef")):
        raise ValueError("invalid v2 abundance likelihood binding")
    if proof.get("implementation") not in (evidence.SCIENCE,
                                            *evidence.HISTORICAL_SCIENCES):
        raise ValueError("invalid v2 abundance likelihood implementation pins")
    if proof.get("fit_policy") != evidence.FIT_POLICY:
        raise ValueError("v2 abundance likelihood fit policy differs from the proof family")
    n, components = proof.get("pairs"), proof.get("components")
    matrix, charged = proof.get("matrix_entries"), proof.get("charged_cells")
    if (type(n) is not int or n < 0 or type(components) is not int
            or not 0 <= components <= Config().max_assembly_bases
            or type(matrix) is not int or matrix != n * components
            or type(charged) is not int or charged < 0):
        raise ValueError("invalid v2 abundance likelihood proof counts")
    gap = proof.get("fit_gap_total_nats")
    if gap is not None and not _v2_abundance_nonnegative(gap):
        raise ValueError("invalid v2 abundance likelihood fit gap")
    fold_gaps = proof.get("fold_gaps_total_nats")
    if (not isinstance(fold_gaps, list)
            or any(item is not None and not _v2_abundance_nonnegative(item)
                   for item in fold_gaps)):
        raise ValueError("invalid v2 abundance likelihood fold gaps")
    fit, uniform, held = (proof.get(name) for name in
                          ("fit_nll", "uniform_nll", "held_out_nll"))
    status = proof.get("status")
    if status in ("no_reads", "matrix_exceeded", "budget_exceeded"):
        if not (fit is None and uniform is None and held is None
                and gap is None and fold_gaps == []):
            raise ValueError("refused v2 abundance likelihood calculation has values")
        if status == "no_reads":
            if not (n == 0 and charged == 0):
                raise ValueError("invalid v2 abundance likelihood no-reads proof")
        elif status == "matrix_exceeded":
            if not (n > 0 and matrix > evidence.MATRIX_LIMIT and charged == 0):
                raise ValueError("invalid v2 abundance likelihood matrix refusal")
        elif not (n > 0 and matrix <= evidence.MATRIX_LIMIT
                  and charged > evidence.CELL_BUDGET):
            raise ValueError("invalid v2 abundance likelihood budget refusal")
        return status, n, values
    if (n <= 0 or matrix > evidence.MATRIX_LIMIT
            or charged > evidence.CELL_BUDGET
            or not _v2_abundance_nonnegative(uniform)):
        raise ValueError("invalid v2 abundance likelihood completed calculation")
    # The uniform-weight value needs no fit certificate: it is already
    # validated nonnegative above for every completed calculation, so it is
    # published even when the fit itself is uncertified. Refusals returned
    # earlier keep it None, exactly as their uniform field must be None.
    values[_V2_ABUNDANCE_UNIFORM_KEY] = uniform
    if status == "uncertified":
        if not (fit is None and held is None
                and (gap is None or gap > evidence.TOLERANCE)
                and fold_gaps == []):
            raise ValueError("uncertified v2 abundance likelihood fit has a value")
        return status, n, values
    if (status != "measured" or not _v2_abundance_nonnegative(fit)
            or gap is None or gap > evidence.TOLERANCE
            or fit > uniform + 1e-8):
        raise ValueError("invalid v2 abundance likelihood measurement")
    values[fit_key] = fit
    if n < 2:
        if not (held is None and fold_gaps == []):
            raise ValueError("v2 abundance cross-fit requires at least two pairs")
    elif len(fold_gaps) != min(evidence.FOLDS, n):
        raise ValueError("missing v2 abundance cross-fit training gaps")
    elif all(item is not None and item <= evidence.TOLERANCE for item in fold_gaps):
        if not _v2_abundance_nonnegative(held):
            raise ValueError("certified v2 abundance folds lack a held-out value")
        values[held_key] = held
    elif held is not None:
        raise ValueError("uncertified v2 abundance fold has a held-out value")
    return status, n, values


def _v2_abundance_proof(proof, evidence):
    """Validate one abundance proof payload, including completion histories.

    A completion payload must satisfy the proof family's own completion
    predicate (immutable prior, reviewed implementation transition, every
    carried field preserved) and both the prior and the completion itself
    must revalidate as primary proofs; a cross-fit completion may only add
    the held-out value to an unchanged fitted value, and a fit completion
    may only recover a previously uncertified fit.
    """
    schema = proof.get("schema") if isinstance(proof, dict) else None
    if schema == evidence.SCHEMA:
        return _v2_abundance_primary(proof, evidence)
    if schema not in evidence.COMPLETION_SCHEMAS:
        raise ValueError("unknown v2 abundance likelihood proof schema")
    if set(proof) != evidence.PROOF_KEYS | {"prior_incomplete"}:
        raise ValueError("invalid v2 abundance likelihood completion shape")
    prior = proof["prior_incomplete"]
    crossfit = schema == evidence.COMPLETION_SCHEMA
    checker = evidence.is_crossfit_completion if crossfit else evidence.is_fit_completion
    try:
        completed = checker(prior, proof)
    except OverflowError as error:
        # The owning checker's finite check does not guard oversized
        # integers; refuse as malformed evidence, never leak the type.
        raise ValueError("invalid v2 abundance likelihood completion history") from error
    if not completed:
        raise ValueError("invalid v2 abundance likelihood completion history")
    _, prior_n, prior_values = _v2_abundance_primary(prior, evidence)
    swapped = {key: (evidence.SCHEMA if key == "schema" else value)
               for key, value in proof.items() if key != "prior_incomplete"}
    status, n, values = _v2_abundance_primary(swapped, evidence)
    fit_key, held_key = evidence.FIT, evidence.HELD
    if n != prior_n:
        raise ValueError("v2 abundance likelihood completion changed the pair denominator")
    if crossfit:
        if not (prior_values[fit_key] is not None
                and prior_values[held_key] is None
                and values[fit_key] == prior_values[fit_key]
                and values[_V2_ABUNDANCE_UNIFORM_KEY]
                == prior_values[_V2_ABUNDANCE_UNIFORM_KEY]
                and values[held_key] is not None):
            raise ValueError("v2 abundance cross-fit completion changed a measured value")
    elif not (prior_values[fit_key] is None and prior_values[held_key] is None
              and values[fit_key] is not None
              and values[_V2_ABUNDANCE_UNIFORM_KEY]
              == prior_values[_V2_ABUNDANCE_UNIFORM_KEY]):
        raise ValueError("v2 abundance fit completion did not recover an unavailable value")
    return status, n, values


def _v2_abundance_held_out(report, n, evidence):
    """Validate the evaluator cross-fit block; return held-out NLL or None.

    Shape and fold-count identities are checked even when the held-out
    value ends up unavailable, so a malformed block fails closed instead of
    being silently dropped. The value is published only when every
    training-fold fit is certified to the production tolerance.
    """
    cross = report.get("cross_fitted")
    if n < 2:
        if cross is not None:
            raise ValueError("v2 abundance cross-fit requires at least two pairs")
        return None
    if cross is None:
        return None
    if not isinstance(cross, dict) or cross.get("score_kind") != "held_out_cross_fitted":
        raise ValueError("invalid v2 abundance cross-fit block")
    folds = cross.get("folds")
    if type(folds) is not int or folds != min(evidence.FOLDS, n):
        raise ValueError("invalid v2 abundance cross-fit fold count")
    per_fold = cross.get("per_fold")
    if not isinstance(per_fold, list) or len(per_fold) != folds:
        raise ValueError("invalid v2 abundance cross-fit folds")
    total_pairs, scores, all_certified, all_converged = 0, [], True, True
    for fold in per_fold:
        if not isinstance(fold, dict):
            raise ValueError("invalid v2 abundance cross-fit fold")
        held_pairs = fold.get("held_out_pairs")
        if type(held_pairs) is not int or not 1 <= held_pairs <= n:
            raise ValueError("invalid v2 abundance cross-fit fold denominator")
        total_pairs += held_pairs
        fitted = fold.get("fit")
        if not isinstance(fitted, dict):
            raise ValueError("invalid v2 abundance cross-fit fold fit")
        converged = fitted.get("converged")
        if type(converged) is not bool:
            raise ValueError("invalid v2 abundance cross-fit convergence flag")
        gap = fitted.get("gradient_gap_upper_bound_nats")
        if gap is not None and not _v2_abundance_nonnegative(gap):
            raise ValueError("invalid v2 abundance cross-fit fold gap")
        all_converged = all_converged and converged
        all_certified = all_certified and converged and gap is not None \
            and gap <= evidence.TOLERANCE
        score = fold.get("held_out_log_likelihood")
        mean = fold.get("mean_held_out_log_likelihood")
        if not _v2_abundance_finite(score) or score > 1e-8 or held_pairs == 0:
            raise ValueError("invalid v2 abundance cross-fit fold score")
        if (not _v2_abundance_finite(mean)
                or not math.isclose(mean, score / held_pairs,
                                    rel_tol=1e-9, abs_tol=1e-9)):
            raise ValueError("v2 abundance cross-fit fold mean differs from its score")
        scores.append(score)
    if total_pairs != n:
        raise ValueError("v2 abundance cross-fit folds do not cover the pair sample")
    flag = cross.get("all_training_fits_converged")
    if type(flag) is not bool or flag != all_converged:
        raise ValueError("invalid v2 abundance cross-fit convergence summary")
    total = cross.get("total_held_out_log_likelihood")
    mean = cross.get("mean_held_out_log_likelihood")
    if (not _v2_abundance_finite(total) or total > 1e-8
            or not math.isclose(total, math.fsum(scores),
                                rel_tol=1e-9, abs_tol=1e-6)
            or not _v2_abundance_finite(mean) or mean > 1e-8
            or not math.isclose(mean, total / n, rel_tol=1e-9, abs_tol=1e-9)):
        raise ValueError("invalid v2 abundance cross-fit totals")
    if not all_certified:
        return None
    return _v2_abundance_nll(mean)


def _v2_abundance_evaluator(report, evidence, model):
    """Validate one abundance evaluator report; return status, pairs, values.

    Mirrors the fixed-prior evaluator validator: canonical configuration,
    a refusal to claim qualification or a fitted noise fraction, explicit
    converged/gap certificates, and a fitted value only for a fit certified
    to the production tolerance whose NLL never exceeds the same-model
    uniform-weight value. The uniform-weight value itself needs no fit
    certificate and is published for every completed calculation. The
    evaluator raises on budget refusal upstream, so a returned report is
    always a completed calculation; with no pairs every value is missing
    rather than zero.
    """
    if report.get("schema") != model.SCHEMA:
        raise ValueError("invalid v2 abundance likelihood evaluator schema")
    raw_config = report.get("config")
    try:
        config = Config(**raw_config)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid v2 abundance likelihood configuration") from error
    if (raw_config != asdict(config)
            or any(type(raw_config[name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("v2 abundance likelihood configuration is not canonical")
    if report.get("qualification_claim") is not False:
        raise ValueError("v2 abundance likelihood claims qualification")
    if report.get("noise_fitted") is not False:
        raise ValueError("invalid v2 abundance likelihood noise handling")
    noise = report.get("noise")
    if (not _v2_abundance_finite(noise) or not 0 < noise < 1
            or noise != raw_config["noise"]):
        raise ValueError("invalid v2 abundance likelihood noise fraction")
    n, components = report.get("pairs"), report.get("components")
    matrix, charged = report.get("matrix_entries"), report.get("charged_cells")
    budget = report.get("cell_budget")
    matrix_limit = report.get("max_matrix_entries")
    if (type(n) is not int or n < 0 or type(components) is not int
            or not 0 <= components <= Config().max_assembly_bases
            or type(matrix) is not int or matrix != n * components
            or type(charged) is not int or charged < 0
            or type(budget) is not int or budget < charged
            or type(matrix_limit) is not int or matrix_limit < matrix):
        raise ValueError("invalid v2 abundance likelihood evaluator counts")
    fitted = report.get("fitted")
    if not isinstance(fitted, dict):
        raise ValueError("invalid v2 abundance likelihood evaluator fit")
    converged = fitted.get("converged")
    if type(converged) is not bool:
        raise ValueError("invalid v2 abundance likelihood convergence flag")
    gap = fitted.get("gradient_gap_upper_bound_nats")
    if gap is not None and not _v2_abundance_nonnegative(gap):
        raise ValueError("invalid v2 abundance likelihood evaluator gap")
    fit_key, held_key = evidence.FIT, evidence.HELD
    values = {fit_key: None, held_key: None, _V2_ABUNDANCE_UNIFORM_KEY: None}
    if n == 0:
        if (fitted.get("status") not in ("no_reads", "no_components")
                or charged != 0
                or report.get("uniform_same_model_mean_log_likelihood") is not None
                or report.get("cross_fitted") is not None):
            raise ValueError("invalid v2 abundance likelihood evaluator missingness")
        return "no_reads", n, values
    if fitted.get("status") not in ("fitted", "no_components"):
        raise ValueError("invalid v2 abundance likelihood evaluator fit status")
    fit_nll = _v2_abundance_nll(fitted.get("mean_log_likelihood"))
    uniform_mean = report.get("uniform_same_model_mean_log_likelihood")
    if uniform_mean is None:
        if components != 0:
            raise ValueError("v2 abundance likelihood lacks a same-model uniform value")
        # With no components the evaluator leaves the uniform field empty,
        # but the only weight vector is the empty one and the model is pure
        # noise, exactly as the proof family's finish() records it: the
        # uniform candidate is the fitted pure-noise mean. Unlike the
        # components>0 uniform field it is not an independent computation,
        # so below it is published only when certified or corroborated by
        # the cross-fitted pure-noise value.
        values[_V2_ABUNDANCE_UNIFORM_KEY] = fit_nll
    elif components == 0:
        raise ValueError("invalid v2 abundance likelihood evaluator missingness")
    else:
        uniform_nll = _v2_abundance_nll(uniform_mean)
        if fit_nll > uniform_nll + 1e-8:
            raise ValueError("v2 abundance likelihood exceeds the same-model uniform value")
        values[_V2_ABUNDANCE_UNIFORM_KEY] = uniform_nll
    held_nll = _v2_abundance_held_out(report, n, evidence)
    certified = converged and gap is not None and gap <= evidence.TOLERANCE
    if components == 0 and held_nll is not None \
            and not math.isclose(fit_nll, held_nll,
                                 rel_tol=1e-9, abs_tol=1e-6):
        # With no components there is no independent same-model uniform
        # value, so the cross-fitted value is the only independent check
        # that the fitted value is the pure-noise mean it claims to be.
        # This precedes the uncertified return: an uncertified empty fit
        # may borrow the cross-fitted corroboration, never bypass it.
        raise ValueError("empty-assembly fitted and cross-fitted values differ")
    if not certified:
        if components == 0 and held_nll is None:
            # No certificate and no corroborating held-out value: the
            # derived uniform candidate is not trusted on its own.
            values[_V2_ABUNDANCE_UNIFORM_KEY] = None
        return "uncertified", n, values
    values[fit_key] = fit_nll
    values[held_key] = held_nll
    return "measured", n, values


def _v2_abundance_likelihood_report(evidence):
    """Validate abundance-likelihood evidence and return its canonical report.

    Accepts either the abundance evaluator report or its publication proof
    payload. A claimed qualification is rejected; unknown schemas and
    malformed status/value combinations fail closed. The returned
    ``counts``/``values`` shape matches the other v2 extensions so the pair
    denominator and missingness rules are shared.
    """
    if not isinstance(evidence, dict):
        raise ValueError("invalid v2 abundance likelihood evidence")
    if evidence.get("qualification_claim", False) is not False:
        raise ValueError("v2 abundance likelihood claims qualification")
    from benchmarks.assembler_bench import abundance_likelihood as proof
    from benchmarks import read_metrics_abundance_mle as model
    schema = evidence.get("schema")
    if schema in (proof.SCHEMA, *proof.COMPLETION_SCHEMAS):
        status, n, values = _v2_abundance_proof(evidence, proof)
    elif schema == model.SCHEMA:
        status, n, values = _v2_abundance_evaluator(evidence, proof, model)
    else:
        raise ValueError("unknown v2 abundance likelihood evidence schema")
    return {"status": status, "counts": {"pairs": n}, "values": values}


def _v2_abundance_likelihood_stage_values(stages):
    """Flatten validated v2 abundance evidence; return values and denominators.

    ``stages`` maps a production stage name to abundance-likelihood evidence
    or None. None is a missing artifact, never zero. Every present report
    must share one pair denominator, because each stage scores the identical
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
            for key in V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
                values[f"{name}_{key}"] = None
            continue
        report = _v2_abundance_likelihood_report(evidence)
        denominators.add(report["counts"]["pairs"])
        for key in V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
            values[f"{name}_{key}"] = report["values"][key]
    if len(denominators) > 1:
        raise ValueError("v2 abundance likelihood stage denominators differ; use one shared pair sample")
    return values, denominators


def v2_abundance_likelihood_snapshot_values(stages):
    """Map v2 abundance-likelihood evidence onto additive snapshot display keys.

    ``stages`` maps a production stage name to abundance-likelihood evidence
    (an evaluator report, a publication proof payload, or a completion
    payload) or None when that stage's artifact is absent. Returns
    ``{stage_<key>: value-or-None}`` for every key in
    ``V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS``. None means missing, refused
    or uncertified evidence and stays distinct from a measured zero; the
    uniform-weight key is the one exception to uncertified missingness,
    because fixed weights need no fit certificate. This mapping is additive
    to, never a replacement for, the frozen v1 snapshot keys, the v2 support
    keys and the fixed-prior likelihood key.
    """
    return _v2_abundance_likelihood_stage_values(stages)[0]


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
    include_v2_abundance_likelihood=False, include_abundance_complexity=False,
    include_v3_paired_consistency=False,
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

    With ``include_v2_likelihood=True`` the additive v2 exact-likelihood
    extension is flattened independently: a record may carry
    ``"v2_likelihood"`` evidence (an exact-likelihood evaluator report or
    publication proof payload) and the V2_LIKELIHOOD_SNAPSHOT_KEYS appear
    as ``{stage}_{key}``. An absent artifact defaults to None, never zero;
    a measured value of zero stays zero, and a budget refusal or no-reads
    result is None. All flags default to False so every existing mapping
    stays byte-identical unless explicitly requested. Present likelihood
    evidence must share the v1 pair denominator and one denominator across
    stages.

    With ``include_v2_abundance_likelihood=True`` the additive v2
    abundance-likelihood extension is flattened independently: a record may
    carry ``"v2_abundance_likelihood"`` evidence (an abundance evaluator
    report, publication proof or completion payload) and the
    V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS appear as ``{stage}_{key}``. An
    absent artifact defaults to None, never zero; a measured value of zero
    stays zero, while a refusal or a missing cross-fit is None and an
    uncertified fit keeps only its uniform-weight value. All flags default
    to False so every existing mapping stays byte-identical unless
    explicitly requested. Present abundance evidence
    must share the v1 pair denominator and one denominator across stages.

    With ``include_abundance_complexity=True`` the additive fit-complexity
    diagnostic is flattened independently: a record may carry
    ``"abundance_complexity"`` evidence (one abundance evaluator report) and
    the ABUNDANCE_COMPLEXITY_KEYS appear as ``{stage}_{key}``. An absent
    artifact defaults to None, never zero; a measured zero stays zero while
    an uncertified fit or no sampled pairs is None. All flags default to
    False so every existing mapping stays byte-identical unless explicitly
    requested. Present complexity reports must share the v1 pair
    denominator and one denominator across stages.

    With ``include_v3_paired_consistency=True`` the explicit v3 paired-
    consistency readback is flattened independently: a record may carry
    ``"v3_paired_consistency"`` evidence (a v3 paired-consistency report or
    proof) and the V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS appear as
    ``{stage}_v3_<key>``. The v3_ prefix keeps them distinct from the v2
    keys, so requesting both versions never overwrites either. An absent
    artifact defaults to None, never zero. For a present report the four
    fractions keep the v3 missingness (None with no sampled pairs, measured
    zeros for an empty assembly with reads) and
    ``placement_representations`` is its integer count. When both the v2 and
    v3 flags are set, each stage's two reports must describe the same
    assembly: equal pair denominators, placed-pair and mate-concordant
    classes, unchanged joint and mate fractions, and v3 unique no smaller and
    v3 ambiguous no larger than v2. All flags default to False so every
    existing mapping stays byte-identical.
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
            if include_v2_abundance_likelihood and record.get("v2_abundance_likelihood") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v2 abundance likelihood evidence")
            if include_abundance_complexity and record.get("abundance_complexity") is not None:
                raise ValueError(f"unavailable stage {name!r} carries abundance complexity evidence")
            if include_v3_paired_consistency and record.get("v3_paired_consistency") is not None:
                raise ValueError(f"unavailable stage {name!r} carries v3 paired-consistency evidence")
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
        extra, likelihood_denominators = _v2_likelihood_stage_values(
            {name: record.get("v2_likelihood") for name, record in stages.items()}
        )
        if likelihood_denominators and not likelihood_denominators <= denominators:
            raise ValueError("v2 likelihood stage denominator differs from the v1 shared sample")
        values.update(extra)
    if include_v2_abundance_likelihood:
        extra, abundance_denominators = _v2_abundance_likelihood_stage_values(
            {name: record.get("v2_abundance_likelihood") for name, record in stages.items()}
        )
        if abundance_denominators and not abundance_denominators <= denominators:
            raise ValueError("v2 abundance likelihood stage denominator differs from the v1 shared sample")
        values.update(extra)
    if include_abundance_complexity:
        # The complexity report is unauthenticated diagnostic evidence, so
        # it is cross-checked against the same final-stage pair sample as
        # every signed v2 extension instead of trusting its own denominator.
        values.update(abundance_complexity_values(
            {name: record.get("abundance_complexity")
             for name, record in stages.items()},
            reference_pairs=next(iter(denominators)) if denominators else None,
        ))
    if include_v3_paired_consistency:
        extra, v3_pc_denominators = _v3_paired_consistency_stage_values(
            {name: record.get("v3_paired_consistency")
             for name, record in stages.items()}
        )
        if v3_pc_denominators and not v3_pc_denominators <= denominators:
            raise ValueError(
                "v3 paired-consistency stage denominator differs from the v1 shared sample")
        values.update(extra)
        if include_v2_paired_consistency:
            for name, record in stages.items():
                _check_paired_versions_agree(
                    name,
                    record.get("v2_paired_consistency"),
                    record.get("v3_paired_consistency"),
                )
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


# ---------------------------------------------------------------------------
# Additive native-stage diagnostics (separate from the signed snapshot).
#
# Only covered/uncovered final MiCall stages are published in the signed
# snapshot; native contigs exist only in unauthenticated diagnostics.
# Publishing a native stage in the signed snapshot would need a new proof
# binding and metric identity, which is a policy decision not made here.
# The helpers below report native contigs separately on the same shared
# original-pair sample, with explicit unauthenticated provenance, missing
# distinct from zero, and no qualification claim. They never leak into
# snapshot_values or proof_snapshot_values: those helpers still reject
# any non-production stage name.

NATIVE_DIAGNOSTIC_STAGE = "native"
NATIVE_DIAGNOSTIC_SCHEMA = "read-metrics-native-diagnostic-v1"

# Additive support-count diagnostics: break reasons and support denominators
# computed by the v2 evaluators but not published as snapshot values.
# Widening the public value surface is additive and diagnostic-only; these
# counts are reported separately here with explicit units (count),
# per-count denominators, and missing distinct from zero. None is a
# qualification input and no composite is formed.
SUPPORT_COUNT_DIAGNOSTIC_SCHEMA = "read-metrics-support-counts-v1"

# Shared sampling provenance for every family. ``sampled_pairs`` is the
# denominator already used by every sampled-pair fraction; ``original_pairs``
# is the full library size when a sampling record is bound. They are counts,
# not new metrics: no threshold, gate or ranking consumes them.
SAMPLING_COUNT_KEYS = (
    "sampled_pairs",
    "original_pairs",
)

CONTINUITY_BREAK_COUNT_KEYS = (
    "unsupported_joins",
    "repeat_breaks",
    "variant_segments",
    "credited_segments",
    "distinct_segments",
    "observed_junctions",
    "supported_junctions",
)

PAIRED_REASON_COUNT_KEYS = (
    "one_mate_pairs",
    "different_sequence_pairs",
    "same_strand_only_pairs",
    "insert_incompatible_pairs",
    "no_mate_pairs",
    "ambiguous_pair_bases",
    "distinct_molecules",
    "placed_pairs",
    "unique_pairs",
    "ambiguous_pairs",
)

KMER_STRATA_COUNT_KEYS = (
    "assembly_kmers_absent",
    "assembly_kmers_low_depth",
    "assembly_kmers_reliable",
    "assembly_ambiguous_windows",
    "read_rejected_windows",
    "assembly_contigs",
    "assembly_short_contigs",
    "observed_read_kmers",
    "reliable_read_kmers",
    "distinct_molecules",
    "duplicate_pairs",
)


def describe_native_stage_policy():
    """Human-readable native-stage diagnostic policy; never a signed value.

    Native contigs are caller-declared unauthenticated FASTA scored on the
    same shared deterministic original-pair sample and configuration as the
    final stages. The native report is diagnostic-only: it carries no
    publication proof, no signed binding, and no qualification claim, and
    it must be reported separately from covered/uncovered final values.
    Missing stays distinct from zero exactly as in the final stages.
    """
    return {
        "schema": NATIVE_DIAGNOSTIC_SCHEMA,
        "stage": NATIVE_DIAGNOSTIC_STAGE,
        "provenance": (
            "caller-declared native contig FASTA; unauthenticated, not "
            "publication-eligible, never mixed into the signed "
            "covered/uncovered snapshot"
        ),
        "config": asdict(Config()),
        "sample": (
            "the identical shared deterministic original-pair sample and "
            "configuration as the final stages; native evidence must share "
            "the final pair denominator when compared alongside final "
            "values, otherwise the comparison is refused"
        ),
        "values": (
            "the same v1 and opted-in v2 value keys as the final stages, "
            "returned with a native_ prefix; the opt-in abundance "
            "fit-complexity diagnostic is included on the same terms; the "
            "opt-in version 3 paired-consistency readback appears as "
            "native_v3_<key> and never overwrites the version 2 identity. "
            "The separate support-count mapping reports native_<count> "
            "values. None means missing or undefined evidence and stays "
            "distinct from a measured zero"
        ),
        "missing": (
            "unavailable with no sampled pairs, no usable read evidence, "
            "or an absent native artifact; an empty native assembly yields "
            "real zeros where the evaluator defines them, never missing"
        ),
        "limitation": (
            "native contigs predate MiCall stitching, mapping and consensus "
            "filtering; a native advantage alone does not establish final "
            "pipeline improvement"
        ),
    }


def _native_v1_values(report):
    """Extract and check the frozen v1 value layer from a native record."""
    if not isinstance(report, dict):
        raise ValueError("invalid native stage report")
    values = report.get("values")
    counts = report.get("counts")
    if not isinstance(values, dict) or not isinstance(counts, dict):
        raise ValueError("native stage report lacks values or counts")
    for key in SNAPSHOT_KEYS:
        if key not in values:
            raise ValueError("native stage report has unexpected value keys")
    pairs = counts.get("pairs")
    if type(pairs) is not int or pairs < 0:
        raise ValueError("native stage report lacks a pair denominator")
    return values, pairs


def native_diagnostic_values(
    native_record,
    *,
    reference_pairs=None,
    include_v2=False,
    include_v2_continuity=False,
    include_v2_paired_consistency=False,
    include_v2_likelihood=False,
    include_v2_abundance_likelihood=False,
    include_abundance_complexity=False,
    include_v3_paired_consistency=False,
):
    """Report one native diagnostic record separately from final stages.

    ``native_record`` uses the same shape as one entry of
    ``snapshot_values`` stages: ``{"status": "measured" | "unavailable",
    "report": v1-report-or-None}`` with optional ``"v2"``,
    ``"v2_continuity"``, ``"v2_paired_consistency"``, ``"v2_likelihood"``,
    ``"v2_abundance_likelihood"`` and ``"abundance_complexity"`` evidence
    slots. Returns ``{native_<key>: value-or-None}`` for the requested
    value families. An unavailable record yields None for every requested
    key. When ``reference_pairs`` (an int) is given, present evidence must
    share that pair denominator, otherwise the comparison is refused
    instead of silently comparing different samples. Fail-closed on shape
    or denominator mismatch. Reference-blind and bounded.

    ``include_abundance_complexity`` mirrors the opt-in final-stage flag:
    the record's ``abundance_complexity`` slot is one abundance evaluator
    report (or absent), its pair denominator is cross-checked against the
    shared sample, and an absent report maps to None, never zero. It is
    default-off so every existing native mapping stays byte-identical.

    ``include_v3_paired_consistency`` mirrors the opt-in final-stage v3
    readback: the record's ``v3_paired_consistency`` slot is one v3
    paired-consistency report or proof (or absent) and the
    V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS appear as ``native_v3_<key>``. An
    absent artifact maps to None, never zero; a present no-read sample keeps
    its fractions None while its representation count is the measured zero.
    When the v2 paired slot is also requested, the two reports must satisfy
    the same refinement contract as the final-stage mapping.
    """
    if not isinstance(native_record, dict):
        raise ValueError("invalid native stage record")
    status = native_record.get("status")
    out = {}
    v1_keys = list(SNAPSHOT_KEYS)
    v2_keys = list(V2_SNAPSHOT_KEYS) if include_v2 else []
    continuity_keys = list(V2_CONTINUITY_SNAPSHOT_KEYS) if include_v2_continuity else []
    paired_keys = (
        list(V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS)
        if include_v2_paired_consistency
        else []
    )
    likelihood_keys = list(V2_LIKELIHOOD_SNAPSHOT_KEYS) if include_v2_likelihood else []
    abundance_keys = (
        list(V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS)
        if include_v2_abundance_likelihood
        else []
    )
    complexity_keys = list(ABUNDANCE_COMPLEXITY_KEYS) if include_abundance_complexity else []
    v3_paired_keys = (
        list(V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS)
        if include_v3_paired_consistency
        else []
    )
    wanted = (v1_keys + v2_keys + continuity_keys + paired_keys + likelihood_keys
              + abundance_keys + complexity_keys + v3_paired_keys)
    if status == "unavailable":
        for key in ("v2", "v2_continuity", "v2_paired_consistency",
                    "v2_likelihood", "v2_abundance_likelihood"):
            if native_record.get(key) is not None and (
                (key == "v2" and include_v2)
                or (key == "v2_continuity" and include_v2_continuity)
                or (key == "v2_paired_consistency" and include_v2_paired_consistency)
                or (key == "v2_likelihood" and include_v2_likelihood)
                or (key == "v2_abundance_likelihood" and include_v2_abundance_likelihood)
            ):
                raise ValueError("unavailable native stage carries v2 evidence")
        if (include_abundance_complexity
                and native_record.get("abundance_complexity") is not None):
            raise ValueError(
                "unavailable native stage carries abundance complexity evidence")
        if (include_v3_paired_consistency
                and native_record.get("v3_paired_consistency") is not None):
            raise ValueError(
                "unavailable native stage carries v3 paired-consistency evidence")
        if native_record.get("report") is not None:
            raise ValueError("unavailable native stage carries a report")
        for key in wanted:
            out[f"native_{key}"] = None
        return out
    if status != "measured":
        raise ValueError("invalid status for native stage")
    report = native_record.get("report")
    values, pairs = _native_v1_values(report)
    denominators = {pairs}
    for key in v1_keys:
        out[f"native_{key}"] = values[key]
    if include_v2:
        rep = _v2_report(native_record.get("v2"))
        denominators.add(rep["counts"]["pairs"])
        for key in V2_SNAPSHOT_KEYS:
            out[f"native_{key}"] = rep["values"][key]
    if include_v2_continuity:
        rep = _v2_continuity_report(native_record.get("v2_continuity"))
        denominators.add(rep["counts"]["pairs"])
        for key in V2_CONTINUITY_SNAPSHOT_KEYS:
            # Retained v2 evidence predates the junction value.
            out[f"native_{key}"] = rep["values"].get(key)
    if include_v2_paired_consistency:
        rep = _v2_paired_consistency_report(native_record.get("v2_paired_consistency"))
        denominators.add(rep["counts"]["pairs"])
        for key in V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            out[f"native_{key}"] = rep["values"][key]
    if include_v2_likelihood:
        rep = _v2_likelihood_report(native_record.get("v2_likelihood"))
        denominators.add(rep["counts"]["pairs"])
        for key in V2_LIKELIHOOD_SNAPSHOT_KEYS:
            out[f"native_{key}"] = rep["values"][key]
    if include_v2_abundance_likelihood:
        rep = _v2_abundance_likelihood_report(native_record.get("v2_abundance_likelihood"))
        denominators.add(rep["counts"]["pairs"])
        for key in V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS:
            out[f"native_{key}"] = rep["values"][key]
    if include_abundance_complexity:
        # Mirror the final-stage snapshot: the complexity report is
        # unauthenticated diagnostic evidence, so its own denominator is
        # cross-checked against the shared sample instead of trusted.
        from benchmarks import read_metrics_abundance_complexity as complexity
        complexity_report = native_record.get("abundance_complexity")
        if complexity_report is None:
            for key in ABUNDANCE_COMPLEXITY_KEYS:
                out[f"native_{key}"] = None
        else:
            measured = complexity.validate_report(complexity_report)
            denominators.add(complexity_report["pairs"])
            for key in ABUNDANCE_COMPLEXITY_KEYS:
                out[f"native_{key}"] = measured[key]
    if include_v3_paired_consistency:
        v3_evidence = native_record.get("v3_paired_consistency")
        if v3_evidence is None:
            for key in V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
                out[f"native_{key}"] = None
        else:
            v3_report = _v3_paired_consistency_report(v3_evidence)
            denominators.add(v3_report["counts"]["pairs"])
            for key in paired_consistency_v3.VALUES:
                out[f"native_v3_{key}"] = v3_report["values"][key]
            out["native_v3_placement_representations"] = (
                v3_report["counts"]["placement_representations"])
            if include_v2_paired_consistency:
                _check_paired_versions_agree(
                    "native",
                    native_record.get("v2_paired_consistency"),
                    v3_evidence,
                )
    if len(denominators) > 1:
        raise ValueError("native stage denominators differ; use one shared pair sample")
    if reference_pairs is not None:
        if type(reference_pairs) is not int or reference_pairs < 0:
            raise ValueError("invalid native reference denominator")
        if denominators != {reference_pairs}:
            raise ValueError("native stage denominator differs from the final sample")
    return out


def describe_support_count_policy():
    """Human-readable break/support-count diagnostic policy; never a gate.

    Documents the additive integer counts already computed by the v2
    evaluators (plus the shared sampling provenance: sampled original pairs
    and, when a sampling record is bound, the full original pair count):
    continuity unsupported joins, repeat breaks and variant /
    credited / distinct segment totals, plus the v3 junction counts (the
    observed and read-link-supported junction totals behind
    ``junction_supported_fraction``; retained v2 reports map them to
    unavailable, never zero); paired-read reason classes and the
    distinct-molecule denominator; k-mer absent / low-depth / reliable
    strata plus ambiguous-window and short-contig visibility counts.
    Every count uses unit count; per-count direction notes whether fewer
    or more is descriptively better, without making any count a
    qualification input. Missing stays distinct from zero.
    """
    return {
        "schema": SUPPORT_COUNT_DIAGNOSTIC_SCHEMA,
        "config": asdict(Config()),
        "counts": {
            "sampled_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": (
                    "original read pairs retained by the deterministic "
                    "bottom-k sample; the shared denominator of every "
                    "sampled-pair fraction"),
                "missing": (
                    "unavailable only for an absent stage; zero is a "
                    "measured empty sample. The sample is finite, so "
                    "differences between arms inherit sampling variance"),
            },
            "original_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": (
                    "all original read pairs before bottom-k sampling, when "
                    "a sampling record is bound; shows the fraction of the "
                    "library represented by the sample"),
                "missing": (
                    "unavailable when no bound evidence carries a sampling "
                    "record (missing, never zero); zero means an empty "
                    "library"),
            },
            "unsupported_joins": {
                "unit": "count", "direction": "lower",
                "denominator": "assembly junctions where a reliable link is absent",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "repeat_breaks": {
                "unit": "count", "direction": "lower",
                "denominator": "segment breaks at a repeated canonical k-mer",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "variant_segments": {
                "unit": "count", "direction": "informational",
                "denominator": "credited segments sharing backbone k-mers with another segment",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "credited_segments": {
                "unit": "count", "direction": "informational",
                "denominator": "nonredundant credited distinct segments",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "distinct_segments": {
                "unit": "count", "direction": "informational",
                "denominator": "maximal duplicate-free supported runs before credit",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "observed_junctions": {
                "unit": "count", "direction": "informational",
                "denominator": (
                    "distinct canonical spanning (k+1)-mers between two "
                    "consecutive reliable assembly k-mers; the denominator "
                    "of junction_supported_fraction"),
                "missing": (
                    "unavailable for an absent artifact, an unavailable "
                    "stage, or retained v2 continuity evidence without "
                    "junction counts; zero is a measured count when v3 "
                    "evidence is present but no such junction is observed"),
            },
            "supported_junctions": {
                "unit": "count", "direction": "informational",
                "denominator": (
                    "observed junctions whose spanning (k+1)-mer is itself "
                    "a reliable read link; the numerator of "
                    "junction_supported_fraction"),
                "missing": (
                    "unavailable for an absent artifact, an unavailable "
                    "stage, or retained v2 continuity evidence without "
                    "junction counts; zero is measured when at least one "
                    "junction is observed and none is supported"),
            },
            "one_mate_pairs": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct sampled molecules with exactly one mate present",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "different_sequence_pairs": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct sampled molecules whose mates never share a sequence",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "same_strand_only_pairs": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct sampled molecules co-located only same-strand",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "insert_incompatible_pairs": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct sampled molecules concordant but outside insert bounds",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "no_mate_pairs": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct sampled molecules with neither mate present",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "ambiguous_pair_bases": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct molecules skipped for ambiguous bases",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "distinct_molecules": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct sampled molecules after collapsing "
                               "exact duplicate pairs; shared denominator",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "duplicate_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": "sampled pairs identical to an already "
                               "counted molecule",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "placed_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct molecules with at least one "
                               "joint placement",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "unique_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct molecules with exactly one "
                               "joint placement",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "ambiguous_pairs": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct molecules with at least two "
                               "joint placements",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
            "assembly_kmers_absent": {
                "unit": "count", "direction": "lower",
                "denominator": "distinct assembly k-mers with zero read support",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "assembly_kmers_low_depth": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct assembly k-mers observed below reliability",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "assembly_kmers_reliable": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct assembly k-mers meeting reliability",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "assembly_ambiguous_windows": {
                "unit": "count", "direction": "informational",
                "denominator": "assembly k-windows omitted for ambiguous bases",
                "missing": "unavailable with no sampled pairs when counted alongside strata",
            },
            "assembly_contigs": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct non-empty canonical contigs",
                "missing": "unavailable in retained v2 reports without contig counts",
            },
            "assembly_short_contigs": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct contigs shorter than k with no k-window",
                "missing": "unavailable in retained v2 reports without contig counts",
            },
            "observed_read_kmers": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct canonical read k-mers observed "
                               "in the sampled pairs",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "reliable_read_kmers": {
                "unit": "count", "direction": "informational",
                "denominator": "distinct read k-mers meeting the "
                               "reliability threshold",
                "missing": "unavailable with no sampled pairs or no usable read k-mer",
            },
            "read_rejected_windows": {
                "unit": "count", "direction": "informational",
                "denominator": "read k-windows omitted for ambiguous "
                               "bases or low quality",
                "missing": "unavailable with no sampled pairs; zero means none",
            },
        },
    }


def _sampling_counts(report, reports=()):
    """Return the shared sampled/original pair counts, or None when unbound.

    ``sampled_pairs`` is the v1 pair denominator itself, so it is always a
    measured nonnegative integer (zero is an empty sample, not missing).
    ``original_pairs`` is read only from an explicit bottom-k sampling
    record; with no record it is None (missing), never zero. Every bound
    sampling record (the v1 report and each included family report) must
    agree, name bottom-k, carry no contradictory ``sampled_pairs``
    subfield when present, and satisfy the bounded-sample identity
    ``sampled == min(config.max_pairs, original)`` under its own canonical
    configuration with canonical value types.
    """
    counts = report["counts"]
    sampled = counts.get("pairs")
    if type(sampled) is not int or sampled < 0:
        raise ValueError("sampled pair count is not a nonnegative integer")
    originals = set()
    for source in (report, *reports):
        if not isinstance(source, dict):
            continue
        sampling = source.get("sampling")
        if sampling is None:
            continue
        if not isinstance(sampling, dict) or sampling.get("method") != "bottom-k":
            raise ValueError("sampling record is not an explicit bottom-k sample")
        if "sampled_pairs" in sampling:
            recorded = sampling["sampled_pairs"]
            if type(recorded) is not int or recorded != sampled:
                raise ValueError("sampling record sampled_pairs differs from the sample")
        original = sampling.get("original_pair_count")
        if type(original) is not int or original < 0:
            raise ValueError("invalid original pair count")
        raw_config = source.get("config", asdict(Config()))
        try:
            config = Config(**raw_config)
        except (TypeError, ValueError) as error:
            raise ValueError("invalid sampling configuration") from error
        if (not isinstance(raw_config, dict)
                or any(name in raw_config
                       and type(raw_config[name]) is not type(value)
                       for name, value in asdict(Config()).items())
                or type(config.max_pairs) is not int):
            raise ValueError("sampling configuration is not canonical")
        if sampled != min(config.max_pairs, original):
            raise ValueError("sampled pair count differs from the bounded sample")
        originals.add(original)
    if len(originals) > 1:
        raise ValueError("original pair count differs across evidence")
    return {"sampled_pairs": sampled,
            "original_pairs": next(iter(originals)) if originals else None}


def _support_counts_from_kmer(report):
    """Extract published k-mer strata counts; None stays missing, never zero."""
    counts = report["counts"]
    out = {}
    for key in KMER_STRATA_COUNT_KEYS:
        value = counts.get(key, None)
        if value is None:
            out[key] = None
            continue
        if type(value) is not int or value < 0:
            raise ValueError("invalid k-mer support count for publication")
        out[key] = value
    return out


def _support_counts_from_continuity(report):
    counts = report["counts"]
    out = {}
    for key in CONTINUITY_BREAK_COUNT_KEYS:
        # Retained v2 continuity reports predate the junction counts; the
        # validated report's exact count set makes an absent key missing
        # (None), never a measured zero, exactly as the k-mer strata do.
        if key not in counts:
            out[key] = None
            continue
        value = counts[key]
        if type(value) is not int or value < 0:
            raise ValueError("invalid continuity break count for publication")
        out[key] = value
    return out


def _support_counts_from_paired(report):
    counts = report["counts"]
    out = {}
    for key in PAIRED_REASON_COUNT_KEYS:
        value = counts.get(key)
        if type(value) is not int or value < 0:
            raise ValueError("invalid paired reason count for publication")
        out[key] = value
    return out


def support_count_snapshot_values(
    stages,
    include_v2=False,
    include_v2_continuity=False,
    include_v2_paired_consistency=False,
    include_sampling=False,
):
    """Map validated stage evidence onto additive integer-count display keys.

    ``stages`` uses the same record shape as ``snapshot_values``. Returns
    ``{stage_<count_key>: int-or-None}`` for the requested count families:
    k-mer strata (``include_v2``), continuity breaks (``include_v2_continuity``),
    paired reasons (``include_v2_paired_consistency``) and the shared
    sampling provenance ``sampled_pairs``/``original_pairs``
    (``include_sampling``). An unavailable stage yields None for every
    requested key. Present evidence must share one pair denominator across
    stages and with the v1 sample when a v1 report is present; sampling
    records must agree on the original library size and satisfy the bounded
    bottom-k identity. Fail-closed on shape or denominator mismatch.
    """
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    for name in PRODUCTION_STAGES:
        if name not in stages:
            raise ValueError(f"snapshot stage {name!r} is absent")
    wanted_kmer = list(KMER_STRATA_COUNT_KEYS) if include_v2 else []
    wanted_continuity = list(CONTINUITY_BREAK_COUNT_KEYS) if include_v2_continuity else []
    wanted_paired = list(PAIRED_REASON_COUNT_KEYS) if include_v2_paired_consistency else []
    wanted_sampling = list(SAMPLING_COUNT_KEYS) if include_sampling else []
    values = {}
    denominators = set()
    original_counts = set()
    for name, record in stages.items():
        if name not in PRODUCTION_STAGES:
            raise ValueError(f"stage {name!r} is not a snapshot production stage")
        if not isinstance(record, dict):
            raise ValueError(f"invalid stage record for {name!r}")
        status = record.get("status")
        if status == "unavailable":
            if record.get("report") is not None:
                raise ValueError(f"unavailable stage {name!r} carries a report")
            for key in ("v2", "v2_continuity", "v2_paired_consistency"):
                if record.get(key) is not None and (
                    (key == "v2" and include_v2)
                    or (key == "v2_continuity" and include_v2_continuity)
                    or (key == "v2_paired_consistency" and include_v2_paired_consistency)
                ):
                    raise ValueError(f"unavailable stage {name!r} carries count evidence")
            for key in wanted_kmer + wanted_continuity + wanted_paired + wanted_sampling:
                values[f"{name}_{key}"] = None
            continue
        if status != "measured":
            raise ValueError(f"invalid status for stage {name!r}")
        report = record.get("report")
        if not isinstance(report, dict) or not isinstance(report.get("counts"), dict):
            raise ValueError(f"measured stage {name!r} lacks a report")
        pairs = report["counts"].get("pairs")
        if type(pairs) is not int or pairs < 0:
            raise ValueError(f"measured stage {name!r} lacks a pair denominator")
        denominators.add(pairs)
        family_reports = []
        if include_v2:
            rep = _v2_report(record.get("v2"))
            family_reports.append(rep)
            denominators.add(rep["counts"]["pairs"])
            for key, value in _support_counts_from_kmer(rep).items():
                out_key = f"{name}_{key}"
                if out_key in values and values[out_key] != value:
                    raise ValueError("support-count denominator differs across families")
                values[out_key] = value
        if include_v2_continuity:
            rep = _v2_continuity_report(record.get("v2_continuity"))
            family_reports.append(rep)
            denominators.add(rep["counts"]["pairs"])
            for key, value in _support_counts_from_continuity(rep).items():
                out_key = f"{name}_{key}"
                if out_key in values and values[out_key] != value:
                    raise ValueError("support-count denominator differs across families")
                values[out_key] = value
        if include_v2_paired_consistency:
            rep = _v2_paired_consistency_report(record.get("v2_paired_consistency"))
            family_reports.append(rep)
            denominators.add(rep["counts"]["pairs"])
            for key, value in _support_counts_from_paired(rep).items():
                out_key = f"{name}_{key}"
                if out_key in values and values[out_key] != value:
                    raise ValueError("support-count denominator differs across families")
                values[out_key] = value
        if include_sampling:
            sampling = _sampling_counts(report, family_reports)
            for key in wanted_sampling:
                values[f"{name}_{key}"] = sampling[key]
            if sampling["original_pairs"] is not None:
                original_counts.add(sampling["original_pairs"])
    if len(denominators) > 1:
        raise ValueError("support-count stage denominators differ; use one shared pair sample")
    if len(original_counts) > 1:
        raise ValueError("support-count original pair counts differ across stages")
    return values


def native_support_count_values(
    native_record,
    include_v2=False,
    include_v2_continuity=False,
    include_v2_paired_consistency=False,
    include_sampling=False,
    reference_pairs=None,
):
    """Report one native record's break/support counts with a native_ prefix.

    Same validation as ``support_count_snapshot_values`` for a single
    unauthenticated native record. Returns ``{native_<count_key>:
    int-or-None}``. An unavailable record yields None for every requested
    key and must carry no report or requested-family evidence. A measured
    record must carry a v1 report with a pair denominator; present
    evidence must share one pair denominator across families and with
    that v1 denominator, and with ``reference_pairs`` when given.
    With ``include_sampling`` the shared ``sampled_pairs``/
    ``original_pairs`` provenance is reported too, under the same
    bottom-k identity and missing-versus-zero rules as the final stages.
    Fail-closed on shape or denominator mismatch: a duplicate pair that
    changes the sampled-pair count while leaving the distinct-molecule
    count unchanged is still a different sample and is refused.
    """
    if not isinstance(native_record, dict):
        raise ValueError("invalid native stage record")
    status = native_record.get("status")
    wanted_kmer = list(KMER_STRATA_COUNT_KEYS) if include_v2 else []
    wanted_continuity = list(CONTINUITY_BREAK_COUNT_KEYS) if include_v2_continuity else []
    wanted_paired = list(PAIRED_REASON_COUNT_KEYS) if include_v2_paired_consistency else []
    wanted_sampling = list(SAMPLING_COUNT_KEYS) if include_sampling else []
    out = {}
    if status == "unavailable":
        if native_record.get("report") is not None:
            raise ValueError("unavailable native stage carries a report")
        for key in ("v2", "v2_continuity", "v2_paired_consistency"):
            if native_record.get(key) is not None and (
                (key == "v2" and include_v2)
                or (key == "v2_continuity" and include_v2_continuity)
                or (key == "v2_paired_consistency" and include_v2_paired_consistency)
            ):
                raise ValueError("unavailable native stage carries count evidence")
        if reference_pairs is not None and (
            type(reference_pairs) is not int or reference_pairs < 0
        ):
            raise ValueError("invalid native reference denominator")
        for key in wanted_kmer + wanted_continuity + wanted_paired + wanted_sampling:
            out[f"native_{key}"] = None
        return out
    if status != "measured":
        raise ValueError("invalid status for native stage")
    report = native_record.get("report")
    if not isinstance(report, dict) or not isinstance(report.get("counts"), dict):
        raise ValueError("measured native stage lacks a report")
    pairs = report["counts"].get("pairs")
    if type(pairs) is not int or pairs < 0:
        raise ValueError("measured native stage lacks a pair denominator")
    denominators = {pairs}
    family_reports = []
    if include_v2:
        rep = _v2_report(native_record.get("v2"))
        family_reports.append(rep)
        denominators.add(rep["counts"]["pairs"])
        for key, value in _support_counts_from_kmer(rep).items():
            out_key = f"native_{key}"
            if out_key in out and out[out_key] != value:
                raise ValueError("native support-count denominator differs across families")
            out[out_key] = value
    if include_v2_continuity:
        rep = _v2_continuity_report(native_record.get("v2_continuity"))
        family_reports.append(rep)
        denominators.add(rep["counts"]["pairs"])
        for key, value in _support_counts_from_continuity(rep).items():
            out_key = f"native_{key}"
            if out_key in out and out[out_key] != value:
                raise ValueError("native support-count denominator differs across families")
            out[out_key] = value
    if include_v2_paired_consistency:
        rep = _v2_paired_consistency_report(native_record.get("v2_paired_consistency"))
        family_reports.append(rep)
        denominators.add(rep["counts"]["pairs"])
        for key, value in _support_counts_from_paired(rep).items():
            out_key = f"native_{key}"
            if out_key in out and out[out_key] != value:
                raise ValueError("native support-count denominator differs across families")
            out[out_key] = value
    if include_sampling:
        sampling = _sampling_counts(report, family_reports)
        for key in wanted_sampling:
            out[f"native_{key}"] = sampling[key]
    if len(denominators) > 1:
        raise ValueError(
            "native support-count denominators differ; use one shared pair sample"
        )
    if reference_pairs is not None:
        if type(reference_pairs) is not int or reference_pairs < 0:
            raise ValueError("invalid native reference denominator")
        if denominators != {reference_pairs}:
            raise ValueError(
                "native support-count denominator differs from the reference sample"
            )
    return out


# Additive abundance fit-complexity diagnostics: descriptive properties of
# the in-sample fitted point, not a penalty or a ranking key. They are read
# from one abundance evaluator report and never from a signed proof, because
# the proof family does not bind them, so they carry no publication
# provenance. Missing stays distinct from zero and no threshold changes.
ABUNDANCE_COMPLEXITY_DIAGNOSTIC_SCHEMA = "read-metrics-abundance-complexity-v1"
ABUNDANCE_COMPLEXITY_KEYS = (
    "abundance_fitted_support_size",
    "abundance_fitted_effective_components",
)


def describe_abundance_complexity_policy():
    """Human-readable fit-complexity diagnostic policy; never a gate.

    Documents the two descriptive values read from one abundance evaluator
    report: how many fitted components exceed the evaluator's positive-weight
    cutoff, and the effective number of contributing components. Neither is
    a penalty, a ranking key, a gate or a composite input, and neither
    resolves the Founder decision about demoting or penalising the fitted
    likelihood.
    """
    from benchmarks import read_metrics_abundance_complexity as complexity
    return {
        **complexity.describe(),
        "stages": list(PRODUCTION_STAGES),
        "stage_mapping": (
            "abundance_complexity_values maps {stage: evaluator-report-or-"
            "None} to {stage_<key>: value-or-None}; None is missing, never "
            "zero, and every present report must share one pair denominator"
        ),
        "snapshot": (
            "snapshot_values(..., include_abundance_complexity=True) consumes "
            "each record's optional abundance_complexity slot and cross-checks "
            "it against the v1 final-stage pair denominator; the flag is "
            "default-off so every existing snapshot mapping is unchanged"
        ),
        "publication": (
            "diagnostic only; never merged into the signed publication "
            "catalogue, never ranked, never a qualification input"
        ),
    }


def abundance_complexity_values(stages, reference_pairs=None):
    """Map abundance evaluator fit-complexity onto stage display keys.

    ``stages`` maps a production stage name to one abundance evaluator
    report or None when that stage's artifact is absent. Returns
    ``{stage_<key>: value-or-None}`` for ``ABUNDANCE_COMPLEXITY_KEYS``.
    These values are descriptive readback, not a signed publication proof:
    the abundance proof family does not bind them. None means no sampled
    pairs, an uncertified fit or an absent artifact, and stays distinct from
    a measured zero (an assembly with no component). All present
    reports must share one pair denominator because every stage scores the
    identical original-pair sample; when ``reference_pairs`` (an int) is
    given, present reports must also share that final-stage denominator
    instead of being silently compared across different samples.
    """
    from benchmarks import read_metrics_abundance_complexity as complexity
    if not isinstance(stages, dict) or not stages:
        raise ValueError("stages must be a non-empty mapping")
    for name in PRODUCTION_STAGES:
        if name not in stages:
            raise ValueError(f"snapshot stage {name!r} is absent")
    values = {}
    denominators = set()
    for name, report in stages.items():
        if name not in PRODUCTION_STAGES:
            raise ValueError(f"stage {name!r} is not a snapshot production stage")
        if report is None:
            for key in ABUNDANCE_COMPLEXITY_KEYS:
                values[f"{name}_{key}"] = None
            continue
        measured = complexity.validate_report(report)
        denominators.add(report["pairs"])
        for key in ABUNDANCE_COMPLEXITY_KEYS:
            values[f"{name}_{key}"] = measured[key]
    if len(denominators) > 1:
        raise ValueError(
            "abundance complexity stage denominators differ; use one shared pair sample"
        )
    if reference_pairs is not None:
        if type(reference_pairs) is not int or reference_pairs < 0:
            raise ValueError("invalid abundance complexity reference denominator")
        if denominators and denominators != {reference_pairs}:
            raise ValueError(
                "abundance complexity denominator differs from the final sample"
            )
    return values
