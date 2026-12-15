"""Recover one proven dead, bound parallel claim without disturbing live peers."""
import argparse
import hashlib
import math
import os
from pathlib import Path
import re
import secrets
import time

from . import binding, heartbeat, lease, proc, resource_pool, store, teardown
from . import parallel_spawn_permit as permit, parallel_p1_reservation
from .errors import GuardExceeded

SCHEMA = "ivanka.parallel.claim-recovery.v2"
PRE_SPAWN_SCHEMA = "ivanka.parallel.claim-recovery-pre-spawn.v1"
SHA = re.compile(r"[0-9a-f]{64}\Z")
# The P1 producer names each arm's sentinel STOP.<token> with token_hex(12).
STOP_TOKEN = re.compile(r"[0-9a-f]{24}\Z")


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise GuardExceeded("parallel_recovery_unreadable")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, reason):
    if not condition:
        raise GuardExceeded(reason)


def pid_absent(pid):
    """A permission or other observation error never proves PID absence."""
    try:
        (Path("/proc") / str(pid)).stat()
    except FileNotFoundError:
        return True
    return False


def dead_task(pid, fingerprint, table, probe):
    require(type(pid) is int and pid > 0 and isinstance(fingerprint, list)
            and len(fingerprint) == 2
            and all(type(x) is int and x > 0 for x in fingerprint),
            "parallel_recovery_invalid_identity")
    if pid in table:
        # A reused PID number is not the original controller. The original
        # identity must still be absent from the whole process table.
        record = table[pid]
        observed = [record.get("starttime"), record.get("pid_ns")]
        require(observed != fingerprint,
                "parallel_recovery_task_present")
        require(record.get("structural_unavailable") is not True
                and all(type(x) is int and x > 0 for x in observed),
                "parallel_recovery_task_present")
    else:
        require(probe(pid) is True, "parallel_recovery_task_present")
    require(not any([v.get("starttime"), v.get("pid_ns")] == fingerprint
                    for v in table.values()), "parallel_recovery_identity_present")


