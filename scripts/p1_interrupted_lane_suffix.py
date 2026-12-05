"""Plan only an unissued suffix after an interrupted or preflight-stopped lane.

Never reconstruct a missing controller summary, retry an interrupted result,
or change historical evidence. The stopped lane must remain retired.
"""
import argparse
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from scripts import p1_selected_queue as queue  # noqa: E402
from scripts.p1_preflight_recovery_proof import absent, ordinary, require  # noqa: E402
from benchmarks.expanded.p1_selected_readback import partial_batch  # noqa: E402
from benchmarks.fail_closed_guard import lease, resource_pool  # noqa: E402

SCHEMA = "ivanka.p1.interrupted-lane-suffix.v1"


def authority_absent(owners, lane_owner, auth, root):
    """Independent durable no-grant/no-consumption/no-lease/no-claim proof."""
    ledger = auth / queue.core.runner.SLOT_LEDGER_NAME
    require(ordinary(ledger), "operator ledger unavailable")
    require(ordinary(lease.path(root)), "lease journal unavailable")
    def belongs(value):
        return isinstance(value, str) and value.startswith(lane_owner + "-")
    with resource_pool.locked(auth / queue.core.runner.SLOT_AUTH_LOCK.name):
        for line in ledger.read_text().splitlines():
            event = json.loads(line)
            require(event["schema"] == "ivanka.p1.slot-consumption.v1"
                    and isinstance(event["owner"], str), "operator ledger schema differs")
            require(event["owner"] not in owners, "suffix slot consumption exists")
        grants = auth / "parallel-grants"
        require(grants.is_dir() and grants.resolve() == grants, "grant directory unavailable")
        for path in grants.iterdir():
            require(ordinary(path), "ambiguous grant entry")
            grant = json.loads(path.read_bytes())
            require(grant["schema"] == "ivanka.p1.operator-slot.v1"
                    and isinstance(grant["owner"], str), "grant schema differs")
            require(grant["owner"] not in owners, "suffix grant exists")
    with resource_pool.locked(root / ".resource-pool.lock"):
        events = lease.events(root)
        require(not any(lease._owner_of(e) in owners or e.get("lease") in owners
                        for e in events), "suffix lease history exists")
        require(not any(belongs(lease._owner_of(e)) and e["state"] not in lease.CLOSED
                        for e in lease.latest(events).values()), "old lane still has live lease")
        _, digest = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and directory.resolve() == directory, "claim directory unavailable")
        for path in directory.iterdir():
            row, _ = resource_pool._parse(path, digest)
            require(not belongs(row["lease_owner"]) and not belongs(row["lease_id"]),
                    "old lane still has claim")
    return {"checked_owners": sorted(owners), "execution_authority_absent": True}


def classify(path, cases, summary):
    """Take only absent suffix entries or a known log-only preflight refusal."""
    rows = {}
    if summary is not None:
        require([r["case"] for r in summary] == cases, "controller roster differs")
        rows = {r["case"]: r for r in summary}
    candidates, excluded = [], []
    for case in cases:
        home = path / case
        row = rows.get(case)
        if absent(home):
            require(row is None or row["status"] in (
                "not_launched_after_failure", "not_launched_after_local_drain",
                "not_launched_after_infrastructure_error", "admission_wait_expired"
            ) and not row.get("deferred_attempts"), "absent attempt not classified unissued")
            candidates.append(case)
        elif (row is not None and row.get("status") == "preflight_refused"
              and row.get("returncode") == 1 and not row.get("deferred_attempts")
              and not any(k in row for k in ("evidence_root", "requested_utc", "child_returncode"))
              and home.is_dir() and home.resolve() == home
              and {p.name for p in home.iterdir()} == {"controller.log"}
              and ordinary(home / "controller.log")
              and "fatal: cannot change to " in (home / "controller.log").read_text()
              and "subprocess.CalledProcessError:" in (home / "controller.log").read_text()):
            candidates.append(case)
        else:
            require(not candidates, "attempt exists after unissued suffix")
            excluded.append(case)
    return candidates, excluded


