"""Fit-complexity readback for the abundance mixture likelihood.

These are descriptive diagnostics of one abundance evaluator report, never a
complexity penalty, a ranking key, a gate or an input to a composite. They
make the in-sample fitted point's complexity visible so that a later ranking
or penalty decision can be based on recorded evidence instead of a guess.
The values are read from the evaluator's own fit summary; this module does
not refit or alter the model, and it never claims exact real arithmetic.

Missing is distinct from zero: no sampled pairs, or a fit not certified to
the production tolerance, is unavailable, while an assembly with no
component (evaluator ``components == 0``) has a measured structural zero.
"""
import math
from dataclasses import asdict

from benchmarks import read_metrics_abundance_mle as model
from benchmarks.read_metrics_oracle import Config

SCHEMA = "read-metrics-abundance-complexity-v1"
POLICY = "abundance-fit-complexity-diagnostic-v1"
SUPPORT_SIZE = "abundance_fitted_support_size"
EFFECTIVE_COMPONENTS = "abundance_fitted_effective_components"
METRICS = (SUPPORT_SIZE, EFFECTIVE_COMPONENTS)
# The evaluator counts a component as supported when its weight exceeds this
# positive-weight cutoff. It is documented here because the fit summary
# carries the resulting count, not the weights it was derived from.
SUPPORT_EPSILON = 1e-8
# Production certification tolerance for the simplex-gradient gap, in total
# nats. A fit without this certificate describes a non-optimal point, so its
# complexity is unavailable rather than published as if it were the optimum.
TOLERANCE = 1e-6


def _finite(value):
    """Finite numeric check that refuses booleans and oversized integers."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def describe():
    """Human-readable policy for the complexity diagnostics; never a gate."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "unit": "count (components)",
        "direction": "informational",
        "denominator": (
            "none: each value describes the fitted weight vector itself; "
            "support size counts components above 1e-8 and effective "
            "components is exp(weight entropy)"
        ),
        "minimum_read_support": (
            "the fitted mixture's own pair sample and certified simplex "
            "gradient gap at most 1e-6 total nats; no additional read-count "
            "threshold is introduced or changed here"
        ),
        "missing": (
            "unavailable with no sampled pairs or an uncertified fit; "
            "missing is distinct from zero"
        ),
        "zero": (
            "a measured zero means the assembly has no component (the "
            "evaluator reports zero components); it is not a failed fit. A "
            "single infeasible contig still counts as a component"
        ),
        "provenance": (
            "read from one abundance evaluator report "
            "(benchmarks/read_metrics_abundance_mle.py); the report is not a "
            "signed publication proof and these diagnostics are not bound "
            "into any proof family"
        ),
        "config": "the report's own canonical read-metric configuration",
        "limitation": (
            "the fitted point is in-sample and optimistic by construction; "
            "support size depends on the evaluator's 1e-8 positive-weight "
            "cutoff, and effective components is a weight-concentration "
            "summary, not a model-selection criterion. Neither value "
            "penalises or reranks the fitted likelihood; choosing a penalty "
            "or demoting the fitted key remains a Founder policy decision"
        ),
    }


