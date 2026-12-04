"""Read-only near-miss diagnostics on exact source-attested admission arms.

This tool never changes the admission predicate, selects a replacement, or
uses truth at assembly time. Unstitched outputs are retained-stage
observations, not qualification evidence. Missing arms are not failures.
"""
import argparse
import json
from pathlib import Path

from . import p1_admission as admission
from . import p1_admission_audit as audit
from .admission_stage_diagnostics import stage
from .score import read_fasta, reverse_complement
from .synthetic import fingerprint
from benchmarks.uncovered_consensus import read_final

SCHEMA = "ivanka.synthetic.admission-deficits.v1"


def near_miss(truth, sequences):
    """Report both threshold axes; don't combine two different consensuses."""
    try:
        import parasail
    except ImportError:
        parasail = None
    if not truth or set(truth) - admission.BASES:
        raise ValueError("invalid generating truth")
    matrix = parasail.matrix_create("ACGTNX", 1, -1) if parasail else None
    best_called = best_identity = None
    for index, raw in enumerate(sequences):
        # Neither threshold axis is attainable with fewer than half of the
        # truth's length in called bases, irrespective of alignment.
        if 2 * sum(c in admission.BASES for c in raw) < len(truth):
            continue
        normalized = "".join(c if c in admission.BASES else "X" for c in raw)
        for orientation, seq in (("forward", normalized),
                                 ("reverse", reverse_complement(normalized))):
            if parasail:
                result = parasail.sg_qx_trace_striped_16(seq, truth, 2, 1, matrix)
                if result.saturated:
                    result = parasail.sg_qx_trace_striped_32(seq, truth, 2, 1, matrix)
                if result.saturated:
                    raise ValueError("saturated diagnostic traceback")
                query, ref = result.traceback.query, result.traceback.ref
            else:
                from Bio.Align import PairwiseAligner
                aligner = PairwiseAligner(mode="global", match_score=1, mismatch_score=-1,
                                          open_gap_score=-2, extend_gap_score=-1)
                aligner.open_left_insertion_score = 0
                aligner.extend_left_insertion_score = 0
                aligner.open_right_insertion_score = 0
                aligner.extend_right_insertion_score = 0
                alignment = aligner.align(truth, seq)[0]
                ref, query = str(alignment[0]), str(alignment[1])
            if query.replace("-", "") != seq:
                raise ValueError("diagnostic traceback differs")
            counts = admission.aligned_counts(truth, query, ref)
            value = {**counts, "consensus_index": index, "orientation": orientation,
                     "consensus_sha256": admission.digest(raw.encode()),
                     "trace_sha256": admission.digest((query + "\n" + ref).encode()),
                     "alignment_backend": "parasail_1.3.4" if parasail else "biopython",
                     "meets": admission.meets(**counts)}
            if (2 * counts["matches"] >= counts["columns"]
                    and (best_called is None
                         or (counts["called"], counts["matches"]) >
                         (best_called["called"], best_called["matches"]))):
                best_called = value
            if (admission.meets_length(counts["length"], counts["called"])
                    and (best_identity is None
                         or counts["matches"] * best_identity["columns"] >
                         best_identity["matches"] * counts["columns"])):
                best_identity = value
    return {"best_called_at_identity": best_called,
            "best_identity_at_length": best_identity,
            "witness": bool(best_called and best_called["meets"])}


def diagnose(job, *, stages=True):
    case, hashes, truth_path, arms, unavailable = job
    if audit.sha(truth_path) != hashes[audit.TRUTH]:
        raise ValueError("diagnostic truth identity differs")
    truths = read_fasta(truth_path)
    if not truths:
        raise ValueError("missing generating truth")
    report = []
    rejected = dict(unavailable)
    for tool, folder, image, output, receipt, pin in arms:
        try:
            if audit.sha(receipt) != pin:
                raise ValueError("receipt drift")
            covered = read_final(folder, uncovered=False)
            if covered["sha256"] != output:
                raise ValueError("covered output drift")
            intermediate = stage(folder, "unstitched_contigs.csv") if stages else None
            final = [near_miss(t, covered["sequences"]) for t in truths]
            native = ([near_miss(t, intermediate["sequences"]) for t in truths]
                      if intermediate is not None else None)
            if audit.sha(receipt) != pin:
                raise ValueError("receipt drift during diagnostic")
            report.append({
                "tool": tool, "image_sha256": image, "receipt_sha256": pin,
                "covered_sha256": output, "covered": final,
                "unstitched_sha256": intermediate["sha256"] if intermediate else None,
                "unstitched_retained_observation": native,
                "covered_witness": all(row["witness"] for row in final),
                "unstitched_witness_observed": (None if native is None else
                                                all(row["witness"] for row in native)),
            })
        except (ValueError, OSError, KeyError, TypeError) as exc:
            rejected[tool] = type(exc).__name__ + ":" + str(exc)[:150]
    return {"case": case, "truth_file_sha256": hashes[audit.TRUTH],
            "truth_lengths": [len(t) for t in truths],
            "observations": report, "unavailable": rejected,
            "qualification_claim": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "frozen", "px", "evidence", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--evidence-sha256", required=True)
    p.add_argument("--cases", required=True, help="explicit comma-separated case IDs")
    p.add_argument("--covered-only", action="store_true")
    a = p.parse_args()
    requested = a.cases.split(",")
    if not requested or len(set(requested)) != len(requested):
        p.error("explicit unique cases required")
    if fingerprint(a.evidence) != a.evidence_sha256:
        p.error("assembler evidence pin differs")
    results = []
    for job in audit.jobs(a.data, a.frozen, a.px, a.evidence):
        if job[0] not in requested:
            continue
        result = diagnose(job, stages=not a.covered_only)
        results.append(result)
        print("DIAGNOSED", result["case"], len(result["observations"]), flush=True)
    if {r["case"] for r in results} != set(requested):
        raise ValueError("diagnostic requested roster differs")
    if fingerprint(a.evidence) != a.evidence_sha256:
        raise ValueError("assembler evidence drift")
    with a.out.open("x") as stream:
        json.dump({"schema": SCHEMA, "qualification_claim": False,
                   "evidence_sha256": a.evidence_sha256, "cases": results},
                  stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