def prepare(doc, lane, pin, new_owner, *, proof=authority_absent, read=partial_batch):
    require(doc["owner"] != new_owner and doc["slots"] == 1, "requires distinct serial lane")
    require(lane.is_dir() and lane.resolve() == lane and ordinary(lane / "lane.lock"),
            "stopped lane unavailable")
    binding = json.loads((lane / "lane.json").read_bytes())
    require(binding == {"schema": queue.SCHEMA, "plan_sha256": pin, "owner": doc["owner"],
                        "qualification_claim": False}, "lane identity differs")
    with resource_pool.locked(lane / "lane.lock", blocking=False):
        for i, batch in enumerate(doc["batches"]):
            path = lane / f"batch-{i:04d}"
            receipt = lane / f"receipt-{i:04d}.json"
            if ordinary(receipt):
                r = json.loads(receipt.read_bytes())
                require(r == {"schema": queue.RECEIPT, "plan_sha256": pin, "batch": i,
                              "readback_sha256": queue.core.sha(lane / f"readback-{i:04d}.json"),
                              "summary_sha256": queue.core.sha(path / "controller-summary.json"),
                              "campaign_sha256": queue.core.sha(path / "campaign.json"),
                              "qualification_claim": False}, "prior lane receipt drift")
                continue
            require(absent(receipt) and absent(lane / f"readback-{i:04d}.json")
                    and path.is_dir() and path.resolve() == path, "ambiguous stopped batch")
            camp_file = path / "campaign.json"
            require(ordinary(camp_file), "campaign absent")
            camp = json.loads(camp_file.read_bytes())
            require(camp["schema"] == "ivanka.core.parallel-campaign.v1"
                    and camp["owner"] == f'{doc["owner"]}-{i:04d}'
                    and camp["armed"] is True and camp["producer_slots"] == 1
                    and camp["explicit_case_list"] == batch["cases"]
                    and camp["candidate_source_commit"] == batch["source"]
                    and camp["candidate_image"] == batch["image"]
                    and camp["receipt_sha256"] == batch["receipt_sha256"]
                    and camp["runner_sha256"] == batch["runner_sha256"], "campaign identity differs")
            summary_file = path / "controller-summary.json"
            require(absent(summary_file) or ordinary(summary_file), "ambiguous summary")
            summary = None if absent(summary_file) else json.loads(summary_file.read_bytes())["controllers"]
            cases, excluded = classify(path, batch["cases"], summary)
            require(cases, "no safe suffix in interrupted batch")
            batches = [{**batch, "cases": cases}]
            owners = {f'{doc["owner"]}-{i:04d}-{case}' for case in cases}
            for j, b in enumerate(doc["batches"][i+1:], i+1):
                require(all(absent(lane / name) for name in (
                    f"batch-{j:04d}", f"receipt-{j:04d}.json", f"readback-{j:04d}.json")),
                    "later execution evidence exists")
                owners.update(f'{doc["owner"]}-{j:04d}-{case}' for case in b["cases"])
                batches.append(b)
            measured = read(doc, batch, path, i)
            verified = proof(owners, doc["owner"], queue.core.runner.SLOT_AUTH_ROOT,
                             Path(queue.core.runner.DEFAULT_LEASE_ROOT))
            report = {"schema": SCHEMA, "prior_plan_sha256": pin, "prior_lane": str(lane),
                      "stopped_batch": i, "campaign_sha256": queue.core.sha(camp_file),
                      "controller_summary_sha256": None if summary is None else queue.core.sha(summary_file),
                      "excluded_attempts": excluded, "partial_readback": measured,
                      "authority_proof": verified, "qualification_claim": False}
            return {**doc, "owner": new_owner, "batches": batches,
                    "recovery": {"schema": SCHEMA, "prior_plan_sha256": pin,
                                 "prior_lane": str(lane), "stopped_batch": i}}, report
    raise ValueError("lane already complete")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--lane", type=Path, required=True)
    p.add_argument("--new-owner", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    doc = queue.pinned(a.plan, a.plan_sha256)
    inventory = queue.pinned(doc["inventory_path"], doc["inventory_sha256"])
    queue.validate(doc, inventory)
    successor, report = prepare(doc, a.lane, a.plan_sha256, a.new_owner)
    seen = queue.validate(successor, inventory)
    a.out.mkdir(mode=0o700)
    resource_pool._create(a.out / "successor-plan.json", successor)
    resource_pool._create(a.out / "interruption-proof.json", report)
    print("RECOVERY_PREPARED_ONLY", len(seen), queue.core.sha(a.out / "successor-plan.json"))


if __name__ == "__main__":
    main()
