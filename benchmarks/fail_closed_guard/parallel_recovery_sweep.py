"""Bounded discovery of provably dead claims, using the existing exact recovery.

This is maintenance, not admission: a failed proof leaves the original
claim and lease intact, and admission still independently checks all peers.
"""
import json
from pathlib import Path

from . import parallel_recovery as recovery, proc, resource_pool
from .errors import GuardExceeded


def sweep(root, *, graphroot, storage_sha, limit=16,
          snapshot=proc.snapshot, recover=recovery.recover):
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
            if pid in table:
                continue
            attempted += 1
            archive = recover(root, ident=row["lease_id"], claim_sha=sha,
                              storage_sha=storage_sha, graphroot=graphroot,
                              snapshot=snapshot)
            rows.append({"state": "recovered", "lease": row["lease_id"],
                         "archive": archive.name})
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError) as exc:
            rows.append({"state": "refused", "claim": path.name,
                         "reason": getattr(exc, "reason", type(exc).__name__)})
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
