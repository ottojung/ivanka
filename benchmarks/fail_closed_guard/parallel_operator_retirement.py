"""Retire one never-bound claim whose spawn authority was already published.

The ordinary recovery transaction refuses once a spawn permit exists: a
launcher may have been created before the controller died, so absence of a CID
is not proof that nothing spawned. The ordinary released-claim retirement also
refuses, because the lease was never released by its owner.

This transaction is the explicit operator-authorized alternative. It is never
called by the recovery sweep or the watchdog. It acts only on one exact claim
after proving the controller identity dead, the pinned store empty, the
recorded cidfile and every process reference absent, the P1 reservation
unchanged, and the observer capability valid. It archives the claim and the
arm's STOP sentinel and closes the lease as reconciled. The pinned reservation
marker stays in place as the retained tombstone the reservation contract
requires. The archive records that a historical spawn is not provable from
the journal and that only the operator accepted that residual risk.

A controller may refresh its CID-null heartbeat after the permit is
published and then die before binding a CID. The permit then names an older
heartbeat than the one on disk. Only with the explicit
``accept_refreshed_heartbeat`` option does this transaction accept that one
difference, and only for a CID-null heartbeat of the same controller written
at or after the recorded spawn authorization. Every other permit binding and
every absence proof still has to hold, and the proof and archive record the
refresh and the permit's heartbeat digest.

A completed close is recognized on retry, so an interrupted apply can finish
from its durable archive instead of leaving a closed lease with a live claim.
No container is created, signalled or removed. No readiness is granted here;
the watchdog independently re-advertises only after the ordinary clean
observation of an idle root.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import stat
import time

from . import (binding, heartbeat, lease, parallel_p1_reservation,
               parallel_spawn_permit as permit, proc, resource_pool, store)
from .errors import GuardExceeded
from .parallel_recovery import SHA, dead_task, digest, pid_absent, require
from .parallel_retirement import cidfiles, inventory, process_references

SCHEMA = "ivanka.parallel.operator-authorized-retirement.v1"
REASON = "operator_authorized_pre_spawn_absence"
PROOF_METHOD = "operator_authorized_pre_spawn_absence"
ARCHIVE = Path("state") / "parallel-operator-retirement"


def proof_record(claim_sha, authorization, refreshed_heartbeat=False):
    """The exact deterministic proof shared by the journal and the archive."""
    proof = {"method": PROOF_METHOD, "claim_sha256": claim_sha,
             "authorization": authorization,
             "controller_absent": True, "cidfile_absent": True,
             "container_inventory": [], "process_references": [],
             "spawn_authority_published": True,
             "historical_spawn_not_provable": True,
             "kernel_enforcement": False}
    if refreshed_heartbeat:
        proof["heartbeat_refreshed_after_permit"] = True
    return proof


def _authorized_at(history, published):
    """The time of the one journal record that published this permit."""
    rows = [e for e in history if e.get("event") == "parallel_spawn_authorized"]
    require(len(rows) == 1
            and rows[0].get("permit_sha256")
            == hashlib.sha256(resource_pool.canonical(published)).hexdigest()
            and type(rows[0].get("at_utc")) in (float, int)
            and math.isfinite(rows[0]["at_utc"]),
            "operator_retirement_authority_history_differs")
    return rows[0]["at_utc"]


def _read_stop(path, owner):
    """Read the exact arm sentinel without following a link or racing bytes."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        raise GuardExceeded("operator_retirement_stop_unreadable") from exc
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        raw = stream.read(4097)
        named = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or not stat.S_ISREG(named.st_mode)
            or len(raw) > 4096 or len(raw) != info.st_size
            or (named.st_dev, named.st_ino) != (info.st_dev, info.st_ino)):
        raise GuardExceeded("operator_retirement_stop_unreadable")
    try:
        text = raw.decode().strip()
    except UnicodeDecodeError as exc:
        raise GuardExceeded("operator_retirement_stop_unreadable") from exc
    require(text == owner, "operator_retirement_stop_owner_mismatch")
    return raw


def _archive_record(root, name):
    base = Path(root) / ARCHIVE
    require(base.is_dir() and not base.is_symlink()
            and isinstance(name, str) and name
            and Path(name).name == name,
            "operator_retirement_archive_invalid")
    archive = base / name
    require(archive.is_dir() and not archive.is_symlink(),
            "operator_retirement_archive_invalid")
    marker = archive / "retirement.json"
    require(marker.is_file() and not marker.is_symlink(),
            "operator_retirement_archive_invalid")
    return archive, marker, json.loads(marker.read_bytes())


