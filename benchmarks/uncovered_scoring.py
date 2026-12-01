"""Versioned post-execution scoring; historical covered evidence remains intact."""
import json
from pathlib import Path

from benchmarks.uncovered_consensus import (
    COVERED_PHYSICAL_ORIGIN, COVERED_SYNTHETIC_ORIGIN, LOW_COVERAGE_METHOD,
    METHOD, PHYSICAL_ORIGIN, SYNTHETIC_ORIGIN, pair,
)
from benchmarks.expanded.score import score_sequences


def physical_alignment(seqs, panel):
    """Equivalent physical score with literal ambiguity mismatches.

    The pinned panel contains only ACGTN. All other consensus symbols
    necessarily mismatch every reference character (also after reverse
    complementation). Map them to X to keep the same SIMD scorer path;
    leave the original pinned scoring sources unchanged.
    """
    from benchmarks.reference_panel import best_panel_alignment
    if any(set(ref) - set("ACGTN") for _, ref in panel):
        raise ValueError("unsupported physical reference alphabet")
    normalized = ["".join(c if c in "ACGTN" else "X" for c in seq.upper()) for seq in seqs]
    return (best_panel_alignment(normalized, panel) if normalized else
            {"score": 0.0, "contig_count": 0})


def evaluate(directory, *, manifest=None, truth_path=None, panel=None):
    """Exactly the old alignment math on the two independent final views."""
    uncovered, covered, low = pair(directory)
    physical = panel is not None
    if physical:
        if manifest is not None or truth_path is not None:
            raise ValueError("ambiguous scoring cohort")
        def score(seqs):
            return physical_alignment(seqs, panel)
        primary, historical = PHYSICAL_ORIGIN, COVERED_PHYSICAL_ORIGIN
    else:
        if manifest is None or truth_path is None or manifest.get("score_model_revision") != 2:
            raise ValueError("canonical synthetic truth is required")
        def score(seqs):
            return score_sequences(manifest, truth_path, seqs)
        primary, historical = SYNTHETIC_ORIGIN, COVERED_SYNTHETIC_ORIGIN
    result = {"schema": "ivanka.final-uncovered-rescore.v1",
              "method": METHOD, "low_coverage_method": LOW_COVERAGE_METHOD,
              "low_coverage": low}
    for key, source, origin in (("uncovered", uncovered, primary),
                                ("covered", covered, historical)):
        evaluated = score(source["sequences"])
        result[key] = {"score_origin": origin, "score": evaluated["score"],
                       "source_output": source["source_output"],
                       "output_sha256": source["sha256"],
                       "final_max_contig_count": len(source["sequences"])}
        for field in ("per_truth", "dominant_exact", "reference", "contig_length",
                      "best_reference", "combined_alignment_raw",
                      "balanced_alignment_score", "min_abundance", "reference_count",
                      "reference_length", "best_contig_length"):
            if field in evaluated:
                result[key][field] = evaluated[field]
    return result


def physical_panel(projects, hxb2, expected):
    from benchmarks.expanded.score import read_fasta
    from benchmarks.reference_panel import build_reference_panel, panel_sha256
    panel = build_reference_panel(json.loads(Path(projects).read_bytes()),
                                  read_fasta(hxb2)[0])
    if panel_sha256(panel) != expected:
        raise ValueError("physical reference panel drift")
    return panel


def primary_arm(original, rescore):
    """Return derived result without changing any execution receipt.

    Covered and uncovered values must come from the same confirmed source.
    The caller checks original arm identity and the file digest(s).
    """
    old, new = rescore["covered"], rescore["uncovered"]
    if (original.get("status") != "success" or original.get("score") != old["score"]
            or original.get("score_origin") != old["score_origin"]
            or ("per_truth" in old and original.get("per_truth") != old["per_truth"])):
        raise ValueError("historical score differs from verified execution")
    result = {**original, "score": new["score"], "score_origin": new["score_origin"],
              "covered_alignment_score": old["score"], "final_alignment_rescore": rescore}
    if "per_truth" in new:
        result.update(per_truth=new["per_truth"], dominant_exact=new["dominant_exact"])
    return result
