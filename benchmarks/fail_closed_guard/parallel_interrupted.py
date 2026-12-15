"""Explicit maintenance at an empty worker boundary for an interrupted legacy PX arm.

A terminal infrastructure failure and current quiescence permit retirement of
the abandoned resource claim, not a claim that the old process never spawned.
This is not an automatic admission or watchdog recovery path.
"""
import argparse
import hashlib
import json
import os
import stat
import time
from pathlib import Path

from . import binding, heartbeat, lease, proc, resource_pool, store
from .errors import GuardExceeded
from .parallel_recovery import SHA, dead_task, digest, pid_absent, require
from .parallel_retirement import cidfiles, history, inventory, process_references

SCHEMA = "ivanka.parallel.interrupted-claim-retirement.v1"
REASON = "legacy_interrupted_currently_quiescent"


def _read_stop(path):
    """Bounded exact bytes of one STOP sentinel, or None when it is absent.

    Sentinels are coordination boundaries, not trusted data files. A
    dangling link, directory, FIFO or device under a STOP name cannot prove
    which owner it protects, so it is refused instead of followed or opened
    for a blocking read while this transaction holds the exclusive worker
    lock. The descriptor is revalidated against the path after the read.
    """
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GuardExceeded("owner STOP unreadable") from exc
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode), "owner STOP unreadable")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            raw = stream.read(4097)
        named = path.lstat()
    except OSError as exc:
        raise GuardExceeded("owner STOP unreadable") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    require(len(raw) <= 4096 and len(raw) == info.st_size
            and stat.S_ISREG(named.st_mode)
            and (named.st_dev, named.st_ino, named.st_size)
            == (info.st_dev, info.st_ino, info.st_size),
            "owner STOP unreadable")
    return raw


def owner_stop_armed(root, ident):
    """True when any STOP sentinel names ``ident``; unreadable refuses."""
    for sentinel in Path(root).glob("STOP.*"):
        raw = _read_stop(sentinel)
        if raw is None:
            continue
        try:
            armed = raw.decode().strip()
        except UnicodeDecodeError as exc:
            raise GuardExceeded("owner STOP unreadable") from exc
        if armed == ident:
            return True
    return False


def receipt(root, row, expected):
    from assembler_bench import px_cohort_scheduler as sched

    key = row["request"]["key"]
    require(key.startswith("px:"), "not a PX claim")
    identifier = key.removeprefix("px:")
    with sched.receipt_transaction(root):
        arm = sched._arm_from_receipt(root, identifier)
        require(arm is not None and sched.receipt_id(arm) == identifier,
                "missing indexed terminal receipt")
        path = sched.receipt_path(root, arm)
        require(digest(path) == expected, "terminal receipt differs")
        data = sched._verify_receipt(root, arm)
        require(data is not None and data["outcome"] == "failure"
                and data["failure_reason"] == "binding_unavailable",
                "not a binding-unavailable terminal failure")
        return {"identifier": identifier, "sha256": expected,
                "attempt": data.get("attempt", 1), "outcome": data["outcome"],
                "failure_reason": data["failure_reason"],
                "mtime": path.stat().st_mtime}


def accounting_groups_empty():
    """Check descendant population, not just direct cgroup.procs."""
    root = Path("/sys/fs/cgroup")
    require((root / "cgroup.controllers").is_file(), "cgroup observation unavailable")
    groups = sorted(root.glob("ivanka-account-*"))
    return all("populated 0" in (p / "cgroup.events").read_text().splitlines()
               for p in groups)