def validate_report(report, *, tolerance=TOLERANCE):
    """Validate one abundance evaluator report and return its complexity.

    Returns ``{SUPPORT_SIZE: int-or-None, EFFECTIVE_COMPONENTS:
    float-or-None}``. The report must be a completed calculation with a
    canonical configuration and a fit certified to ``tolerance``; otherwise
    both values are unavailable. Internal weight-summary identities are
    checked so a tampered summary fails closed instead of being published.
    """
    _require(isinstance(report, dict), "invalid abundance complexity report")
    _require(report.get("schema") == model.SCHEMA,
             "abundance complexity report schema differs from the evaluator")
    _require(report.get("qualification_claim") is False,
             "abundance complexity report claims qualification")
    _require(report.get("noise_fitted") is False,
             "abundance complexity report fits the noise fraction")
    raw_config = report.get("config")
    try:
        config = Config(**raw_config)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid abundance complexity configuration") from error
    canonical = asdict(Config())
    _require(raw_config == asdict(config)
             and all(type(raw_config.get(name)) is type(value)
                     for name, value in canonical.items()),
             "abundance complexity configuration is not canonical")
    _require(_finite(config.noise) and report.get("noise") == config.noise,
             "abundance complexity noise fraction differs from configuration")
    pairs = report.get("pairs")
    components = report.get("components")
    matrix = report.get("matrix_entries")
    charged = report.get("charged_cells")
    _require(
        type(pairs) is int and pairs >= 0
        and type(components) is int and 0 <= components <= config.max_assembly_bases
        and type(matrix) is int and matrix == pairs * components
        and type(charged) is int and charged >= 0,
        "invalid abundance complexity report counts")
    cell_budget = report.get("cell_budget")
    matrix_limit = report.get("max_matrix_entries")
    _require(
        type(cell_budget) is int and charged <= cell_budget
        and type(matrix_limit) is int and matrix <= matrix_limit,
        "invalid abundance complexity report budgets")
    fitted = report.get("fitted")
    _require(isinstance(fitted, dict),
             "abundance complexity report lacks a fit summary")
    status = fitted.get("status")
    if pairs == 0:
        _require(status in ("no_reads", "no_components"),
                 "invalid abundance complexity missingness")
        return {SUPPORT_SIZE: None, EFFECTIVE_COMPONENTS: None}
    _require(status in ("fitted", "no_components"),
             "invalid abundance complexity fit status")
    _require((status == "no_components") == (components == 0),
             "abundance complexity fit status differs from component count")
    support = fitted.get("support_size")
    entropy = fitted.get("weight_entropy")
    effective = fitted.get("effective_components")
    maximum = fitted.get("max_weight")
    _require(type(support) is int and 0 <= support <= components,
             "invalid abundance complexity support size")
    _require(_finite(entropy) and entropy >= 0,
             "invalid abundance complexity weight entropy")
    _require(_finite(effective) and effective >= 0,
             "invalid abundance complexity effective components")
    _require(_finite(maximum) and 0 <= maximum <= 1,
             "invalid abundance complexity maximum weight")
    converged = fitted.get("converged")
    gap = fitted.get("gradient_gap_upper_bound_nats")
    _require(type(converged) is bool,
             "invalid abundance complexity convergence flag")
    _require(gap is None or (_finite(gap) and gap >= 0),
             "invalid abundance complexity gradient gap")
    certified = converged and gap is not None and gap <= tolerance
    if components == 0:
        _require(status == "no_components" and support == 0 and entropy == 0
                 and effective == 0 and maximum == 0,
                 "invalid abundance complexity no-component fit")
        if not certified:
            return {SUPPORT_SIZE: None, EFFECTIVE_COMPONENTS: None}
        return {SUPPORT_SIZE: 0, EFFECTIVE_COMPONENTS: 0.0}
    _require(support >= 1, "abundance complexity fit has no supported component")
    _require(entropy <= math.log(components) + 1e-12,
             "abundance complexity entropy exceeds the component bound")
    _require(
        math.isclose(effective, math.exp(entropy), rel_tol=1e-12, abs_tol=1e-12),
        "abundance complexity effective components differs from entropy")
    _require(effective <= components + 1e-9,
             "abundance complexity effective count exceeds components")
    # Supported weights sum to at least 1 minus the unsupported tail, which
    # is at most (components - support) * SUPPORT_EPSILON, so their maximum is
    # at least their mean. This is an identity bound, not a preference.
    floor = (1 - (components - support) * SUPPORT_EPSILON) / support
    _require(maximum >= floor - 1e-9,
             "abundance complexity maximum weight is inconsistent with support")
    converged = fitted.get("converged")
    gap = fitted.get("gradient_gap_upper_bound_nats")
    _require(type(converged) is bool,
             "invalid abundance complexity convergence flag")
    _require(gap is None or (_finite(gap) and gap >= 0),
             "invalid abundance complexity gradient gap")
    if not certified:
        return {SUPPORT_SIZE: None, EFFECTIVE_COMPONENTS: None}
    return {SUPPORT_SIZE: support, EFFECTIVE_COMPONENTS: float(effective)}
