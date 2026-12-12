"""Independent, bounded exact-claim maintenance during watchdog outages.

A PX supervisor may be unable to reach its own startup recovery while the
watchdog readiness check refuses admission. This monitor neither grants
readiness nor launches, signals or removes any worker or container. It invokes
the existing exact recovery transaction only for proven dead candidates.
"""
import argparse
import json
from pathlib import Path
import time

from . import heartbeat, parallel_recovery_sweep as sweep, proc, resource_pool
from . import watchdog_contract
from .errors import GuardExceeded


def once(root, registry_path, *, readiness=None, recover=None, snapshot=None):
    """Validate the registry namespace and independently inspect readiness."""
    from assembler_bench import exploratory_policy, px_execution
    root = Path(root)
    data = exploratory_policy.checked(registry_path)
    baseline = px_execution.checked_baseline(root, data)
    if baseline is None:
        raise GuardExceeded("parallel_recovery_invalid_config")
    graphroot = str(Path(json.loads(baseline.read_bytes())["image_store"]).resolve() / "store")
    check = readiness or watchdog_contract.require_watchdog_readiness
    try:
        check(heartbeat.alive_path(root), graphroot=graphroot, snapshot=proc.snapshot)
    except GuardExceeded as exc:
        # A foreign namespace is not a recovery target. No mutation on an
        # ambiguous binding; the usual fail-closed admission remains in force.
        if exc.reason not in ("watchdog_unavailable", "watchdog_failed"):
            return {"status": "blocked", "reason": exc.reason, "recovery": []}
        directory = resource_pool._directory(root)
        if directory.is_symlink() or not directory.is_dir():
            raise GuardExceeded("parallel_claim_unreadable")
        if not any(directory.iterdir()):
            return {"status": "waiting", "reason": exc.reason, "recovery": []}
        # from_registry revalidates the namespace and its exact storage config.
        results = (recover or sweep.from_registry)(root, registry_path)
        return {"status": "maintenance", "reason": exc.reason, "recovery": results}
    # A ready watchdog does not make a dead peer's claim harmless: admission
    # refuses every new slot while any claim names an absent controller
    # (parallel_peer_identity_lost). Offer exactly those to the same sweep.
    if dead_claims(root, snapshot=snapshot or proc.snapshot):
        results = (recover or sweep.from_registry)(root, registry_path)
        return {"status": "maintenance", "reason": "parallel_peer_identity_lost",
                "recovery": results}
    return {"status": "ready", "recovery": []}


def dead_claims(root, *, snapshot):
    """Claim file names whose recorded controller identity is absent."""
    directory = resource_pool._directory(Path(root))
    if directory.is_symlink() or not directory.is_dir():
        raise GuardExceeded("parallel_claim_unreadable")
    table = snapshot()
    dead = []
    for path in sorted(directory.iterdir()):
        try:
            owner = json.loads(path.read_bytes())["controller"]
            present = heartbeat.identity(owner["pid"], table) == owner
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError):
            present = False
        if not present:
            dead.append(path.name)
    return dead


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--armed", action="store_true")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    if not args.armed:
        parser.error("explicit --armed required for exact claim maintenance")
    if not 15 <= args.interval <= 600:
        parser.error("interval must be between 15 and 600 seconds")
    # The exact recovery transaction owns its own locks; this lock prevents
    # duplicate monitor loops, not ordinary worker execution.
    with resource_pool.locked(args.root / ".parallel-recovery-monitor.lock", blocking=False):
        previous = None
        while True:
            try:
                row = once(args.root, args.registry)
            except (GuardExceeded, OSError, ValueError, KeyError, TypeError) as exc:
                row = {"status": "blocked", "reason": getattr(exc, "reason", type(exc).__name__),
                       "recovery": []}
            if row != previous or args.once:
                print(json.dumps(row, sort_keys=True), flush=True)
                previous = row
            if args.once:
                return 0 if row["status"] != "blocked" else 1
            time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
