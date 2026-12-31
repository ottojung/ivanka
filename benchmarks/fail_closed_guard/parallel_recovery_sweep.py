"""Bounded discovery of provably dead claims, using the existing exact recovery.

This is maintenance, not admission: a failed proof leaves the original
claim and lease intact, and admission still independently checks all peers.
A claim whose lease was already released before any CID bind cannot pass the
bound-CID recovery; it is offered to the released-claim retirement, which
repeats its own independent absence proof before archiving anything.
After claims, claim-less orphaned ``STOP.<token>`` sentinels whose exact
lease already closed are offered to the stale-stop retirement, which
repeats its own identity and absence proof before archiving anything.
Both phases share the same bounded attempt limit.
"""
import json
from pathlib import Path

from . import parallel_recovery as recovery
from . import parallel_stale_stop as stale_stop
from . import proc, resource_pool
from .errors import GuardExceeded

from . import lease


def never_bound(root, ident):
    """True when the journal holds a lease for ident and none of its events
    ever carried a CID. A spawn-permit claim whose permit was issued but whose
    spawn never produced a CID (for example ENOSPC inside the spawn call) is
    refused by both recovery paths; it is offered to the unbound retirement,
    which repeats its own full absence proof before closing or archiving.

    The launcher journals its lifecycle under the same lease identity in
    ``lease_id`` rather than ``lease`` (spawn authorization, bind failure,
    startup abort). A CID recorded there still names a container, so both
    spellings are read before a claim is offered to unbound retirement."""
    try:
        events = lease.events(root)
    except (GuardExceeded, OSError, ValueError):
        return False
    mine = [e for e in events
            if str(ident) in (e.get("lease"), e.get("lease_id"))]
    return bool(mine) and all(e.get("cid") is None for e in mine)


def aborted_with_proof(root, ident):
    """True when every CID of this lease comes from a startup abort that tore
    that exact container down with a fresh-absence proof.

    Observed 2026-12-24 on marceline-dev: an arm's watchdog failed closed
    during container start, the launcher's startup abort removed the exact CID
    with a proof, and the lease stayed active. Exact-CID recovery refuses it
    (the lease never bound that CID) and so did unbound retirement (a CID is in
    the history), so the watchdog kept failing closed and every later arm in
    the pool was refused. Retirement still repeats its own proof, including a
    fresh exact inspect of each aborted CID."""
    from . import parallel_retirement
    try:
        events = lease.events(root)
    except (GuardExceeded, OSError, ValueError):
        return False
    cids = parallel_retirement.aborted_cids(events, ident)
    return bool(cids)


def sweep(root, *, graphroot, storage_sha, limit=16,
          snapshot=proc.snapshot, recover=recovery.recover, retire=None,
          stale_stop_retire=None):
    root = Path(root)
    if type(limit) is not int or limit < 1:
        raise ValueError("positive recovery limit required")
    directory = resource_pool._directory(root)
    if directory.is_symlink() or not directory.is_dir():
        raise GuardExceeded("parallel_claim_unreadable")
    _, budget = resource_pool.read_budget(root)
    table = snapshot()
    rows = []
    attempted = 0
    for path in sorted(directory.iterdir()):
        if attempted >= limit:
            break
        try:
            # Read a stable candidate under the same pool lock; recover()
            # independently rechecks all identities, exact digest and locks.
            with resource_pool.locked(root / ".resource-pool.lock"):
                if not path.exists():
                    continue
                row, _ = resource_pool._parse(path, budget)
                sha = recovery.digest(path)
            owner = row["controller"]
            pid = owner["pid"]
            if type(pid) is not int or pid <= 0:
                raise GuardExceeded("parallel_recovery_invalid_identity")
            finger = owner.get("fingerprint")
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError) as exc:
            rows.append({"state": "refused", "claim": path.name,
                         "reason": getattr(exc, "reason", type(exc).__name__)})
            continue
        # A reused PID number is not the original controller. Only skip when
        # the original identity is still present somewhere in the process
        # table; PID reuse means the original is absent and the claim is a
        # candidate for exact recovery/retirement.
        if (isinstance(finger, list) and len(finger) == 2
                and any([v.get("starttime"), v.get("pid_ns")] == finger
                        for v in table.values())):
            continue
        attempted += 1
        try:
            archive = recover(root, ident=row["lease_id"], claim_sha=sha,
                              storage_sha=storage_sha, graphroot=graphroot,
                              snapshot=snapshot)
            rows.append({"state": "recovered", "lease": row["lease_id"],
                         "archive": archive.name})
            continue
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError) as exc:
            # A CID anywhere in this lease's history means a container may
            # exist; only exact-CID recovery may touch that, never unbound
            # retirement, whatever reason the recovery reported.
            if not (never_bound(root, row["lease_id"])
                    or aborted_with_proof(root, row["lease_id"])):
                rows.append({"state": "refused", "claim": path.name,
                             "reason": getattr(exc, "reason", type(exc).__name__)})
                continue
        # A released, never-bound lease (or one whose only CIDs a startup
        # abort removed with an exact proof) has no CID left to recover. It is still
        # not admission authority: the retirement independently proves
        # controller death, cidfile and process absence, no live arm, an
        # unchanged namespace and an empty store.
        if retire is None:
            from . import parallel_retirement
            retire = parallel_retirement.retire_unbound
        try:
            archive = retire(root, ident=row["lease_id"], claim_sha=sha,
                             storage_sha=storage_sha, graphroot=graphroot,
                             snapshot=snapshot)
            rows.append({"state": "retired", "lease": row["lease_id"],
                         "archive": archive.name})
        except (GuardExceeded, OSError, ValueError, KeyError,
                TypeError) as refused:
            rows.append({"state": "refused", "claim": path.name,
                         "reason": getattr(refused, "reason",
                                           type(refused).__name__)})
    if stale_stop_retire is None:
        stale_stop_retire = stale_stop.retire_stale_stop
    for token in stale_stop.tokens(root):
        if attempted >= limit:
            break
        attempted += 1
        try:
            archive = stale_stop_retire(root, token=token,
                                        snapshot=snapshot)
            rows.append({"state": "stale_stop_retired",
                         "stop": "STOP." + token,
                         "archive": archive.name})
        except (GuardExceeded, OSError, ValueError, KeyError,
                TypeError) as refused:
            rows.append({"state": "refused", "stop": "STOP." + token,
                         "reason": getattr(refused, "reason",
                                            type(refused).__name__)})
    return rows


def from_registry(root, registry_path):
    """Use the same checked immutable namespace baseline as PX admission."""
    from assembler_bench import exploratory_policy, px_execution
    registry = exploratory_policy.checked(registry_path)
    baseline = px_execution.checked_baseline(root, registry)
    if baseline is None:
        raise GuardExceeded("parallel_recovery_invalid_config")
    data = json.loads(baseline.read_bytes())
    graphroot = str(Path(data["image_store"]).resolve() / "store")
    return sweep(root, graphroot=graphroot,
                 storage_sha=recovery.digest(Path(root) / "storage.conf"))
