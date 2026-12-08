"""Read-only work planning for exact fixed-prior budget refusals.

Authenticate the same original pairs and assembly stages as the worker.
Check the historical refusal charge and the bounded retry charge using
both arithmetic routes. This plans work, never evaluates likelihood.
"""
import argparse
import json
from pathlib import Path

from benchmarks import read_metrics_exact_budget as budget
from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_worker as worker
from . import read_metrics_core as core


def checked_plan(sequences, lengths, cfg, cap):
    scalar = budget.plan(sequences, lengths, cfg, cap)
    histogram = budget.plan(sequences, lengths, cfg, cap, histogram=True)
    exact.require(scalar == histogram, "exact retry work routes disagree")
    return scalar


def group_plan(sources, group):
    rows = []
    with worker.authenticated_group(sources, group) as (pairs, bound):
        _, lengths = budget.pair_lengths(pairs, worker.CFG)
        for job, (_, stages) in zip(group, bound, strict=True):
            base = job["base"]
            identity = base["source"]
            for stage, sequences in stages.items():
                prior = job["prior_refusals"][stage]
                exact.validate(prior, base, stage)
                exact.require(prior["schema"] == exact.SCHEMA
                              and prior["status"] == "budget_exceeded",
                              "planning requires a primary budget refusal")
                components, charge, refused = checked_plan(
                    sequences, lengths, worker.CFG, exact.CELL_BUDGET)
                exact.require(refused and charge == prior["charged_cells"]
                              and len(pairs) == prior["pairs"],
                              "original budget refusal work changed")
                other_components, retry_charge, exceeds = checked_plan(
                    sequences, lengths, worker.CFG, exact.RETRY_CELL_BUDGET)
                exact.require(other_components == components and retry_charge >= charge,
                              "retry work charge changed")
                rows.append({"alias": identity["alias"], "cohort": identity["cohort"],
                             "tool": identity["tool"], "stage": stage,
                             "binding_sha256": prior["binding_sha256"],
                             "prior_charged_cells": charge,
                             "retry_charged_cells": retry_charge,
                             "status": "retry_budget_exceeded" if exceeds else "within_retry_budget"})
    return rows


def unavailable(group, reason):
    return [{"alias": j["base"]["source"]["alias"],
             "cohort": j["base"]["source"]["cohort"],
             "tool": j["base"]["source"]["tool"], "stage": stage,
             "binding_sha256": j["prior_refusals"][stage]["binding_sha256"],
             "status": "unavailable", "reason": reason}
            for j in group for stage in j["stages"]]


def plan(report, sources, store, *, limit, cohort=None, aliases=(), tools=()):
    exact.require(type(limit) is int and limit >= 1, "explicit retry planning group limit required")
    exact.verify_implementation()
    exact.validate_report(report)
    groups = worker.jobs(report, store, cohort=cohort, aliases=aliases,
                         tools=tools, retry_budget=True)
    signed = {p["binding_sha256"]: p for run in report["runs"]
              if run["cohort"] in ("real", "synthetic")
              for row in run["samples"]
              for proofs in row.get(exact.KEY, {}).values() for p in proofs.values()}
    rows = []
    for group in groups[:limit]:
        for job in group:
            for prior in job["prior_refusals"].values():
                exact.require(signed.get(prior["binding_sha256"], prior) == prior,
                              "signed primary differs from retry planning cache")
        try:
            rows.extend(group_plan(sources, group))
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            # One unbindable source must not conceal valid sibling work.
            for job in group:
                try:
                    rows.extend(group_plan(sources, [job]))
                except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                    rows.extend(unavailable([job], type(exc).__name__))
    exact.verify_implementation()
    return {"schema": "ivanka.exact-likelihood-retry-work-plan.v1",
            "qualification_claim": False, "groups_available": len(groups),
            "groups_examined": min(len(groups), limit),
            "retry_cell_budget": exact.RETRY_CELL_BUDGET,
            "rows": sorted(rows, key=lambda r: (
                r["status"] != "within_retry_budget",
                r.get("retry_charged_cells", 0), r["binding_sha256"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root", type=Path, required=True)
    parser.add_argument("--sibling-registry", type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--snapshot-repository", type=Path, required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--cohort", choices=("real", "synthetic"))
    parser.add_argument("--alias", action="append", default=[])
    parser.add_argument("--tool", action="append", default=[])
    opts = vars(parser.parse_args())
    root, sibling, pin, versions, cache, repo, snapshot, limit, cohort, aliases, tools = (
        opts.pop(k) for k in ("px_root", "sibling_registry", "sibling_sha256",
                              "registry_versions", "cache", "snapshot_repository", "snapshot",
                              "limit", "cohort", "alias", "tool"))
    frame = branch_data.read_local_commit(repo, snapshot)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    result = plan(report, worker.Sources(opts, root, sibling, pin, versions),
                  exact.Cache(cache, readonly=True), limit=limit, cohort=cohort,
                  aliases=aliases, tools=tools)
    print(json.dumps({"snapshot_commit": snapshot, **result}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
