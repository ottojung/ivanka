"""Read-only, identity-validated inspection of the shared parallel pool.

Admission is authoritative and mutating; operators still need an honest
non-mutating view. Ad-hoc inspection of the claim JSON trusts fields that
admission never trusts: it counts a claim whose controller died, a lease
owned by someone else, or a peer whose heartbeat is stale as live capacity.
This module reads the same records as admission and reports each claim's
proven state instead of its declared one. It never creates, locks, retires,
releases or admits anything, and it never treats an unreadable record as
clear.
"""
import argparse
import json
from pathlib import Path

from . import heartbeat, lease, proc, resource_pool, watchdog
from .errors import GuardExceeded
from .resource_budget import CORE

SCHEMA = "ivanka.parallel.pool-status.v1"
BOUNDARIES = ("STOP", "P1_BOUNDARY_CLAIM")


def _controller(owner, table):
    """Classify the claim's controller against one exact process table."""
    if (not isinstance(owner, dict) or type(owner.get("pid")) is not int
            or owner["pid"] <= 0):
        return "unavailable"
    if table.get(owner["pid"]) is None:
        return "absent"
    try:
        observed = heartbeat.identity(owner["pid"], table)
    except GuardExceeded:
        return "unavailable"
    return "live" if observed == owner else "reused"


def _lease_state(root, row, event, *, journal_error=None):
    """Prove one claim's lease event the way Slot admission does."""
    ident = row["lease_id"]
    owner = row.get("lease_owner")
    if not isinstance(owner, str) or not owner:
        return {"state": event.get("state") if event else "absent",
                "proven": False, "reason": "lease_owner"}
    if event is None:
        if journal_error is not None:
            return {"state": "unreadable", "proven": False,
                    "reason": journal_error}
        return {"state": "absent", "proven": True}
    state = event.get("state")
    if state in lease.CLOSED:
        return {"state": state, "proven": True}
    if lease._owner_of(event) != owner or event.get("mode") != "pilot":
        return {"state": state, "proven": False, "reason": "owner_or_mode"}
    try:
        beat = watchdog.read_heartbeat(heartbeat.path(root, ident), worker=ident)
    except GuardExceeded as exc:
        return {"state": state, "proven": False, "reason": exc.reason}
    controller = row.get("controller")
    if (not isinstance(controller, dict)
            or beat.get("pid") != controller.get("pid")
            or beat.get("fingerprint") != tuple(controller.get("fingerprint") or ())
            or beat.get("cmdline_sha") != controller.get("cmdline_sha")
            or (event.get("cid") is not None
                and beat.get("cid") not in (None, event["cid"]))):
        return {"state": state, "proven": False, "reason": "heartbeat_mismatch"}
    return {"state": state, "proven": True, "cid": event.get("cid")}


def _capacity(budget, requests):
    """Honest counts of parsed claims, even when the budget is exceeded."""
    core = sum(request.priority in CORE for request in requests)
    background = len(requests) - core
    return {
        "core_slots": budget.core_slots, "core_claimed": core,
        "core_free": max(0, budget.core_slots - core),
        "background_slots": budget.background_slots,
        "background_claimed": background,
        "background_free": max(0, budget.background_slots - background),
        "core_available": core < budget.core_slots,
        "background_available": background < budget.background_slots,
        "within_budget": (core <= budget.core_slots
                          and background <= budget.background_slots),
    }


