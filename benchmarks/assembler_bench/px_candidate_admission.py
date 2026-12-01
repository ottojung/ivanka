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


def prepare(root, active, staged, tool, launch_source, events_log, *, owner, names=None):
    before, item = candidate(active, staged, tool)
    stop = root / "STOP"
    proof.require(owner and stop.is_file() and not stop.is_symlink()
                  and stop.read_text().strip() == owner,
                  "replacement preparation requires exact coordinator STOP")
    results = {cohort: pilots.verify(root, staged.parent, item, cohort,
                                    launch_source, events_log=events_log,
                                    name=(names or {}).get(cohort))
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
    args = parser.parse_args()
    _, item = candidate(args.active, args.staged, args.tool)
    if args.verify_only:
        result = pilots.verify(args.root, args.staged.parent, item, args.verify_only,
                               args.launch_source, events_log=args.events_log,
                               name=args.container_name)
        print("VERIFIED", args.verify_only, result["canonical_alias"],
              result["image_sha256"], result["argv_sha256"])
    else:
        print(prepare(args.root, args.active, args.staged, args.tool,
                      args.launch_source, args.events_log, owner=os.getenv("PX_STOP_OWNER"),
                      names={"physical": args.physical_name, "synthetic": args.synthetic_name}))


if __name__ == "__main__":
    main()
