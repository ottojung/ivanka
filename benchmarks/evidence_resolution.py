"""P5 resolution is about evidence, not successful numerical comparisons."""
from collections import Counter, defaultdict

from benchmarks.qualification_dsl import CANDIDATE, Physical, ROSTER, RIVALS

DIAGNOSTICS = ("exact_coverage", "likelihood", "continuity",
               "kmer_precision", "kmer_recall", "soft_clip_count")
RESOLUTION_REASONS = ("irreducible_assembler_failure", "historical_unrecoverable",
                      "not_applicable", "infrastructure_unavailable")


def obligations(panel):
    """Explicit obligations, even when no comparison can be made."""
    for row in panel.rows:
        for tool in ROSTER:
            status = row.arms.get(tool, {}).get("status", "missing")
            if status != "success":
                yield (row.id, tool, "execution"), status
                continue
            alignment = "covered_alignment" if row.scope is Physical else "hybrid_alignment"
            metrics = (alignment, "peak_ram", "retired_instructions", *DIAGNOSTICS)
            if tool != CANDIDATE:
                metrics += ("unmapped_to_covered_fraction",)
            for key in metrics:
                if row.value(key, tool) is None:
                    yield (row.id, tool, key), "missing"


# Action classes describe what to investigate, not an assertion about a
# missing measurement's historical cause. Only verified receipts resolve it.
def action_for(record):
    metric, status = record["metric"], record["status"]
    if metric == "execution":
        if record.get("launch_deferred"):
            return "defer_candidate_execution_until_target_selected"
        return ("investigate_failed_execution" if status == "failed"
                else "schedule_missing_execution")
    if metric == "retired_instructions":
        return "recover_counter_receipts_or_attest_historical_unavailability"
    if metric in ("exact_coverage", "soft_clip_count"):
        return "recover_stage_bound_metric_or_compute_from_retained_artifacts"
    if metric == "peak_ram":
        return "recover_comparable_rss_receipts_or_attest_unavailability"
    if metric == "likelihood":
        return "backfill_exact_uncovered_likelihood_from_retained_inputs"
    if metric == "unmapped_to_covered_fraction":
        return "recover_weight_evidence"
    if metric in ("covered_alignment", "hybrid_alignment"):
        return "recover_bound_alignment_or_raw_multitruth_score"
    return "backfill_stage_bound_diagnostics"


def grouped_pending(pending):
    groups = defaultdict(list)
    for row in pending:
        groups[(action_for(row), row["metric"], row["status"])].append(row)
    return [{"action": action, "metric": metric, "status": status,
             "count": len(rows), "launch_deferred": bool(rows[0].get("launch_deferred")),
             "by_assembler": dict(sorted(Counter(r["tool"] for r in rows).items())),
             "sample_count": len({r["sample"] for r in rows}),
             "examples": rows[:5]}
            for (action, metric, status), rows in sorted(
                groups.items(), key=lambda item: (-len(item[1]), item[0]))]


def resolve(panel, resolutions, *, defer_candidate_execution=False):
    """Accept only separately verified reasons compatible with actual status.

    The authenticated input adapter validates the signatures and evidence
    digests. This arithmetic does not infer irreducibility from a failure.
    """
    pending, resolved = [], []
    candidate_comparable = {r.id: any(r.success(a) for a in RIVALS)
                            for r in panel.rows}
    for key, status in obligations(panel):
        sample, tool, metric = key
        reason = resolutions.get(key)
        # Intent 025 rule 5 (2026-12-29 "Only that assembler"): an arm left with
        # no counted outcome after five grants is absent from the panel, so it is
        # missing here, and only a verified infrastructure_unavailable record
        # resolves it.
        accepted = ((metric == "execution" and status == "failed"
                     and reason == "irreducible_assembler_failure"
                     and (tool != CANDIDATE or not candidate_comparable[sample]))
                    or (metric == "execution" and status == "missing"
                        and reason == "infrastructure_unavailable")
                    or (metric != "execution" and reason in
                        ("historical_unrecoverable", "not_applicable")))
        record = {"sample": sample, "tool": tool, "metric": metric, "status": status}
        if accepted:
            resolved.append({**record, "reason": reason})
        else:
            if defer_candidate_execution and tool == CANDIDATE and metric == "execution":
                record["launch_deferred"] = True
                record["blocked_by"] = "CandidateSelection"
            pending.append(record)
    return {"done": bool(panel.rows) and not pending,
            "pending_count": len(pending), "pending_groups": grouped_pending(pending),
            "pending": pending, "resolved": resolved}