def _recover_pre_spawn(root, path, row, claim_sha, conf, storage_sha, graphroot,
                       pinned, *, claim_fd, snapshot, probe, namespace, wall):
    """New protocol only: exact absence of both durable spawn authorities."""
    resource_pool.require_claim_inode(path, claim_fd)
    ident, owner = row["lease_id"], row["controller"]
    require(not any((root/name).exists() or (root/name).is_symlink()
                    for name in ("STOP", "P1_BOUNDARY_CLAIM")), "parallel_recovery_boundary")
    capability = permit.require_capability(root, storage_sha, graphroot, snapshot=snapshot,
                                              controller_pid_ns=owner["fingerprint"][1])
    marker, history = permit.check(root, row)
    require(permit.absent(marker), "parallel_recovery_spawn_authorized")
    active = closed = None
    if history:
        # An audit of granted spawn authority (even with a missing marker)
        # or any other unexpected event blocks this narrow recovery path.
        active = permit.initial_active(root, row, history[:1])
        if len(history) == 2:
            closed = history[1]
            proof = closed.get("proof")
            require(closed.get("state") in lease.CLOSED
                    and lease._owner_of(closed) == row["lease_owner"]
                    and closed.get("cid") is None
                    and isinstance(proof, dict)
                    and ((closed.get("state") == "reconciled"
                          and closed.get("reason") == "pre_spawn_authority_absent"
                          and proof.get("method") == "parallel_spawn_authority_absent"
                          and proof.get("claim_sha256") == claim_sha
                          and proof.get("namespace") == row["spawn_permit"]["namespace"]
                          and proof.get("lease_journal_frontier") == row["spawn_permit"]["lease_journal_frontier"]
                          and proof.get("controller_absent") is True
                          and proof.get("permit_absent") is True
                          and proof.get("spawn_audit_absent") is True
                          and proof.get("kernel_enforcement") is False
                          and permit.released_proof(root, ident, storage_sha=storage_sha, graphroot=graphroot))
                         or (closed.get("state") == "released"
                             and proof.get("method") == "pre_spawn_abort"
                             and proof.get("reason") in ("invalid_lease", "wall_limit",
                                                        "resource_profile_unavailable")
                             and proof.get("stopped") is True
                             and proof.get("kernel_enforcement") is False)),
                    "parallel_recovery_lease_mismatch")
        else:
            require(len(history) == 1, "parallel_recovery_lease_mismatch")
    reservations = parallel_p1_reservation.observe_recovery(root, row, active)
    beat = permit.unbound_heartbeat(root, row, required=active is not None)
    if beat is not None:
        # Parse the one bounded record whose digest unbound_heartbeat
        # returned; a separately re-read path could name different bytes.
        try:
            beat_row, beat_raw = heartbeat.read_parsed(
                heartbeat.path(root, ident))
        except GuardExceeded as exc:
            raise GuardExceeded("parallel_recovery_heartbeat_mismatch") from exc
        require(hashlib.sha256(beat_raw).hexdigest() == beat,
                "parallel_recovery_heartbeat_mismatch")
        at = beat_row.get("at_utc")
        require(type(at) in (float, int) and math.isfinite(at)
                and wall() - at >= 30, "parallel_recovery_heartbeat_mismatch")

    def prove():
        resource_pool.require_claim_inode(path, claim_fd)
        dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)
        again, events = permit.check(root, row)
        require(again == marker and permit.absent(again) and events == history
                and permit.unbound_heartbeat(root, row, required=active is not None) == beat
                and parallel_p1_reservation.observe_recovery(root, row, active) == reservations
                and digest(path) == claim_sha and digest(conf) == storage_sha
                and namespace(pinned, graphroot) == str(graphroot)
                and permit.require_capability(root, storage_sha, graphroot, snapshot=snapshot,
                                              controller_pid_ns=owner["fingerprint"][1]) == capability,
                "parallel_recovery_identity_drift")
        if active is not None:
            permit.initial_active(root, row, [active])
        resource_pool.require_claim_inode(path, claim_fd)

    prove()
    prove()
    now = wall()
    proof = {"method": "parallel_spawn_authority_absent", "claim_sha256": claim_sha,
             "controller_absent": True, "permit_absent": True,
             "spawn_audit_absent": True, "kernel_enforcement": False,
             "namespace": row["spawn_permit"]["namespace"],
             "lease_journal_frontier": row["spawn_permit"]["lease_journal_frontier"],
             "heartbeat_sha256": beat}
    archive_base = root/"state"/"parallel-claim-recovery"
    require(not (root/"state").is_symlink() and not archive_base.is_symlink(),
            "parallel_recovery_archive_invalid")
    archive_base.mkdir(mode=0o700, exist_ok=True)
    archive = archive_base/(claim_sha+"-"+secrets.token_hex(8))
    archive.mkdir(mode=0o700)
    proof["archive"] = archive.name
    resource_pool._create(archive/"recovery.json", {
        "schema": PRE_SPAWN_SCHEMA, "at_utc": now, "claim": row,
        "claim_sha256": claim_sha, "lease_history": history,
        "storage_sha256": storage_sha, "graphroot": str(graphroot),
        "proof": proof, "scientific_attempt": False, "p1_reservations": reservations})
    resource_pool._sync(archive_base)
    resource_pool._sync(archive_base.parent)
    if active is not None and closed is None:
        # Do not invent a CID or a terminal arm. The current exact initial
        # lease never crossed the durable permission boundary.
        prove()
        proof = dict(proof, recovery_sha256=digest(archive/"recovery.json"))
        closed = {"schema": lease.SCHEMA, "lease": ident,
                  "owner": row["lease_owner"], "state": "reconciled",
                  "reason": "pre_spawn_authority_absent", "cid": None,
                  "proof": proof, "at_utc": now}
        lease.append(root, closed)
        history = history + [closed]
    prove()
    latest = lease.latest(lease.events(root)).get(ident)
    require(latest == closed, "parallel_recovery_close_not_proven")
    resource_pool._create(archive/"lease-outcome.json", {
        "state": "never_acquired" if closed is None else "closed_pre_spawn",
        "closed_lease": closed})
    resource_pool.require_claim_inode(path, claim_fd)
    parallel_p1_reservation.archive_stop(root, row, active, reservations, archive)
    resource_pool.require_claim_inode(path, claim_fd)
    os.rename(path, archive/path.name)
    resource_pool._sync(archive)
    resource_pool._sync(path.parent)
    resource_pool._sync(archive_base)
    return archive


