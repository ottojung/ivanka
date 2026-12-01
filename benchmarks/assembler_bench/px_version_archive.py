"""Replace a PX image without relabeling or deleting its observations.

Existing STOP and exclusive worker lock provide the boundary. The scheduler
already treats checkpoints of other plans as stale, so only the active
registry, handoff and index need to change. A durable archive plan permits
idempotent completion after interruption; no second scheduler is involved.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path

from . import exploratory_policy as policy, px_cohort_scheduler as sched
from . import px_supervisor as supervisor

SCHEMA = "ivanka.px.failed-image-transition.v1"
MEASURED_SCHEMA = "ivanka.px.measured-image-transition.v1"


def archive_path(root, tool, image):
    if tool not in policy.EXPERIMENTAL or not sched.SHA256.fullmatch(image):
        raise ValueError("invalid archived tool/image identity")
    return Path(root) / "versions" / tool / image


def _read(path):
    return json.loads(Path(path).read_bytes())


def _save(path, blob):
    if path.exists():
        if path.read_bytes() != blob:
            raise ValueError("preserved transition snapshot changed")
    else:
        sched._atomic_write(path, blob)


def _candidate(registry, tool):
    return next(x for x in registry["candidates"] if x["id"] == tool)


def _check_replacement(before, after, tool, old_image):
    old, new = _candidate(before, tool), _candidate(after, tool)
    if (old["image_sha256"] != old_image or new["image_sha256"] == old_image
            or not policy.cohort_eligible(before, tool)
            or not policy.cohort_eligible(after, tool)):
        raise ValueError("replacement requires distinct admitted image identities")
    for key in set(before) | set(after):
        if key not in ("candidates", "adapter_branch_commits") and before.get(key) != after.get(key):
            raise ValueError("unrelated registry boundary changed: " + key)
    if {x["id"]: x for x in before["candidates"] if x["id"] != tool} != {
            x["id"]: x for x in after["candidates"] if x["id"] != tool}:
        raise ValueError("unrelated assembler changed")
    if {k: v for k, v in before["adapter_branch_commits"].items() if k != tool} != {
            k: v for k, v in after["adapter_branch_commits"].items() if k != tool}:
        raise ValueError("unrelated adapter changed")
    identity = ("id", "source_repo", "source_commit", "name", "qualifying")
    if any(old.get(k) != new.get(k) for k in identity):
        raise ValueError("replacement changed the pinned upstream tool")
    pilot = _read(new["pilot_evidence"]["path"])
    if not any(pilot[c]["status"] == "success" for c in ("physical", "synthetic")):
        raise ValueError("replacement has no successful pilot")
    return new


def _paths(root, tool):
    """Only canonical case paths of this assembler, never other tools."""
    patterns = {"receipts": tool + "-*-PX-*.json",
                "receipts/attempts": tool + "-*-PX-*.json",
                "results": tool + "-*-PX-*",
                "diagnostics": tool + "-*-PX-*",
                "outputs": tool + "-PX-*",
                "outputs/attempts": tool + "-PX-*.attempt-*",
                "authorizations": tool + "-*-PX-*",
                "deferred": tool + "-*-PX-*"}
    return sorted(str(p.relative_to(root)) for directory, pattern in patterns.items()
                  for p in (root / directory).glob(pattern))


def _old_receipt(root, identifier, old, adapter, *, measured=False):
    arm = sched.arm_from_receipt(root, identifier)
    if (arm is None or sched.receipt_id(arm) != identifier
            or arm["tool_id"] != old["id"]
            or arm["source_commit"] != old["source_commit"]
            or arm["adapter_commit"] != adapter
            or arm["image_sha256"] != old["image_sha256"]):
        raise ValueError("old receipt is not bound to the archived image")
    receipt = sched.verify_receipt(root, arm)
    if receipt["outcome"] != "failure" and not measured:
        raise ValueError("cannot reset an image with a successful cohort case")
    return receipt


def _prepare(root, archive, active, replacement, tool, old_image, *, measured=False, real_data=None):
    before = policy.checked(active)
    after = policy.checked(replacement)
    new = _check_replacement(before, after, tool, old_image)
    if measured:
        pilot = _read(new["pilot_evidence"]["path"])
        if any(pilot[c]["status"] != "success" for c in ("physical", "synthetic")):
            raise ValueError("measured version replacement requires both successful pilots")
    entries = sched._load_index(root)
    subset = {k: v for k, v in entries.items() if k.startswith(tool + "-")}
    if not subset:
        raise ValueError("no old cohort receipts to archive")
    for identifier in subset:
        _old_receipt(root, identifier, _candidate(before, tool),
                     before["adapter_branch_commits"][tool], measured=measured)
    if measured:
        if real_data is None:
            raise ValueError("measured replacement requires the original physical data root")
        from .px_measured_history import cases
        snapshot = cases(root, tool, _candidate(before, tool),
                         before["adapter_branch_commits"][tool], subset, real_data)
        _save(archive / "measured-cases.json", sched._json_bytes(snapshot))
        pilot_before = _candidate(before, tool)["pilot_evidence"]
        pilot_bytes = Path(pilot_before["path"]).read_bytes()
        import hashlib
        if hashlib.sha256(pilot_bytes).hexdigest() != pilot_before["sha256"]:
            raise ValueError("old pilot receipt changed")
        _save(archive / "pilot-before.json", pilot_bytes)
    _save(archive / "registry-before.json", active.read_bytes())
    _save(archive / "registry-after.json", replacement.read_bytes())
    _save(archive / "index-before.json", sched.index_path(root).read_bytes())
    _save(archive / "receipts/index.json", sched._json_bytes(
        {"schema": sched.INDEX_SCHEMA, "entries": subset}))
    handoff = supervisor.handoff_path(root, tool)
    _save(archive / "handoff-before.json", handoff.read_bytes())
    checkpoint = sched.checkpoint_path(root)
    if checkpoint.is_file():
        _save(archive / "checkpoint-before.json", checkpoint.read_bytes())
    # Reuse existing verified image/pilot handoff generation, in isolation.
    supervisor.make_handoff(archive, replacement, tool)
    plan = {"schema": MEASURED_SCHEMA if measured else SCHEMA, "tool_id": tool,
            "previous_image_sha256": old_image, "next_image_sha256": new["image_sha256"],
            "archive_index_sha256": sched.sha256_file(archive / "receipts/index.json"),
            "previous_registry_sha256": sched.sha256_file(archive / "registry-before.json"),
            "next_registry_sha256": sched.sha256_file(archive / "registry-after.json"),
            "original_index_sha256": sched.sha256_file(archive / "index-before.json"),
            "next_handoff_sha256": sched.sha256_file(supervisor.handoff_path(archive, tool)),
            "files": _paths(root, tool)}
    if measured:
        plan["measured_cases_sha256"] = sched.sha256_file(archive / "measured-cases.json")
        plan["previous_pilot_sha256"] = sched.sha256_file(archive / "pilot-before.json")
    sched._atomic_json(archive / "plan.json", plan)
    return plan


def _move(root, archive, names):
    directories = set()
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid preserved case path")
        source, target = root / relative, archive / relative
        if target.exists() or target.is_symlink():
            if source.exists() or source.is_symlink():
                raise ValueError("archived case path also exists in active state")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        # Same-filesystem rename preserves exact bytes and avoids data copies.
        source.rename(target)
        directories.update((source.parent, target.parent))
    for directory in directories:
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _check_pilot_snapshot(archive, plan, before):
    """The old pilot bytes are a separate historical observation."""
    expected = plan.get("previous_pilot_sha256")
    if expected is None:
        return  # prior measured transition plans had no pilot snapshot
    if (sched.sha256_file(archive / "pilot-before.json") != expected
            or _candidate(before, plan["tool_id"])["pilot_evidence"]["sha256"] != expected):
        raise ValueError("old pilot snapshot changed")


def _finish(root, archive, active, replacement, plan):
    tool, old_image = plan["tool_id"], plan["previous_image_sha256"]
    for name, key in (("registry-before.json", "previous_registry_sha256"),
                      ("registry-after.json", "next_registry_sha256"),
                      ("index-before.json", "original_index_sha256"),
                      ("receipts/index.json", "archive_index_sha256")):
        if sched.sha256_file(archive / name) != plan[key]:
            raise ValueError("transition snapshot changed: " + name)
    if sched.sha256_file(replacement) != plan["next_registry_sha256"]:
        raise ValueError("replacement registry changed")
    before = policy.checked(archive / "registry-before.json")
    after = policy.checked(replacement)
    new = _check_replacement(before, after, tool, old_image)
    if plan["schema"] == MEASURED_SCHEMA:
        pilot = _read(new["pilot_evidence"]["path"])
        if any(pilot[c]["status"] != "success" for c in ("physical", "synthetic")):
            raise ValueError("measured version replacement requires both successful pilots")
    if plan["next_image_sha256"] != new["image_sha256"]:
        raise ValueError("replacement image changed")
    if sched.sha256_file(active) not in (plan["previous_registry_sha256"],
                                         plan["next_registry_sha256"]):
        raise ValueError("active registry advanced outside transition")
    original = _read(archive / "index-before.json")["entries"]
    subset = sched._load_index(archive)
    remaining = {k: v for k, v in original.items() if k not in subset}
    if (not subset or subset != {k: v for k, v in original.items()
                                 if k.startswith(tool + "-")}
            or sched._load_index(root) not in (original, remaining)):
        raise ValueError("active index advanced outside transition")
    if set(plan["files"]) != set(_paths(root, tool)) | set(_paths(archive, tool)):
        raise ValueError("archived case path set changed")
    if plan["schema"] == MEASURED_SCHEMA:
        from .px_measured_history import check_snapshot
        check_snapshot(archive, plan)
        _check_pilot_snapshot(archive, plan, before)
    _move(root, archive, plan["files"])
    for identifier in subset:
        _old_receipt(archive, identifier, _candidate(before, tool),
                     before["adapter_branch_commits"][tool],
                     measured=plan["schema"] == MEASURED_SCHEMA)
    next_handoff = supervisor.handoff_path(archive, tool)
    if sched.sha256_file(next_handoff) != plan["next_handoff_sha256"]:
        raise ValueError("replacement handoff changed")
    # The active registry is the commit pointer. Before that final swap, the
    # scheduler remains stopped and the publisher cannot adopt the new version.
    sched._write_index(root, remaining)
    sched._atomic_write(supervisor.handoff_path(root, tool), next_handoff.read_bytes())
    marker = {k: v for k, v in plan.items() if k != "files"}
    sched._atomic_json(archive / "transition.json", marker)
    sched._atomic_write(active, replacement.read_bytes())
    return marker


def replace(root, active, replacement, tool, old_image, owner, *, measured=False, real_data=None):
    root = Path(root).resolve()
    active, replacement = Path(active).resolve(), Path(replacement).resolve()
    archive = archive_path(root, tool, old_image)
    if not active.is_relative_to(root):
        raise ValueError("active registry must belong to the PX root")
    with (root / ".global-worker.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (root / "STOP").read_text().strip() != owner:
            raise ValueError("replacement requires the existing coordinator STOP")
        from fail_closed_guard import lease
        lease.require_clear(root, {**os.environ,
                                   "CONTAINERS_STORAGE_CONF": str(root / "storage.conf")})
        plan_path = archive / "plan.json"
        if plan_path.is_file():
            plan = _read(plan_path)
        else:
            plan = _prepare(root, archive, active, replacement, tool, old_image, measured=measured,
                            real_data=real_data)
        if (plan.get("schema") != (MEASURED_SCHEMA if measured else SCHEMA)
                or plan.get("tool_id") != tool
                or plan.get("previous_image_sha256") != old_image):
            raise ValueError("transition plan identity mismatch")
        marker = archive / "transition.json"
        if (marker.is_file() and sched.sha256_file(active) == plan["next_registry_sha256"]):
            # A successful prior activation may already have new cohort arms.
            # Do not re-move their paths, but verify the immutable predecessor.
            expected = {k: v for k, v in plan.items() if k != "files"}
            if (_read(marker) != expected
                    or sched.sha256_file(replacement) != plan["next_registry_sha256"]
                    or sched.sha256_file(sched.index_path(archive)) != plan["archive_index_sha256"]):
                raise ValueError("completed version transition evidence changed")
            if measured:
                from .px_measured_history import check_snapshot
                check_snapshot(archive, plan)
                _check_pilot_snapshot(archive, plan, _read(archive / "registry-before.json"))
            return expected
        return _finish(root, archive, active, replacement, plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "active", "replacement", "tool", "old-image", "owner"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--archive-measured-version", action="store_true")
    parser.add_argument("--real-data", type=Path)
    args = parser.parse_args()
    print(json.dumps(replace(args.root, args.active, args.replacement,
                             args.tool, args.old_image, args.owner,
                             measured=args.archive_measured_version, real_data=args.real_data), sort_keys=True))


if __name__ == "__main__":
    main()