def read(root, *, snapshot=proc.snapshot):
    """Return one advisory status document; never raise for pool damage.

    Each record is identity-checked independently, but the document is not
    an atomic admission transaction: a concurrent arm may change the pool
    while it is read. A damaged or ambiguous record is reported as blocking,
    never as free capacity.
    """
    root = Path(root)
    if not root.is_dir():
        raise ValueError("pool root must be a directory")
    snapshot = snapshot or proc.snapshot
    report = {"schema": SCHEMA, "root": str(root), "snapshot": "advisory_non_atomic",
              "boundary": {name: resource_pool.boundary_present(root / name)
                           for name in BOUNDARIES},
              "budget": None, "claims": [], "unclaimed_active_leases": [],
              "capacity": None, "blocking": [], "admission_ready": False}
    for name, present in report["boundary"].items():
        if present:
            report["blocking"].append("boundary:" + name)
    try:
        budget, digest = resource_pool.read_budget(root)
    except (GuardExceeded, OSError, ValueError, KeyError, TypeError,
            AttributeError) as exc:
        report["blocking"].append(getattr(exc, "reason", "parallel_budget_unreadable"))
        return report
    report["budget"] = {"sha256": digest, "core_slots": budget.core_slots,
                        "background_slots": budget.background_slots,
                        "threads": budget.threads,
                        "arm_memory_bytes": budget.arm_memory_bytes,
                        "admission_memory_bytes": budget.admission_memory_bytes}
    try:
        directory = resource_pool._directory(root)
        if directory.is_symlink() or not directory.is_dir():
            raise GuardExceeded("parallel_claim_unreadable")
        table = snapshot()
    except (GuardExceeded, OSError) as exc:
        report["blocking"].append(getattr(exc, "reason", "pool_unreadable"))
        return report
    # A damaged lease journal blocks admission, but it must not hide the
    # independently readable claim and controller evidence.
    current, journal_error = {}, None
    try:
        current = lease.latest(lease.events(root))
    except (GuardExceeded, OSError, ValueError) as exc:
        journal_error = getattr(exc, "reason", "journal_unreadable")
        report["blocking"].append(journal_error)
    try:
        paths = sorted(directory.iterdir())
    except OSError:
        report["blocking"].append("parallel_claim_unreadable")
        return report
    requests, known = [], set()
    for path in paths:
        item = {"name": path.name}
        report["claims"].append(item)
        try:
            row, request = resource_pool._parse(path, digest)
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError) as exc:
            reason = getattr(exc, "reason", "parallel_claim_unreadable")
            item.update(parsed=False, reason=reason)
            report["blocking"].append("claim:" + path.name + ":" + reason)
            continue
        ident = row["lease_id"]
        item.update(parsed=True, lease_id=ident,
                    lease_owner=row.get("lease_owner"),
                    priority=request.priority, key=request.key,
                    controller=_controller(row.get("controller"), table),
                    lease=_lease_state(root, row, current.get(ident),
                                       journal_error=journal_error))
        requests.append(request)
        if ident in known:
            item["duplicate"] = True
            report["blocking"].append("duplicate_lease:" + ident)
        known.add(ident)
        if item["controller"] != "live":
            report["blocking"].append("controller_" + item["controller"] + ":" + ident)
        if not item["lease"]["proven"]:
            report["blocking"].append(
                "lease:" + ident + ":" + str(item["lease"].get("reason")))
    for ident, event in sorted(current.items()):
        if ident not in known and event.get("state") not in lease.CLOSED:
            report["unclaimed_active_leases"].append(ident)
            report["blocking"].append("unclaimed_active_lease:" + ident)
    report["capacity"] = _capacity(budget, requests)
    if not report["capacity"]["within_budget"]:
        report["blocking"].append("active_claims_exceed_budget")
    report["admission_ready"] = not report["blocking"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = read(args.root)
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0 if report["admission_ready"] else 1
    print("pool", report["root"], "ready" if report["admission_ready"] else "blocked")
    for name, present in report["boundary"].items():
        print(" boundary", name, "present" if present else "absent")
    capacity = report["capacity"]
    if capacity is not None:
        print(" capacity core %d/%d free %d; background %d/%d free %d"
              % (capacity["core_claimed"], capacity["core_slots"],
                 capacity["core_free"], capacity["background_claimed"],
                 capacity["background_slots"], capacity["background_free"]))
    for claim in report["claims"]:
        lease_state = claim.get("lease", {}).get("state")
        print(" claim", claim["name"][:16], claim.get("priority"),
              "controller", claim.get("controller"), "lease", lease_state)
    for reason in report["blocking"]:
        print(" blocking", reason)
    return 0 if report["admission_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
