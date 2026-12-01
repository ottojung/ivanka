"""Prepare a receipt-bound two-successful-pilot registry; never activate it."""
import argparse
import os
from pathlib import Path

from . import exploratory_policy as policy, px_cohort_scheduler as sched
from . import px_candidate_pilots as pilots, px_candidate_proof as proof
from .px_version_archive import _candidate, _save


def candidate(active, staged, tool):
    before, staged_data = policy.checked(active), policy.checked(staged)
    old, item = _candidate(before, tool), _candidate(staged_data, tool)
    image = proof.read(item["image_evidence"]["path"])
    proof.require(item["status"] == "image-pinned"
                  and old["image_sha256"] != item["image_sha256"]
                  and image.get("parent_image_sha256") == old["image_sha256"]
                  and image.get("parent_image_receipt_sha256") == old["image_evidence"]["sha256"]
                  and old["source_commit"] == item["source_commit"]
                  and before["adapter_branch_commits"][tool] ==
                  staged_data["adapter_branch_commits"][tool],
                  "staged image is not a source-bound replacement of the active image")
    return before, item


def prepare(root, active, staged, tool, launch_source, events_log, *, owner,
            names=None, pilot_stages=None, launch_sources=None):
    before, item = candidate(active, staged, tool)
    stop = root / "STOP"
    proof.require(owner and stop.is_file() and not stop.is_symlink()
                  and stop.read_text().strip() == owner,
                  "replacement preparation requires exact coordinator STOP")
    # Preserve previously completed pilots in their original immutable paths.
    # Each override is still verified against the same candidate image and
    # exact guarded argv, including the original output mount and timer.
    results = {cohort: pilots.verify(
        root, (pilot_stages or {}).get(cohort) or staged.parent, item, cohort,
        (launch_sources or {}).get(cohort) or launch_source,
        events_log=events_log, name=(names or {}).get(cohort))
               for cohort in ("physical", "synthetic")}
    proof.require(stop.read_text().strip() == owner
                  and policy.checked(active) == before, "active boundary changed")
    receipt = dict(schema="ivanka.exploratory.pilot.receipt.v1", tool_id=tool,
                   image_sha256=item["image_sha256"], source_commit=item["source_commit"],
                   adapter_commit=before["adapter_branch_commits"][tool],
                   image_receipt_sha256=item["image_evidence"]["sha256"],
                   qualifying=False, **results)
    path = root / "receipts" / f"pilot-{tool}-{item['image_sha256'][:16]}-dual.json"
    _save(path, sched._json_bytes(receipt))
    updated = dict(item, status="pilot",
                   pilot_evidence=dict(path=str(path), sha256=sched.sha256_file(path)))
    before["candidates"] = [updated if x["id"] == tool else x for x in before["candidates"]]
    replacement = staged.parent / "replacement-registry.json"
    _save(replacement, sched._json_bytes(before))
    policy.checked(replacement)
    return replacement


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "active", "staged", "launch-source", "events-log"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--tool", choices=sorted(policy.EXPERIMENTAL), required=True)
    parser.add_argument("--verify-only", choices=("physical", "synthetic"))
    parser.add_argument("--container-name")
    parser.add_argument("--physical-name")
    parser.add_argument("--synthetic-name")
    for cohort in ("physical", "synthetic"):
        parser.add_argument(f"--{cohort}-stage", type=Path)
        parser.add_argument(f"--{cohort}-launch-source", type=Path)
    args = parser.parse_args()
    stages = {cohort: getattr(args, cohort + "_stage")
              for cohort in ("physical", "synthetic")}
    sources = {cohort: getattr(args, cohort + "_launch_source")
               for cohort in ("physical", "synthetic")}
    _, item = candidate(args.active, args.staged, args.tool)
    if args.verify_only:
        cohort = args.verify_only
        result = pilots.verify(args.root, stages[cohort] or args.staged.parent,
                               item, cohort, sources[cohort] or args.launch_source,
                               events_log=args.events_log, name=args.container_name)
        print("VERIFIED", args.verify_only, result["canonical_alias"],
              result["image_sha256"], result["argv_sha256"])
    else:
        print(prepare(args.root, args.active, args.staged, args.tool,
                      args.launch_source, args.events_log, owner=os.getenv("PX_STOP_OWNER"),
                      names={"physical": args.physical_name, "synthetic": args.synthetic_name},
                      pilot_stages=stages, launch_sources=sources))


if __name__ == "__main__":
    main()
