"""Founder-sanctioned unavailability of over-budget rival exact likelihood.

On 2026-12-18 the founder chose to mark rival exact likelihood that exceeds
both the primary cell budget and its one explicit retry budget as
unavailable, keeping both budgets unchanged. A reviewed roster names each
original-rival arm. Every member must carry, in the signed snapshot, a valid
retry refusal for the uncovered stage and no published uncovered value. The
result is a P5 missing-metric resolution only: no number is supplied, and a
later measured value requires explicit reconciliation.
"""
import argparse
import json
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import exact_likelihood as exact
from benchmarks.qualification_dsl import RIVALS

SCHEMA = "ivanka.likelihood-retry-budget-unavailability.v1"
METRIC = "likelihood"
STAGE = "uncovered"
PUBLISHED = STAGE + "_" + exact.METRIC
REASON = "not_applicable"
DECISION = {
    "by": "Lemko (founder)",
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucSbZRKgbULAkZ6axUVSX49Y",
    "at": "2026-12-18T02:18:29Z",
    "words": "Mark unavailable",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def signed_refusals(public):
    """Original-rival arms whose signed uncovered likelihood is a retry refusal."""
    arms = {}
    for run in public["runs"]:
        if run.get("archive") or run.get("cohort") not in ("real", "synthetic"):
            continue
        for row in run["samples"]:
            for tool, stages in sorted(row.get(exact.KEY, {}).items()):
                proof = stages.get(STAGE)
                if (tool not in RIVALS or not isinstance(proof, dict)
                        or proof.get("schema") != exact.RETRY_SCHEMA
                        or proof.get("status") != "budget_exceeded"):
                    continue
                base = exact.base_proof(row, tool)
                require(base is not None, "retry refusal has no source proof")
                exact.validate(proof, base, STAGE)
                require(row.get("diagnostics", {}).get(tool, {}).get(PUBLISHED) is None,
                        "refused likelihood has a published value")
                key = (row["alias"], tool)
                require(key not in arms, "duplicate signed likelihood refusal")
                arms[key] = proof
    return arms


def audit(public, snapshot, members):
    """Reviewed roster of the arms the founder decision covers."""
    arms = signed_refusals(public)
    rows = []
    for sample, tool in sorted(set(members)):
        proof = arms.get((sample, tool))
        require(proof is not None, f"{sample} {tool}: no signed retry refusal")
        rows.append({"sample": sample, "tool": tool,
                     "binding_sha256": proof["binding_sha256"],
                     "prior_charged_cells": proof["prior_refusal"]["charged_cells"],
                     "retry_charged_cells": proof["charged_cells"]})
    require(rows, "empty likelihood unavailability roster")
    require(len(rows) == len(members), "duplicate roster member")
    return {"schema": SCHEMA, "qualification_claim": False, "snapshot": snapshot,
            "decision": DECISION, "metric": METRIC, "stage": STAGE, "reason": REASON,
            "cell_budget": exact.CELL_BUDGET, "retry_cell_budget": exact.RETRY_CELL_BUDGET,
            "arms": rows}


def records(public, report, reference):
    """Rebind the reviewed roster to the current signed refusals."""
    require(report.get("schema") == SCHEMA and report.get("qualification_claim") is False
            and report.get("decision") == DECISION and report.get("metric") == METRIC
            and report.get("stage") == STAGE and report.get("reason") == REASON
            and report.get("cell_budget") == exact.CELL_BUDGET
            and report.get("retry_cell_budget") == exact.RETRY_CELL_BUDGET,
            "unexpected likelihood unavailability report")
    arms = signed_refusals(public)
    seen = set()
    for obs in report["arms"]:
        key = obs["sample"], obs["tool"]
        require(key not in seen, "duplicate likelihood unavailability arm")
        seen.add(key)
        proof = arms.get(key)
        require(proof is not None
                and proof["binding_sha256"] == obs["binding_sha256"]
                and proof["charged_cells"] == obs["retry_charged_cells"]
                and proof["prior_refusal"]["charged_cells"] == obs["prior_charged_cells"],
                "likelihood retry refusal differs: " + repr(key))
    require(seen, "empty likelihood unavailability roster")
    return [{"kind": "resolution_batch", "metric": METRIC, "reason": REASON,
             "evidence": reference,
             "members": [{"sample": s, "tool": t} for s, t in sorted(seen)]}]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--members", type=Path, required=True,
                   help="JSON list of [tool, sample] pairs from the reviewed roster")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    public = json.loads(assets["runs.json"])
    members = [(sample, tool) for tool, sample in json.loads(a.members.read_bytes())]
    report = audit(public, a.snapshot, members)
    out = a.out.resolve()
    with out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(records(public, report, str(out)), sort_keys=True))


if __name__ == "__main__":
    main()