def retire(root, *, ident, claim_sha, storage_sha, graphroot, receipt_sha,
           apply=False, snapshot=proc.snapshot, probe=pid_absent,
           namespace=store.verify_namespace, list_containers=inventory,
           references=process_references, groups_empty=accounting_groups_empty,
           terminal_receipt=receipt, wall=time.time):
    """Inspect or archive the only abandoned claim under an exclusive barrier.

    A retry after interruption between the append and archive rename recognizes
    the same explicit reconciliation, never manufactures an owner release.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir()
            and all(SHA.fullmatch(x) for x in (claim_sha, storage_sha, receipt_sha)),
            "invalid maintenance identity")
    conf = root / "storage.conf"
    pinned = store.pin_env(os.environ, storage_conf=conf)
    with resource_pool.locked(root / ".global-worker.lock", blocking=False), \
            resource_pool.locked(root / ".resource-pool.lock"):
        require(not any((root / name).exists() or (root / name).is_symlink()
                        for name in ("STOP", "P1_BOUNDARY_CLAIM")),
                "another boundary is active")
        _, budget = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(), "invalid claim directory")
        paths = list(directory.iterdir())
        require(len(paths) == 1, "not the only parallel claim")
        path = paths[0]
        row, _ = resource_pool._parse(path, budget)
        require(row["lease_id"] == row["lease_owner"] == ident
                and row.get("spawn_permit") is None and digest(path) == claim_sha,
                "not the exact legacy claim")
        with resource_pool.claim_lock(path) as fd:
            events = lease.events(root)
            mine = history(events, ident)
            current = lease.latest(events)
            active = [e for e in mine if e.get("state") == "active"]
            require(len(active) == 1 and active[0].get("mode") == "pilot"
                    and lease._owner_of(active[0]) == ident
                    and all(active[0].get(k) is None for k in ("cid", "pid", "fingerprint")),
                    "not a never-bound legacy lease")
            proof = {"method": REASON, "claim_sha256": claim_sha,
                     "receipt_sha256": receipt_sha, "historical_spawn": "unknown",
                     "current_quiescence": True, "kernel_enforcement": False}
            latest = current.get(ident)
            closed = (latest is not None and latest.get("state") == "reconciled"
                      and latest.get("reason") == REASON and latest.get("proof") == proof
                      and lease._owner_of(latest) == ident and latest.get("cid") is None)
            require((mine == active and latest == active[0]) or
                    (closed and mine == active + [latest]), "unexpected lease history")
            require(not any(k != ident and v.get("state") not in lease.CLOSED
                            for k, v in current.items()), "another lease is active")
            require(not owner_stop_armed(root, ident), "owner STOP still armed")
            owner = row["controller"]
            files = cidfiles(mine)
            require(len(files) == 1 and files[0] == root / ("pilot-" + ident + ".cid"),
                    "unexpected cidfile")
            beat_path = heartbeat.path(root, ident)
            try:
                beat, beat_raw = heartbeat.read_parsed(beat_path)
            except GuardExceeded as exc:
                raise GuardExceeded(
                    "parallel_interrupted_heartbeat_unreadable") from exc
            beat_sha = hashlib.sha256(beat_raw).hexdigest()
            require(beat.get("schema") == heartbeat.SCHEMA and beat.get("lease") == ident
                    and beat.get("cid") is None
                    and all(beat.get(k) == owner[k] for k in ("pid", "fingerprint", "cmdline_sha"))
                    and wall() - beat["at_utc"] >= 30, "heartbeat not stale and unbound")
            outcome = terminal_receipt(root, row, receipt_sha)
            require(outcome["mtime"] >= active[0]["at_utc"],
                    "terminal receipt predates lease")
            needles = [ident, row["token"], path.name, str(files[0])]

            def observe():
                resource_pool.require_claim_inode(path, fd)
                require(digest(path) == claim_sha and digest(conf) == storage_sha
                        and digest(beat_path) == beat_sha
                        and lease.latest(lease.events(root)) == current
                        and terminal_receipt(root, row, receipt_sha) == outcome,
                        "maintenance inputs changed")
                dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)
                require(binding.cidfile_absent(files[0]), "cidfile present")
                require(namespace(pinned, graphroot) == str(graphroot)
                        and list_containers(pinned) == [], "container store not empty")
                require(references(needles) == [] and groups_empty(),
                        "worker process or populated accounting group remains")

            observe()
            record = {"schema": SCHEMA, "at_utc": wall(), "claim": row,
                      "claim_sha256": claim_sha, "lease_history": mine,
                      "heartbeat": beat, "heartbeat_sha256": beat_sha,
                      "receipt": outcome, "storage_sha256": storage_sha,
                      "graphroot": str(graphroot), "proof": proof}
            if not apply:
                return record
            # Archive before appending; if interrupted, the next explicit
            # invocation can inspect the already-closed lease and finish.
            base = root / "state" / "parallel-interrupted-retirement"
            archive = base / claim_sha
            archive.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(not (archive / path.name).exists(), "claim already archived")
            resource_pool._sync(base.parent)
            marker = archive / "retirement.json"
            if not marker.exists():
                resource_pool._create(marker, record)
                resource_pool._sync(archive.parent)
            else:
                old = json.loads(marker.read_bytes())
                require(old["claim"] == row and old["proof"] == proof
                        and old["receipt"] == outcome, "archive differs")
            observe()
            if not closed:
                lease.append(root, {"schema": lease.SCHEMA, "lease": ident,
                                    "owner": ident, "state": "reconciled", "cid": None,
                                    "reason": REASON, "proof": proof, "at_utc": wall()})
            end = lease.latest(lease.events(root)).get(ident)
            require(end is not None and end.get("state") == "reconciled"
                    and end.get("proof") == proof, "lease close not recorded")
            resource_pool.require_claim_inode(path, fd)
            os.rename(path, archive / path.name)
            resource_pool._sync(archive)
            resource_pool._sync(directory)
            return {**record, "archive": str(archive), "closed": end}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    for name in ("ident", "claim-sha", "storage-sha", "graphroot", "receipt-sha"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--apply", action="store_true",
                   help="retire the exact claim after all observations; default inspect only")
    args = vars(p.parse_args())
    print(json.dumps(retire(**args), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