def recover(root, *, ident, claim_sha, storage_sha, graphroot,
            env=None, snapshot=proc.snapshot, probe=pid_absent,
            inspect=teardown._inspected, namespace=store.verify_namespace, wall=time.time):
    """No container mutation, no signal, no scientific result mutation.

    Prove the exact dead controller and init, exact absent CID and stale bound
    heartbeat under the shared maintenance barrier and serialized pool lock.
    Archive before retiring; an already-closed claim can be recovered too.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir()
            and SHA.fullmatch(claim_sha) and SHA.fullmatch(storage_sha),
            "parallel_recovery_invalid_config")
    conf = root/"storage.conf"
    require(digest(conf) == storage_sha, "parallel_recovery_storage_drift")
    pinned = store.pin_env({k: v for k, v in (env if env is not None else os.environ).items()
                            if not k.startswith("CONTAINERS_")}, storage_conf=conf)
    with resource_pool.locked(root/".global-worker.lock", shared=True, blocking=False), \
            resource_pool.locked(root/".resource-pool.lock"):
        require(namespace(pinned, graphroot) == str(graphroot),
                "parallel_recovery_namespace_mismatch")
        _, budget_sha = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(), "parallel_recovery_unreadable")
        claims = [(p, resource_pool._parse(p, budget_sha)[0]) for p in sorted(directory.iterdir())]
        matches = [(p, row) for p, row in claims if row["lease_id"] == ident]
        require(len(matches) == 1, "parallel_recovery_claim_ambiguous")
        path, row = matches[0]
        require(digest(path) == claim_sha, "parallel_recovery_claim_drift")
        require(len({c["lease_id"] for _, c in claims}) == len(claims),
                "parallel_recovery_duplicate_lease")
        owner = row["controller"]
        require(isinstance(owner.get("cmdline_sha"), str) and SHA.fullmatch(owner["cmdline_sha"]),
                "parallel_recovery_invalid_identity")
        events = lease.events(root)
        latest = lease.latest(events)
        current = latest.get(ident)
        active = next((x for x in reversed(events)
                       if x.get("lease") == ident and x.get("state") == "active"), None)
        if row.get("spawn_permit") is not None and (active is None or active.get("cid") is None):
            with resource_pool.claim_lock(path) as claim_fd:
                return _recover_pre_spawn(root, path, row, claim_sha, conf, storage_sha, graphroot,
                                          pinned, claim_fd=claim_fd, snapshot=snapshot, probe=probe,
                                          namespace=namespace, wall=wall)
        require(active is not None and current is not None and active.get("mode") == "pilot"
                and lease._owner_of(active) == lease._owner_of(current) == row["lease_owner"],
                "parallel_recovery_lease_mismatch")
        cid = active.get("cid")
        require(isinstance(cid, str) and binding.CID.fullmatch(cid) and current.get("cid") == cid,
                "parallel_recovery_unbound_cid")
        require(not any(k != ident and v.get("cid") == cid and v.get("state") not in lease.CLOSED
                        for k, v in latest.items()), "parallel_recovery_duplicate_cid")
        beat_path = heartbeat.path(root, ident)
        try:
            beat, beat_raw = heartbeat.read_parsed(beat_path)
        except GuardExceeded as exc:
            raise GuardExceeded("parallel_recovery_heartbeat_mismatch") from exc
        beat_sha = hashlib.sha256(beat_raw).hexdigest()
        age = wall() - beat["at_utc"]
        require(beat.get("schema") == heartbeat.SCHEMA and beat.get("lease") == ident
                and beat.get("pid") == owner["pid"] and beat.get("fingerprint") == owner["fingerprint"]
                and beat.get("cmdline_sha") == owner["cmdline_sha"] and beat.get("cid") == cid
                and math.isfinite(age) and age >= 30, "parallel_recovery_heartbeat_mismatch")

        def prove_dead():
            table = snapshot()
            dead_task(owner["pid"], owner["fingerprint"], table, probe)
            dead_task(active["pid"], active["fingerprint"], table, probe)

        prove_dead()
        require(inspect(pinned, cid) is False, "parallel_recovery_container_present")
        require(namespace(pinned, graphroot) == str(graphroot)
                and digest(conf) == storage_sha and digest(path) == claim_sha
                and digest(beat_path) == beat_sha, "parallel_recovery_identity_drift")
        prove_dead()
        require(inspect(pinned, cid) is False, "parallel_recovery_container_present")
        after = lease.latest(lease.events(root)).get(ident)
        require(after == current or (after is not None and after.get("state") in lease.CLOSED
                    and lease._owner_of(after) == row["lease_owner"] and after.get("cid") == cid),
                "parallel_recovery_lease_drift")
        # The arm-owned STOP.<token> sentinel is retired in the SAME exact
        # transaction: controller and init are proven dead above, the exact
        # CID is absent, and the lease is closed. A foreign owner, a symlink,
        # or bytes that change before the move are never touched.
        stop_path = None
        stop_record = None
        token = ident.rsplit("-", 1)[-1]
        if STOP_TOKEN.fullmatch(token):
            candidate = root / ("STOP." + token)
            if candidate.exists() or candidate.is_symlink():
                require(candidate.is_file() and not candidate.is_symlink(),
                        "parallel_recovery_stop_invalid")
                try:
                    stop_bytes = candidate.read_bytes()
                    stop_owner = stop_bytes.decode().strip()
                except (OSError, UnicodeDecodeError) as exc:
                    raise GuardExceeded("parallel_recovery_stop_unreadable") from exc
                require(stop_owner == row["lease_owner"],
                        "parallel_recovery_stop_owner_mismatch")
                stop_path = candidate
                stop_record = {"path": str(candidate),
                               "sha256": hashlib.sha256(stop_bytes).hexdigest(),
                               "size": len(stop_bytes),
                               "disposition": "archive_with_claim"}
        now = wall()
        proof = {"cid": cid, "container_removed": False, "fresh_absence_check": True,
                 "method": "exact_cid_inspect", "kernel_enforcement": False,
                 "absence_proof": {"observed_absent": True, "inspected_before": False,
                                   "inspected_after": False, "checked_at_utc": now}}
        require(teardown.valid_proof(proof, cid), "parallel_recovery_invalid_proof")
        archive_base = root/"state"/"parallel-claim-recovery"
        require(not (root/"state").is_symlink() and not archive_base.is_symlink(),
                "parallel_recovery_archive_invalid")
        archive_base.mkdir(mode=0o700, exist_ok=True)
        archive = archive_base/(claim_sha+"-"+secrets.token_hex(8))
        archive.mkdir(mode=0o700)
        record = {"schema": SCHEMA, "at_utc": now, "claim_sha256": claim_sha, "claim": row,
                  "bound_lease": active, "observed_latest": after, "heartbeat": beat,
                  "heartbeat_sha256": beat_sha, "controller_absent": True, "init_absent": True,
                  "storage_sha256": storage_sha, "graphroot": str(graphroot), "proof": proof,
                  "stop": stop_record}
        resource_pool._create(archive/"recovery.json", record)
        if after.get("state") not in lease.CLOSED:
            lease.append(root, {"schema": lease.SCHEMA, "lease": ident,
                                "owner": row["lease_owner"], "state": "reconciled",
                                "reason": "proven_absent", "cid": cid, "proof": proof, "at_utc": now})
        closed = lease.latest(lease.events(root)).get(ident)
        require(closed is not None and closed.get("state") in lease.CLOSED
                and lease._owner_of(closed) == row["lease_owner"] and closed.get("cid") == cid
                and digest(path) == claim_sha, "parallel_recovery_close_not_proven")
        resource_pool._create(archive/"closed-lease.json", closed)
        if stop_path is not None:
            # Re-read the exact bytes under the same held locks; a replaced
            # sentinel is evidence drift, never something to archive.
            require(stop_path.is_file() and not stop_path.is_symlink(),
                    "parallel_recovery_stop_invalid")
            require(hashlib.sha256(stop_path.read_bytes()).hexdigest()
                    == stop_record["sha256"], "parallel_recovery_stop_drift")
            os.rename(stop_path, archive/stop_path.name)
        os.rename(path, archive/path.name)
        resource_pool._sync(archive)
        resource_pool._sync(directory)
        resource_pool._sync(archive_base)
        return archive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--lease", required=True)
    p.add_argument("--claim-sha256", required=True)
    p.add_argument("--storage-sha256", required=True)
    p.add_argument("--graphroot", required=True)
    a = p.parse_args()
    archive = recover(a.root, ident=a.lease, claim_sha=a.claim_sha256,
                      storage_sha=a.storage_sha256, graphroot=a.graphroot)
    print("PARALLEL_CLAIM_RECOVERED", archive, flush=True)


if __name__ == "__main__":
    main()
