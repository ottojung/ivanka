"""Prepare a same-image launcher amendment at a proven clean lane boundary.

Keep the old spec, all sealed batches and scientific contracts. Only a
never-launched suffix receives a new owner and launcher identity. No
dispatch, retries of measured failures, guard bypass or qualification.
"""
import argparse
import copy
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.expanded import p1_selected_readback as rb  # noqa: E402
from benchmarks.fail_closed_guard import lease, resource_pool  # noqa: E402
from scripts import p1_selected_lane_observer as observer  # noqa: E402
from scripts import p1_selected_lane_recovery as recovery  # noqa: E402
from scripts import p1_selected_queue as q  # noqa: E402

SCHEMA = "ivanka.p1.selected-launcher-repin.v1"


def no_live_owner(doc, root):
    owners = {f'{doc["owner"]}-{i:04d}-{case}'
              for i, batch in enumerate(doc["batches"]) for case in batch["cases"]}
    with resource_pool.locked(root / ".resource-pool.lock", shared=True):
        events = lease.latest(lease.events(root)).values()
        q.require(not any(e.get("owner") in owners and e.get("state") not in lease.CLOSED
                          for e in events), "predecessor lease remains active")
        for path in resource_pool._directory(root).glob("*.json"):
            row = q.pinned(path, q.core.sha(path))
            q.require(row["lease_owner"] not in owners, "predecessor resource claim remains")


def prepare(prior, prior_pin, inv, lane, runner, runner_pin, owner, *,
            root, active=no_live_owner, suffix=recovery.prepare,
            terminal=observer.terminal_marker):
    q.require(prior["schema"] == rb.SCHEMA and prior["qualification_claim"] is False,
              "invalid prior readback")
    q.require(lane in prior["lanes"] and prior["lanes"].count(lane) == 1,
              "predecessor not uniquely in prior specification")
    doc = q.pinned(lane["plan_path"], lane["plan_sha256"])
    q.require(all(doc[k] == prior[k] for k in ("inventory_path", "inventory_sha256")),
              "inventory differs")
    tasks = q.validate(doc, inv)
    q.require(all(b["tool"] != "ivanka" or (b["source"] == prior["candidate_source"]
              and b["image"] == prior["candidate_image"]) for b in doc["batches"]),
              "predecessor candidate contract differs")
    owners = set()
    for item in prior["lanes"]:
        old = q.pinned(item["plan_path"], item["plan_sha256"])
        q.require(old["owner"] not in owners, "duplicate predecessor owner")
        owners.add(old["owner"])
        q.require(old.get("launcher_repin", {}).get("prior_plan_sha256")
                  != lane["plan_sha256"], "predecessor already repinned")
    q.require(owner not in owners, "successor owner already used")
    old_root = Path(lane["out"])
    drain = old_root / "DRAIN"
    q.require(old_root.is_absolute() and old_root.resolve() == old_root
              and drain.is_file() and not drain.is_symlink()
              and terminal(old_root) == 2, "predecessor not cleanly drained")
    drain_pin = q.core.sha(drain)
    active(doc, root)
    successor, prefix = suffix(doc, old_root, lane["plan_sha256"], owner)
    info = successor["recovery"]
    q.require(info["controller_summary_sha256"] is None
              and prefix == {"original_batches": [], "calibration_readback": None},
              "requires an untouched batch boundary")
    start = info["stopped_batch"]
    q.require(type(start) is int and 0 <= start < len(doc["batches"])
              and successor["batches"] == doc["batches"][start:],
              "suffix identity differs")
    r = Path(runner)
    q.require(r.is_absolute() and r.resolve() == r and r.is_file()
              and q.core.sha(r) == runner_pin, "new launcher identity differs")
    successor = copy.deepcopy(successor)
    q.require(all(b["runner_sha256"] != runner_pin for b in successor["batches"]),
              "launcher amendment must change identity")
    for b in successor["batches"]:
        b.update(runner_path=str(r), runner_sha256=runner_pin)
    wanted = {(b["tool"], c) for b in doc["batches"][start:] for c in b["cases"]}
    q.require(q.validate(successor, inv) == wanted and wanted <= tasks,
              "successor roster differs")
    # Reconfirm every scientific field, including calibration and build
    # receipt pins, after changing the launcher.
    for old, new in zip(doc["batches"][start:], successor["batches"], strict=True):
        q.require({k: v for k, v in old.items() if not k.startswith("runner_")} ==
                  {k: v for k, v in new.items() if not k.startswith("runner_")},
                  "scientific contract changed")
    active(doc, root)
    q.require(drain.is_file() and not drain.is_symlink()
              and q.core.sha(drain) == drain_pin and terminal(old_root) == 2,
              "predecessor drain identity changed")
    successor["launcher_repin"] = {"schema": SCHEMA,
                                   "prior_spec_sha256": prior_pin,
                                   "prior_plan_sha256": lane["plan_sha256"],
                                   "stopped_batch": start,
                                   "drain_sha256": drain_pin,
                                   "runner_sha256": runner_pin,
                                   "qualification_claim": False}
    return successor, len(wanted)


def write(out, prior, successor):
    q.require(out.is_absolute() and out.resolve() == out and not out.exists(),
              "fresh repin evidence root required")
    out.mkdir(mode=0o700)
    plan = out / "successor-plan.json"
    spec = out / "selected-readback-spec.json"
    resource_pool._create(plan, successor)
    p = copy.deepcopy(prior)
    p["lanes"].append({"plan_path": str(plan), "plan_sha256": q.core.sha(plan),
                       "out": str(out / "successor-queue")})
    resource_pool._create(spec, p)
    return q.core.sha(spec)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior-spec", type=Path, required=True)
    p.add_argument("--prior-spec-sha256", required=True)
    p.add_argument("--prior-lane", type=Path, required=True)
    p.add_argument("--runner", type=Path, required=True)
    p.add_argument("--runner-sha256", required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--root", type=Path, default=Path(q.core.runner.DEFAULT_LEASE_ROOT))
    a = p.parse_args(argv)
    prior = q.pinned(a.prior_spec, a.prior_spec_sha256)
    inv = q.pinned(prior["inventory_path"], prior["inventory_sha256"])
    matches = [x for x in prior["lanes"] if x["out"] == str(a.prior_lane)]
    q.require(len(matches) == 1, "prior lane not unique")
    successor, count = prepare(prior, a.prior_spec_sha256, inv, matches[0],
                               a.runner, a.runner_sha256, a.owner, root=a.root)
    pin = write(a.out, prior, successor)
    from benchmarks.assembler_bench.version_publication import register_if_installed
    register_if_installed("selected", a.out / "selected-readback-spec.json", pin,
                          preferred=True)
    print("LAUNCHER_REPIN_PREPARED_ONLY", count, pin, flush=True)


if __name__ == "__main__":
    main()
