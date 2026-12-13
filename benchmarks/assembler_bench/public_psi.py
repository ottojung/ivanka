"""Neutral all-pairs observed-subset Ψ derived from public case measurements.

The private acceptance algorithm is reused unchanged, but the public layer
supplies metric-specific availability: a genuine alignment score may be
compared even when this assembler has no comparable in-container runtime.
Missing runtime stays no-data; wall-clock launcher time is never substituted.
"""
import math

from .psi_matrix import matrix as _private_matrix

PUBLIC_FIELDS = frozenset((
    "schema", "tools", "expected_samples", "observed_samples", "direction",
    "metrics", "interpretation"))


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def public_rows_from(samples, tools, *, trim_diagnostics=False):
    """Derived Ψ rows from an iterable of sample dicts.

    With ``trim_diagnostics`` only the weighted diagnostic's inputs are
    retained (the weighted value, covered score, and shared minimum the
    private matrix reads), so streaming validation never retains sample
    diagnostics beside the matrix.
    """
    from benchmarks.weighted_alignment import MINIMUM, WEIGHTED
    rows = []
    for number, sample in enumerate(samples):
        arms = {}
        for tool in tools:
            score = sample.get("score", {}).get(tool)
            runtime = sample.get("seconds", {}).get(tool)
            failed = tool in sample.get("failures", [])
            diagnostic = sample.get("diagnostics", {}).get(tool, {})
            measured = _number(diagnostic.get("weighted_covered_alignment_score")) and not failed
            aligned = _number(score) and not failed
            timed = _number(runtime) and not failed
            if trim_diagnostics:
                shown = {key: diagnostic[key] for key in
                         (WEIGHTED, "covered_alignment_score", MINIMUM)
                         if key in diagnostic}
            else:
                shown = diagnostic
            arms[tool] = {
                # An alignment-only pilot is a real observation for alignment;
                # its missing runtime must not be read as a fast result.
                "status": "success" if aligned or timed or measured else "failed",
                "score": score if aligned else None,
                "seconds": runtime if timed else None,
                "diagnostics": shown}
        rows.append({"id": sample.get("alias", str(number)), "results": arms})
    return rows


def public_rows(run):
    """Rows whose arm status reflects each metric's own measured evidence."""
    return public_rows_from(run.get("samples", []), run["tools"])


def public_matrix_from(meta, samples, *, trim_diagnostics=False):
    """Recompute Ψ from run metadata and an iterable of sample dicts."""
    expected = meta.get("expected_sample_count", meta.get("sample_count", 0))
    from benchmarks.weighted_alignment import WEIGHTED
    rows = public_rows_from(samples, meta["tools"],
                            trim_diagnostics=trim_diagnostics)
    grid = _private_matrix(rows, meta["tools"],
                           expected=expected, eligible=False,
                           diagnostic_keys=(WEIGHTED,) if meta.get("weighted_alignment_revision") else ())
    result = {key: grid[key] for key in PUBLIC_FIELDS if key in grid}
    result["tools"] = list(meta["tools"])
    return result


def public_matrix(run):
    """Recompute all-pairs Ψ for exactly this cohort's roster, vocabulary-free."""
    return public_matrix_from(run, run.get("samples", []))
