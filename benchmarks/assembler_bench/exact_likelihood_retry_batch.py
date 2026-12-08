"""Execute a pinned subset of a signed-source exact retry work plan.

Only an isolated append-only cache is written. No automatic production
import, budget increase, or estimate is permitted. Resume the same selection
by validating existing immutable retry proofs rather than recomputing them.
"""
import argparse
import hashlib
import json
from pathlib import Path

from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_retry_plan as planner
from . import exact_likelihood_worker as worker
from . import read_metrics_core as core

SCHEMA = "ivanka.exact-likelihood-retry-work-plan.v1"


def select(plan, snapshot, *, max_measured, max_cells, max_refused):
    exact.require(plan.get("schema") == SCHEMA
                  and plan.get("snapshot_commit") == snapshot
                  and plan.get("qualification_claim") is False
                  and plan.get("retry_cell_budget") == exact.RETRY_CELL_BUDGET,
                  "invalid retry work plan identity")
    exact.require(all(type(n) is int and n >= 0 for n in
                      (max_measured, max_cells, max_refused))
                  and (max_measured or max_refused),
                  "explicit nonnegative batch bounds required")
    rows = plan.get("rows")
    exact.require(isinstance(rows, list), "invalid retry plan rows")
    seen = set()
    candidates = []
    for row in rows:
        exact.require(isinstance(row, dict), "invalid retry plan row")
        pin = row.get("binding_sha256")
        exact.require(isinstance(pin, str) and len(pin) == 64
                      and all(c in "0123456789abcdef" for c in pin)
                      and pin not in seen, "invalid or duplicate retry binding")
        seen.add(pin)
        status = row.get("status")
        exact.require(status in ("within_retry_budget", "retry_budget_exceeded",
                                 "unavailable"), "invalid retry plan status")
        if status == "unavailable":
            continue
        old, new = row.get("prior_charged_cells"), row.get("retry_charged_cells")
        exact.require(type(old) is int and type(new) is int
                      and exact.CELL_BUDGET < old <= new
                      and (new <= exact.RETRY_CELL_BUDGET) ==
                          (status == "within_retry_budget"),
                      "invalid retry work charge")
        candidates.append(row)
    chosen, charged, measured, refused = {}, 0, 0, 0
    for row in sorted(candidates, key=lambda r: (
            r["status"] != "retry_budget_exceeded",
            r["retry_charged_cells"], r["binding_sha256"])):
        if row["status"] == "retry_budget_exceeded":
            if refused >= max_refused:
                continue
            refused += 1
        else:
            if measured >= max_measured or charged + row["retry_charged_cells"] > max_cells:
                continue
            measured += 1
            charged += row["retry_charged_cells"]
        chosen[row["binding_sha256"]] = row
    return chosen, charged