def retire_authorized(root, *, ident, claim_sha, storage_sha, graphroot,
                      authorization, env=None, snapshot=proc.snapshot,
                      probe=pid_absent, namespace=store.verify_namespace,
                      list_containers=inventory, references=process_references,
                      capability=None, apply=True, wall=time.time,
                      accept_refreshed_heartbeat=False):
    """Archive one exact claim under an explicit, recorded operator authority.

    Every identity is re-proven twice before any rename. A live controller, a
    non-empty store, a process reference, an absent published permit or any
    drift leaves the claim untouched. ``apply=False`` returns the same proof
    record without creating or renaming anything. A retry of an interrupted
    apply recognizes its exact durable close and archive and only finishes the
    remaining renames.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir()
            and SHA.fullmatch(claim_sha) and SHA.fullmatch(storage_sha),
            "operator_retirement_invalid_config")
    require(isinstance(authorization, str) and authorization.strip()
            and len(authorization) <= 4096,
            "operator_retirement_authorization_required")
    require(type(accept_refreshed_heartbeat) is bool,
            "operator_retirement_invalid_config")
    proof = proof_record(claim_sha, authorization, accept_refreshed_heartbeat)
    conf = root / "storage.conf"
    require(digest(conf) == storage_sha, "operator_retirement_storage_drift")
    pinned = store.pin_env({k: v for k, v in (env if env is not None else os.environ).items()
                            if not k.startswith("CONTAINERS_")}, storage_conf=conf)
    with resource_pool.locked(root / ".global-worker.lock", shared=True,
                              blocking=False), \
            resource_pool.locked(root / ".resource-pool.lock"):
        require(not (root / "STOP").exists() and not (root / "STOP").is_symlink()
                and not (root / "P1_BOUNDARY_CLAIM").exists()
                and not (root / "P1_BOUNDARY_CLAIM").is_symlink(),
                "operator_retirement_global_stop")
        require(namespace(pinned, graphroot) == str(graphroot),
                "operator_retirement_namespace_mismatch")
        _, budget_sha = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(),
                "operator_retirement_unreadable")
        claims = [(p, resource_pool._parse(p, budget_sha)[0])
                  for p in sorted(directory.iterdir())]
        matches = [(p, row) for p, row in claims if row["lease_id"] == ident]
        events = lease.events(root)
        mine = [e for e in events if e.get("lease") == ident]
        latest = lease.latest(events)
        current = latest.get(ident)
        if not matches:
            # An already finished apply is idempotent: report the durable
            # archive only when the close is exactly this authorization's.
            require(current is not None and current.get("state") in lease.CLOSED
                    and current.get("reason") == REASON
                    and current.get("cid") is None
                    and current.get("proof") == proof,
                    "operator_retirement_claim_ambiguous")
            archive, archive_marker, record = _archive_record(
                root, current.get("archive"))
            require(record.get("claim_sha256") == claim_sha
                    and record.get("proof") == proof
                    and digest(archive_marker) == current.get("archive_sha256"),
                    "operator_retirement_archive_invalid")
            return {"schema": SCHEMA, "applied": False,
                    "already_retired": True, "archive": str(archive)}
        require(len(matches) == 1, "operator_retirement_claim_ambiguous")
        path, row = matches[0]
        require(digest(path) == claim_sha, "operator_retirement_claim_drift")
        require(len({claim["lease_id"] for _, claim in claims}) == len(claims)
                and sum(1 for _, claim in claims
                        if claim["lease_owner"] == row["lease_owner"]) == 1,
                "operator_retirement_owner_ambiguous")
        owner = row["controller"]
        require(isinstance(owner.get("cmdline_sha"), str)
                and SHA.fullmatch(owner["cmdline_sha"])
                and row.get("spawn_permit") is not None,
                "operator_retirement_invalid_identity")
        resume = current is not None and current.get("state") in lease.CLOSED
        if resume:
            require(current.get("state") == "reconciled"
                    and current.get("reason") == REASON
                    and current.get("cid") is None
                    and current.get("proof") == proof,
                    "operator_retirement_not_a_pending_lease")
            archive, archive_marker, record = _archive_record(
                root, current.get("archive"))
            require(record.get("claim_sha256") == claim_sha
                    and record.get("proof") == proof
                    and record.get("claim") == row
                    and mine and mine[-1] == current
                    and record.get("lease_history") == mine[:-1]
                    and digest(archive_marker) == current.get("archive_sha256"),
                    "operator_retirement_archive_invalid")
        else:
            require(len(mine) == 1 and mine[0].get("state") == "active"
                    and mine[0].get("mode") == "pilot"
                    and mine[0].get("cid") is None
                    and current == mine[0],
                    "operator_retirement_not_a_pending_lease")
            require(not any(event.get("state") not in lease.CLOSED
                            and event.get("lease") != ident
                            and lease._owner_of(event) == row["lease_owner"]
                            for event in latest.values()),
                    "operator_retirement_owner_arm_live")
        active = mine[0]

        token = ident.rsplit("-", 1)[-1]
        require(parallel_p1_reservation.STOP_TOKEN.fullmatch(token),
                "operator_retirement_stop_invalid")
        stop_path = root / ("STOP." + token)
        base = root / ARCHIVE
        stop_bytes = None
        if stop_path.exists() or stop_path.is_symlink():
            stop_bytes = _read_stop(stop_path, row["lease_owner"])
        if resume:
            require(stop_bytes is not None
                    or (archive / stop_path.name).is_file()
                    and not (archive / stop_path.name).is_symlink()
                    and hashlib.sha256((archive / stop_path.name).read_bytes()).hexdigest()
                    == record["stop"]["sha256"],
                    "operator_retirement_stop_drift")
        else:
            require(stop_bytes is not None, "operator_retirement_stop_unreadable")

        beat_path = heartbeat.path(root, ident)
        recorded = cidfiles(mine[:1])
        require(recorded, "operator_retirement_cidfile_missing")
        for cidfile in recorded:
            require(cidfile.is_relative_to(root) and binding.cidfile_absent(cidfile),
                    "operator_retirement_cidfile_present")
        marker_path = parallel_p1_reservation.paths(root, row)["pinned"]
        require(marker_path.is_file() and not marker_path.is_symlink(),
                "operator_retirement_reservation_invalid")
        check_capability = capability or permit.require_capability
        observed_capability = check_capability(
            root, storage_sha, graphroot, snapshot=snapshot,
            controller_pid_ns=owner["fingerprint"][1])
        needles = sorted({str(ident), str(row["lease_owner"]), str(row["token"]),
                          path.name, *[str(cidfile) for cidfile in recorded]})

        if not resume:
            require(beat_path.is_file() and not beat_path.is_symlink(),
                    "operator_retirement_heartbeat_missing")
            beat_sha = digest(beat_path)
            beat = json.loads(beat_path.read_bytes())
            observed_at = beat.get("at_utc")
            require(type(observed_at) in (float, int) and math.isfinite(observed_at),
                    "operator_retirement_heartbeat_mismatch")
            age = wall() - observed_at
            require(beat.get("schema") == heartbeat.SCHEMA
                    and beat.get("lease") == ident and beat.get("cid") is None
                    and all(beat.get(k) == owner[k]
                            for k in ("pid", "fingerprint", "cmdline_sha"))
                    and math.isfinite(age) and age >= 30,
                    "operator_retirement_heartbeat_mismatch")
            permit_path, history = permit.check(root, row)
            require(not permit.absent(permit_path),
                    "operator_retirement_not_published")
            require(len(history) >= 2 and history[0] == active
                    and all(e.get("state") not in lease.CLOSED for e in history),
                    "operator_retirement_authority_history_differs")
            permit.initial_active(root, row, [active])
            published = json.loads(permit_path.read_bytes())
            require(published.get("schema") == permit.SCHEMA
                    and published.get("claim_sha256") == claim_sha
                    and published.get("lease_id") == ident
                    and published.get("lease_owner") == row["lease_owner"]
                    and published.get("token") == row["token"]
                    and published.get("controller") == owner
                    and published.get("initial_lease_sha256")
                    == hashlib.sha256(resource_pool.canonical(active)).hexdigest(),
                    "operator_retirement_permit_binding_differs")
            permit_beat = published.get("heartbeat_sha256")
            if accept_refreshed_heartbeat:
                # The one tolerated difference: the same controller wrote a
                # newer CID-null heartbeat after the permit was published.
                # Identity and cid were checked above; the age bound holds.
                require(isinstance(permit_beat, str) and SHA.fullmatch(permit_beat)
                        and permit_beat != beat_sha
                        and observed_at >= _authorized_at(history, published),
                        "operator_retirement_heartbeat_not_refreshed")
            else:
                require(permit_beat == beat_sha,
                        "operator_retirement_permit_binding_differs")
            reservations = parallel_p1_reservation.observe(
                root, row, active, require_stop=True)
            require(list_containers(pinned) == [],
                    "operator_retirement_container_present")
            require(references(needles) == [],
                    "operator_retirement_process_reference")

        def prove():
            dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)
            require(digest(path) == claim_sha and digest(conf) == storage_sha
                    and namespace(pinned, graphroot) == str(graphroot)
                    and check_capability(root, storage_sha, graphroot,
                                         snapshot=snapshot,
                                         controller_pid_ns=owner["fingerprint"][1])
                    == observed_capability
                    and list_containers(pinned) == []
                    and references(needles) == [],
                    "operator_retirement_identity_drift")

        with resource_pool.claim_lock(path) as claim_fd:
            prove()
            prove()
            now = wall()
            require(not (root / "state").is_symlink() and not base.is_symlink(),
                    "operator_retirement_archive_invalid")
            if not resume:
                archive = base / (claim_sha + "-" + secrets.token_hex(8))
                record = {
                    "schema": SCHEMA, "at_utc": now, "claim_sha256": claim_sha,
                    "claim": row, "lease_history": mine,
                    "heartbeat_sha256": beat_sha,
                    "p1_reservations": reservations,
                    "capability_sha256": observed_capability,
                    "stop": {"path": str(stop_path),
                             "sha256": hashlib.sha256(stop_bytes).hexdigest(),
                             "size": len(stop_bytes)},
                    "storage_sha256": storage_sha, "graphroot": str(graphroot),
                    "proof": proof,
                    "residual_risk": "historical_spawn_not_provable_from_journal"}
                if accept_refreshed_heartbeat:
                    record["permit_heartbeat_sha256"] = permit_beat
                if not apply:
                    return dict(record, applied=False)
                base.mkdir(mode=0o700, exist_ok=True)
                archive.mkdir(mode=0o700)
                resource_pool._create(archive / "retirement.json", record)
                record_sha = digest(archive / "retirement.json")
                closed = {"schema": lease.SCHEMA, "lease": ident,
                          "owner": row["lease_owner"], "state": "reconciled",
                          "reason": REASON, "cid": None, "proof": proof,
                          "archive": archive.name,
                          "archive_sha256": record_sha, "at_utc": now}
                lease.append(root, closed)
                require(lease.latest(lease.events(root)).get(ident) == closed,
                        "operator_retirement_close_not_proven")
            if stop_bytes is not None:
                require(_read_stop(stop_path, row["lease_owner"]) == stop_bytes,
                        "operator_retirement_stop_drift")
                os.rename(stop_path, archive / stop_path.name)
                resource_pool._sync(root)
            resource_pool.require_claim_inode(path, claim_fd)
            os.rename(path, archive / path.name)
            resource_pool._sync(archive)
            resource_pool._sync(directory)
            resource_pool._sync(base)
            resource_pool._sync(root)
        return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lease", required=True)
    parser.add_argument("--claim-sha256", required=True)
    parser.add_argument("--storage-sha256", required=True)
    parser.add_argument("--graphroot", required=True)
    parser.add_argument("--authorization", required=True,
                        help="exact board/operator authorization record")
    parser.add_argument("--apply", action="store_true",
                        help="archive after every proof; default is inspect only")
    parser.add_argument("--accept-refreshed-heartbeat", action="store_true",
                        help="accept a CID-null heartbeat the same controller "
                             "refreshed after the permit; recorded in the proof")
    args = parser.parse_args()
    result = retire_authorized(
        args.root, ident=args.lease, claim_sha=args.claim_sha256,
        storage_sha=args.storage_sha256, graphroot=args.graphroot,
        authorization=args.authorization, apply=args.apply,
        accept_refreshed_heartbeat=args.accept_refreshed_heartbeat)
    if args.apply:
        print("OPERATOR_AUTHORIZED_CLAIM_RETIRED", result, flush=True)
    else:
        print(json.dumps(result, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
