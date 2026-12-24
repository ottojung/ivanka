"""Close the lease of a COPY build that ended without releasing it.

``copy_overlay.run`` releases its lease only after an exact-group teardown
proof.  When that proof could not be made (for example the natural-exit proof
inside a user namespace before the watchdog accepted unreadable namespace
files of non-members), the build is recorded as failed and its lease stays
``active_unreleased``, which keeps the shared PX boundary closed.
:func:`recover` repeats exactly the failure path of ``run`` for such a lease:
the same exact-group teardown proof (no signal to anything but the verified
bound group; natural absence must be proven from a fresh snapshot), the same
owned-orphan cleanup in the pinned store and the same fail-closed watchdog
evidence, then the release.  It never turns a failed build into a completed
one and refuses any lease that is not a bound COPY group.
"""
import os
import time
from pathlib import Path

from . import copy_overlay, lease, orphans, proc, store, watchdog
from .errors import GuardExceeded


def recover(root, ident, *, storage_conf, graphroot, env=None, snapshot=None,
            command=None, sleep=None, monotonic=None):
    take = snapshot if snapshot is not None else proc.snapshot
    command = command or orphans.command
    nap = sleep if sleep is not None else time.sleep
    mono = monotonic if monotonic is not None else time.monotonic
    root = Path(root)
    with copy_overlay.shared_lock(root):
        copy_overlay.require_px_root(root)
        pinned = store.pin_env(dict(env if env is not None else os.environ),
                               storage_conf=storage_conf)
        store.verify_namespace(pinned, graphroot, command=command)
        bound = watchdog.bound_from_lease(root, ident, pinned)
        if bound.get("state") != "bound_group" or bound.get("mode") != "copy_overlay":
            raise GuardExceeded("no_exact_group_bound")
        if bound.get("graphroot") != str(graphroot):
            raise GuardExceeded("store_namespace_mismatch")
        proof = copy_overlay._teardown(
            bound, pinned=pinned, graphroot=graphroot, snapshot=take, sleep=nap,
            monotonic=mono, command=command, baseline=bound.get("baseline_ids") or [])
        watchdog.append_group_evidence(root, ident, reason="unreleased_after_failure",
                                       result="fail_closed", proof=proof)
        lease.release(root, ident, owner=ident, proof=proof)
        return proof