def run(report, sources, primary, isolated, plan, snapshot, *,
        max_measured, max_cells, max_refused):
    exact.require(primary.readonly and not isolated.readonly
                  and primary.root != isolated.root
                  and primary.root not in isolated.root.parents
                  and isolated.root not in primary.root.parents,
                  "primary and isolated retry caches must be distinct and nonnested")
    exact.verify_implementation()
    exact.validate_report(report)
    chosen, charged = select(plan, snapshot, max_measured=max_measured,
                             max_cells=max_cells, max_refused=max_refused)
    # Enumerate all canonical signed jobs, then bind chosen stages only.
    groups = worker.jobs(report, primary, retry_budget=True)
    signed = {p["binding_sha256"]: p for run in report["runs"]
              if run["cohort"] in ("real", "synthetic")
              for row in run["samples"]
              for proofs in row.get(exact.KEY, {}).values() for p in proofs.values()}
    work, matched = [], set()
    for group in groups:
        reduced = []
        for job in group:
            stages = []
            for stage in job["stages"]:
                prior = job["prior_refusals"][stage]
                pin = prior["binding_sha256"]
                if pin not in chosen:
                    continue
                expected = chosen[pin]
                identity = job["base"]["source"]
                exact.require(pin not in matched and
                              all(expected[k] == identity[k]
                                  for k in ("alias", "cohort", "tool"))
                              and expected["stage"] == stage
                              and expected["prior_charged_cells"] == prior["charged_cells"]
                              and signed.get(pin, prior) == prior,
                              "retry plan differs from authenticated primary")
                matched.add(pin)
                stages.append(stage)
            if stages:
                reduced.append({**job, "stages": stages, "prior_refusals":
                                {s: job["prior_refusals"][s] for s in stages}})
        if reduced:
            work.append(reduced)
    exact.require(matched == set(chosen), "selected retry no longer matches primary cache")
    def group_cost(group):
        return sum(chosen[p["binding_sha256"]]["retry_charged_cells"]
                   for job in group for p in job["prior_refusals"].values()
                   if chosen[p["binding_sha256"]]["status"] == "within_retry_budget")
    work.sort(key=group_cost)
    results = []
    with exact.controller_lock(isolated.root):
        # Recheck the entire selection before any compute or append.
        for group in work:
            actual = planner.group_plan(sources, group)
            exact.require({r["binding_sha256"]: r for r in actual} ==
                          {p["binding_sha256"]: chosen[p["binding_sha256"]]
                           for j in group for p in j["prior_refusals"].values()},
                          "retry work plan changed")
        for group in work:
            pending = []
            for job in group:
                stages = []
                for stage in job["stages"]:
                    base = job["base"]
                    prior = job["prior_refusals"][stage]
                    exact.require(primary.get(base, stage) == prior,
                                  "primary retry proof changed")
                    old = isolated.get(base, stage)
                    if old is None:
                        isolated.put(base, stage, prior)
                        stages.append(stage)
                    elif old == prior:
                        stages.append(stage)
                    else:
                        check_result(prior, old, chosen[prior["binding_sha256"]])
                        results.append(result_row(old, chosen[prior["binding_sha256"]], True))
                if stages:
                    pending.append({**job, "stages": stages, "prior_refusals":
                                    {s: job["prior_refusals"][s] for s in stages}})
            if not pending:
                continue
            # Validate both independent results and the work plan before
            # writing any retry proof, including valid sibling stages.
            first = worker.measure_once(sources, pending, grouped=True)
            second = worker.measure_once(sources, pending)
            exact.require(first == second, "independent retry recomputation differs")
            writes = []
            for job, proofs in zip(pending, second, strict=True):
                exact.require(set(proofs) == set(job["stages"]), "incomplete retry group")
                for stage, proof in proofs.items():
                    prior = job["prior_refusals"][stage]
                    expected = chosen[prior["binding_sha256"]]
                    exact.require(primary.get(job["base"], stage) == prior,
                                  "primary retry proof changed during computation")
                    exact.validate(proof, job["base"], stage)
                    check_result(prior, proof, expected)
                    writes.append((job["base"], stage, proof, expected))
            for base, stage, proof, expected in writes:
                isolated.put(base, stage, proof)
                results.append(result_row(proof, expected, False))
    exact.verify_implementation()
    return {"schema": "ivanka.exact-likelihood-retry-batch.v1",
            "snapshot_commit": snapshot, "qualification_claim": False,
            "selected_stages": len(chosen), "planned_measured_cells": charged,
            "rows": sorted(results, key=lambda r: r["binding_sha256"])}


def check_result(prior, proof, expected):
    exact.require(exact.is_budget_retry(prior, proof)
                  and proof["charged_cells"] == expected["retry_charged_cells"]
                  and proof["status"] == ("measured" if
                      expected["status"] == "within_retry_budget" else "budget_exceeded"),
                  "retry proof differs from selected work plan")


def result_row(proof, expected, reused):
    return {**expected, "result_status": proof["status"], "value": proof["value"],
            "reused": reused, "proof_sha256": exact.digest(proof)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root", type=Path, required=True)
    parser.add_argument("--sibling-registry", type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions", type=Path)
    parser.add_argument("--primary-cache", type=Path, required=True)
    parser.add_argument("--isolated-cache", type=Path, required=True)
    parser.add_argument("--snapshot-repository", type=Path, required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--max-measured", type=int, required=True)
    parser.add_argument("--max-cells", type=int, required=True)
    parser.add_argument("--max-refused", type=int, required=True)
    opts = vars(parser.parse_args())
    root, sibling, pin, versions, primary, isolated, repo, snapshot, path, planpin, mm, mc, mr = (
        opts.pop(k) for k in ("px_root", "sibling_registry", "sibling_sha256",
                             "registry_versions", "primary_cache", "isolated_cache",
                             "snapshot_repository", "snapshot", "plan", "plan_sha256",
                             "max_measured", "max_cells", "max_refused"))
    raw = path.read_bytes()
    exact.require(hashlib.sha256(raw).hexdigest() == planpin, "retry plan digest differs")
    target = isolated.resolve()
    for p in (*opts.values(), root, primary, repo, versions, sibling, path):
        if isinstance(p, Path):
            source = p.resolve()
            exact.require(not source.is_relative_to(target)
                          and (not p.is_dir() or not target.is_relative_to(source)),
                          "isolated cache overlaps source evidence")
    frame = branch_data.read_local_commit(repo, snapshot)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    result = run(report, worker.Sources(opts, root, sibling, pin, versions),
                 exact.Cache(primary, readonly=True), exact.Cache(isolated),
                 json.loads(raw), snapshot, max_measured=mm, max_cells=mc, max_refused=mr)
    print(json.dumps({**result, "plan_sha256": planpin}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
