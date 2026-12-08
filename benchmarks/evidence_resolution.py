"""P5 resolution is about evidence, not successful numerical comparisons."""
from benchmarks.qualification_dsl import CANDIDATE, Physical, ROSTER, RIVALS

DIAGNOSTICS = ("exact_coverage", "likelihood", "continuity",
               "kmer_precision", "kmer_recall", "soft_clip_count")
RESOLUTION_REASONS = ("irreducible_assembler_failure", "historical_unrecoverable",
                      "not_applicable")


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


def resolve(panel, resolutions):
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
        accepted = ((metric == "execution" and status == "failed"
                     and reason == "irreducible_assembler_failure"
                     and (tool != CANDIDATE or not candidate_comparable[sample]))
                    or (metric != "execution" and reason in
                        ("historical_unrecoverable", "not_applicable")))
        record = {"sample": sample, "tool": tool, "metric": metric, "status": status}
        if accepted:
            resolved.append({**record, "reason": reason})
        else:
            pending.append(record)
    return {"done": bool(panel.rows) and not pending,
            "pending": pending, "resolved": resolved}
