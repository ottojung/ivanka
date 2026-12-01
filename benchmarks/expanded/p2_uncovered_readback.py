"""Source-bound uncovered physical candidate diagnostics; no P0 reopening.

Read the archived 198-case alpha7 campaign and its original plan, execution,
posthoc score, and input witnesses. Pair candidate and original rivals using
the explicit original-seven uncovered registry. No assembly or mutation.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path

from benchmarks.assembler_bench.current_exact import key, sha, require
from benchmarks.assembler_bench.current_inputs import physical_pairs, PANEL
from benchmarks.uncovered_consensus import METHOD, LOW_COVERAGE_METHOD, PHYSICAL_ORIGIN
from benchmarks.uncovered_scoring import evaluate, physical_panel

SCHEMA = "ivanka.p2.uncovered-physical-readback.v1"


def score_case(job):
    alias, sample_hash, folder, receipt_hash, expected, panel = job
    r = evaluate(folder, panel=panel)
    require(sha(folder / "prospective-execution.json") == receipt_hash
            and r["covered"]["output_sha256"] == expected["candidate_conseq_sha256"]
            and r["covered"]["score"] == expected["candidate_score"],
            "physical candidate historical score differs")
    return {"alias": alias, "case_sha256": sample_hash, "receipt_sha256": receipt_hash,
            "rescore": r, "archive_provenance": "retained_sibling_snapshot"}


def collect(args):
    source = args.archive.resolve()
    plan_path = source / "frozen-physical-plan.json"
    require(sha(plan_path) == args.plan_sha256, "physical candidate plan drift")
    plan = json.loads(plan_path.read_text())
    require(plan["candidate_rust_commit"] == args.commit
            and plan["candidate_image_id"] == args.image
            and plan["original_comparator_reruns"] == 0
            and plan["original_terminal_results_overwritten"] is False,
            "physical candidate plan identity differs")
    pairs = physical_pairs(args.witness, args.attestation)
    names = sorted(pairs)
    plan_cases = {x["sample_sha256"]: x for x in plan["cases"]}
    require(len(names) == len(plan_cases) == 198, "physical roster differs")
    require(sha(args.registry) == args.registry_sha256, "original rescore registry drift")
    registry = json.loads(args.registry.read_text())
    require(registry["schema"] == "ivanka.current-uncovered-alignment-readback.v1"
            and registry["method"] == METHOD and registry["low_coverage_method"] == LOW_COVERAGE_METHOD,
            "original rescore registry method differs")
    panel = physical_panel(args.projects, args.hxb2, PANEL)
    jobs, rivals = [], {}
    for i, name in enumerate(names, 1):
        alias = f"R{i:03d}"
        sample_hash = hashlib.sha256(name.encode()).hexdigest()
        spec = plan_cases[sample_hash]
        folder = source / "physical-cases" / sample_hash
        require(folder.resolve() == folder, "physical candidate path drift")
        receipt = folder / "prospective-execution.json"
        receipt_hash = sha(receipt)
        e = json.loads(receipt.read_text())
        p = json.loads((folder / "posthoc_score.json").read_text())
        hashes = [item["sha256"] for item in pairs[name]]
        require(spec["sample"] == name and e["sample_sha256"] == p["case_sha256"] == sample_hash
                and e["candidate_rust_commit"] == args.commit
                and e["candidate_image_id"] == p["candidate_image_sha256"] == args.image
                and e["input_sha256"] == hashes
                and e["status"] == "success" and e["exit_code"] == 0
                and e["original_checkpoint_sha256"] == spec["original_checkpoint_sha256"]
                and e["source_frozen_manifest_sha256"] == plan["frozen_manifest_sha256"]
                and p["candidate_execution_receipt_sha256"] == receipt_hash
                and e["final_conseq_sha256"] == p["candidate_conseq_sha256"]
                and p["reference_panel_sha256"] == PANEL,
                "physical candidate source binding differs")
        jobs.append((alias, sample_hash, folder, receipt_hash, p, panel))
        rivals[alias] = {}
        for tool in ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet"):
            r = registry["entries"].get(key("real", name, tool))
            if r is None:
                continue
            require(r["source"]["read_sha256"] == hashes
                    and r["rescore"]["uncovered"]["score_origin"] == PHYSICAL_ORIGIN,
                    "physical rival source differs")
            rivals[alias][tool] = r["rescore"]["uncovered"]["score"]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, candidate in enumerate(pool.map(score_case, jobs), 1):
            alias = candidate["alias"]
            values = rivals[alias]
            score = candidate["rescore"]["uncovered"]["score"]
            comparison = {t: score - q for t, q in values.items()}
            rows.append({"alias": alias, "candidate": candidate, "rival_scores": values,
                         "differences": comparison})
            if i % 20 == 0:
                print("P2_UNCOVERED", i, "/", len(jobs), flush=True)
    summary = {"schema": SCHEMA, "score_origin": PHYSICAL_ORIGIN,
               "source_commit": args.commit, "image_sha256": args.image,
               "plan_sha256": args.plan_sha256, "original_registry_sha256": args.registry_sha256,
               "rows": rows}
    with args.out.open("x") as f:
        json.dump(summary, f, sort_keys=True, separators=(",", ":"))
    print("P2_UNCOVERED_VERIFIED", len(rows), sha(args.out), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "witness", "attestation", "registry", "projects", "hxb2", "out"):
        p.add_argument("--" + arg, type=Path, required=True)
    for arg in ("plan-sha256", "registry-sha256", "commit", "image"):
        p.add_argument("--" + arg, required=True)
    p.add_argument("--workers", type=int, default=3)
    collect(p.parse_args())


if __name__ == "__main__":
    main()
