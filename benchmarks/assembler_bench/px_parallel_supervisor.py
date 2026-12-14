"""Explicit production adapter for the neutral concurrent dispatcher.

The global worker inode is a shared barrier for ordinary arms, including
posthoc publication, and remains exclusive for registry changes, old-style
campaigns and maintenance. A second coordinator cannot run this loop.
"""
import hashlib
import logging
import os
from itertools import islice

from benchmarks.kernel_accounting.profile import ResourceProfile
from fail_closed_guard import parallel_recovery_sweep, parallel_stale_stop, resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import PX, Request

from . import px_cohort_scheduler as sched, px_supervisor as sup
from .parallel_dispatch import Deferred, Dispatcher

# Only genuine pre-spawn admission refusals are deferred. Unexpected
# exceptions stop the dispatch loop after draining, retaining raw evidence.
PRELAUNCH = frozenset((
    "lock_unavailable", "global_stop", "parallel_capacity_unavailable",
    "parallel_peer_identity_lost", "parallel_unknown_active_lease",
    "parallel_duplicate_lease", "watchdog_unavailable",
    "resource_profile_unavailable", "watchdog_failed", "watchdog_unbound",
))


RETRY_PRESERVATION_DEFERRED = "retry preservation needs exact arm proof or idle boundary"


def request_key(arm):
    # Opaque canonical output identity, not an assembler preference.
    return "px:" + sched.receipt_id(arm)


def maintenance_requested(supervisor):
    """Respect the existing pool boundary without cancelling live work."""
    return supervisor._stopped() or (supervisor.root / "P1_BOUNDARY_CLAIM").exists()


def _legacy_reconciled_proof(root, arm, prior, request):
    """Bind one never-bound attempt to its archived interrupted retirement.

    The retirement record is the only durable link from this arm to its
    lease: it names the exact claim, the reconciled journal close and the
    terminal receipt. Anything less exact refuses preservation, so the
    caller keeps the exclusive-boundary fallback.
    """
    from . import px_attempt_retention as retention
    from fail_closed_guard.parallel_interrupted import REASON, SCHEMA

    if prior.get("failure_reason") != "binding_unavailable":
        raise ValueError("legacy retirement covers binding_unavailable only")
    receipt_sha = retention._sha(sched.receipt_path(root, arm))
    expected = {"method": REASON, "historical_spawn": "unknown",
                "current_quiescence": True, "kernel_enforcement": False,
                "receipt_sha256": receipt_sha}
    base = root / "state" / "parallel-interrupted-retirement"
    if not base.is_dir() or base.is_symlink():
        raise ValueError("no interrupted retirement archive")
    candidates = []
    for archive in sorted(base.iterdir()):
        if archive.is_symlink() or not archive.is_dir() \
                or not sched.SHA256.fullmatch(archive.name):
            continue
        marker = archive / "retirement.json"
        if not marker.is_file() or marker.is_symlink():
            continue
        try:
            record = retention._read(marker)
        except (OSError, ValueError):
            continue
        claim = record.get("claim")
        if (not isinstance(claim, dict)
                or (claim.get("request") or {}).get("key") != request.key):
            continue
        candidates.append((archive, marker, record, claim))
    if len(candidates) != 1:
        raise ValueError("interrupted retirement is absent or ambiguous")
    archive, marker, record, claim = candidates[0]
    lease_id = claim.get("lease_id")
    if (record.get("schema") != SCHEMA or claim.get("lease_owner") != lease_id
            or not isinstance(lease_id, str) or not lease_id
            or record.get("claim_sha256") != archive.name
            or record.get("proof") != {**expected,
                                       "claim_sha256": archive.name}):
        raise ValueError("interrupted retirement identity differs")
    archived = [p for p in archive.iterdir() if p.name != "retirement.json"]
    if (len(archived) != 1 or retention._sha(archived[0]) != archive.name
            or retention._read(archived[0]) != claim):
        raise ValueError("archived claim differs from retirement record")
    rows = retention._leases(root).get(lease_id) or []
    if len(rows) != 2:
        raise ValueError("legacy lease history is not the retired pair")
    active, closed = rows[0][1], rows[1][1]
    cidfile = root / ("pilot-" + lease_id + ".cid")
    if (active.get("state") != "active" or active.get("mode") != "pilot"
            or any(active.get(k) is not None for k in ("cid", "pid", "fingerprint"))
            or active.get("cidfile") != str(cidfile)
            or retention._owner_of(active) != lease_id
            or closed.get("state") != "reconciled" or closed.get("reason") != REASON
            or closed.get("proof") != record["proof"] or closed.get("cid") is not None
            or retention._owner_of(closed) != lease_id
            or cidfile.exists() or cidfile.is_symlink()):
        raise ValueError("legacy lease close differs from retirement proof")
    return lease_id, {"legacy_lease_id": lease_id,
                      "legacy_claim_sha256": archive.name,
                      "legacy_retirement_sha256": retention._sha(marker),
                      "legacy_method": REASON}


def prepare_parallel_retry(supervisor, arm, prior, request, fingerprint):
    """Preserve one closed infrastructure attempt under its exact arm lock.

    The caller holds the canonical per-arm lock. Unrelated live claims do
    not matter; a fresh absence proof, matching released lease and exact
    prior receipt must independently prove this arm cannot still write.
    A never-bound attempt retired by explicit interrupted-claim maintenance
    binds that archived retirement and its reconciled close instead.
    Unavailable proof falls back to the existing exclusive idle boundary.
    """
    from . import px_attempt_retention as retention, px_retry_authorization as authz
    from .px_retention import _observed_dead, arm_output_dir
    from benchmarks.migrate_scratch_archives import _active_fds

    root = supervisor.root
    attempt = prior.get("attempt")
    if (request.key != request_key(arm) or prior.get("outcome") != "failure"
            or prior.get("failure_reason") not in sched.INFRASTRUCTURE_FAILURE_REASONS
            or type(attempt) is not int or not 1 <= attempt < sched.AUTHORIZED_EXTRA_ATTEMPT
            or (attempt == sched.MAX_INFRA_ATTEMPTS and authz.verify(root,arm) is None)):
        return False
    try:
        with resource_pool.locked(root/".global-worker.lock",shared=True,blocking=False):
            claim = resource_pool._path(root,request.key)
            def unchanged():
                return (not maintenance_requested(supervisor)
                        and not claim.exists() and not claim.is_symlink()
                        and sup.eligibility_fingerprint(root,supervisor.registry)==fingerprint
                        and sched.verify_receipt(root,arm)==prior)
            if not unchanged():
                return False
            legacy_lease = None
            try:
                cid, proof = retention._bound_report(
                    root, prior, retention._reports(root), retention._leases(root),
                    allow_watchdog_failed=True)
            except ValueError:
                # A never-bound legacy attempt has no CID or released lease
                # for the bound path to name. Its archived retirement plus
                # reconciled journal close is the exact substitute proof.
                legacy_lease, proof = _legacy_reconciled_proof(
                    root, arm, prior, request)
                cid = None

            def container_absent():
                if cid is not None:
                    return _observed_dead(root, cid)
                cidfile = root / ("pilot-" + legacy_lease + ".cid")
                return not cidfile.exists() and not cidfile.is_symlink()
            output = arm_output_dir(root,arm)
            archive = root/"outputs"/"attempts"/(
                arm["tool_id"]+"-"+arm["alias"]+f".attempt-{attempt:03d}")
            for path in (output,archive):
                if path.resolve()!=path or path.is_symlink() or (path.exists()
                        and (not path.is_dir() or _active_fds(path,os.getpid()) is not None)):
                    return False
            if not (output.is_dir() or archive.is_dir()):
                return False
            if not container_absent() or not unchanged():
                return False
            receipt = sched.receipt_path(root,arm)
            audit = {"schema":"ivanka.px.parallel-retry-preservation.v1",
                     "receipt_id":sched.receipt_id(arm),"attempt":attempt,
                     "receipt_sha256":retention._sha(receipt),"container_id":cid,
                     **proof}
            audit_dir = root/"state"/"parallel-retry-preservation"
            audit_dir.mkdir(exist_ok=True)
            if audit_dir.resolve()!=audit_dir:
                return False
            marker = audit_dir/(hashlib.sha256(request.key.encode()).hexdigest()
                               +f".attempt-{attempt:03d}.json")
            if marker.exists() or marker.is_symlink():
                if retention._read(marker)!=audit:
                    return False
            else:
                resource_pool._create(marker,audit)
            if not unchanged() or not container_absent():
                return False
            supervisor._preserve_attempt(arm,attempt)
            return True
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,GuardExceeded):
        return False


def execute_arm(supervisor, arm, plan, request, fingerprint):
    root = supervisor.root
    if maintenance_requested(supervisor):
        raise Deferred("maintenance boundary")
    locks = root / "state" / "parallel-arm-locks"
    locks.mkdir(parents=True, exist_ok=True)
    if locks.is_symlink():
        raise ValueError("parallel arm locks must be project-owned")
    lock = locks / (hashlib.sha256(request.key.encode()).hexdigest() + ".lock")
    try:
        with resource_pool.locked(lock, blocking=False):
            if maintenance_requested(supervisor):
                raise Deferred("maintenance boundary")
            # Exact prior infrastructure attempts need preservation under the
            # existing exclusive boundary; never move ambiguous active output.
            prior = sched.verify_receipt(root, arm)
            if prior is not None:
                if (sched._receipt_accepted(prior)
                        and not sched._authorized_retry_available(root,arm,prior)):
                    return "already"
                if (not prepare_parallel_retry(supervisor,arm,prior,request,fingerprint)
                        and not supervisor._prepare_retry(arm,prior,prior.get("attempt",1))):
                    raise Deferred(RETRY_PRESERVATION_DEFERRED)
            with resource_pool.locked(root / ".global-worker.lock",
                                      shared=True, blocking=False):
                if sup.eligibility_fingerprint(root, supervisor.registry) != fingerprint:
                    raise Deferred("registry changed")
                if maintenance_requested(supervisor):
                    raise Deferred("maintenance boundary")
                if sched.verify_receipt(root, arm) != prior:
                    raise Deferred("canonical receipt changed")
                if sched.receipt_id(arm) in plan.get("remap_all_ids", []):
                    if not sched.remap_pending(root, [arm]):
                        return "already"
                completed = []
                outcome = supervisor._run_arm(
                    arm, plan, completed, parallel_request=request,
                    retry_prepared=prior is not None)
                if outcome in ("deferred", "stopped"):
                    raise Deferred(outcome)
                if outcome == "retry":
                    return outcome
                if completed != [sched.receipt_id(arm)]:
                    raise ValueError("parallel arm returned no verified terminal identity")
                # The ordinary terminal runner has already extracted and
                # sealed measurements and applied default-deny retirement.
                # Historical archive tools are explicit migration utilities,
                # never a post-execution storage policy.
                return "finished"
    except GuardExceeded as exc:
        if exc.reason in PRELAUNCH:
            raise Deferred(exc.reason) from exc
        raise


def retire_superseded_after_completion(supervisor, arm):
    """Reclaim closed retry scratch after the worker releases its arm lock."""
    if arm["tool_id"] == sched.REMAP_TOOL_ID:
        from .px_closed_remap_gc import retire
        from benchmarks.clean_run import SharedStore, terminal_seals
        store = SharedStore(supervisor.root)
        for folder in (supervisor.root/"remap/attempts").glob(arm["alias"]+"-*"):
            if (folder/"scratch").is_dir() and not terminal_seals(folder):
                try:
                    retire(folder,store,apply=True)
                except (GuardExceeded, OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                    logging.info("PX remap scratch retirement deferred %s: %s",folder,exc)
        return
    from . import px_attempt_retention as retention
    from .px_closed_failure_gc import retire_failure
    from benchmarks.clean_run import SharedStore, terminal_seals
    name = f"{arm['tool_id']}-{arm['alias']}.attempt-001"
    archive = supervisor.root/"outputs"/"attempts"/name
    try:
        receipt = sched.verify_receipt(supervisor.root, arm)
        if receipt is None:
            return
        store = SharedStore(supervisor.root)
        # This callback runs after the worker releases the arm lock. Failed
        # scratch does not become scientific evidence just because a retry
        # was necessary. Sealed history remains on its original proof path.
        for folder in [supervisor.root/"outputs"/f"{arm['tool_id']}-{arm['alias']}"] + [
                supervisor.root/"outputs"/"attempts"/
                f"{arm['tool_id']}-{arm['alias']}.attempt-{i:03d}"
                for i in range(1, receipt.get("attempt", 1))]:
            if ((folder/"scratch").is_dir() and not terminal_seals(folder)
                    and (folder.parent.name == "attempts" or receipt["outcome"] == "failure")):
                try:
                    result = retire_failure(folder, store, apply=True)
                    logging.info("PX closed failed scratch retirement %s", result)
                except (GuardExceeded, OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                    logging.warning("PX closed failed scratch retirement deferred %s: %s", folder, exc)
        from .px_quarantine_gc import retire as retire_quarantine
        for folder in (supervisor.root/"outputs/quarantine").glob(
                f"{arm['tool_id']}-{arm['alias']}.attempt-*.recreated-*"):
            if folder.is_dir():
                try:
                    logging.info("PX quarantine retirement %s",retire_quarantine(folder,store,apply=True))
                except (GuardExceeded,OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:
                    logging.warning("PX quarantine retirement deferred %s: %s",folder,exc)
        marker = supervisor.root/"state"/"closed-failure-retirements"/(name+".json")
        if receipt.get("attempt") != 2 or not archive.is_dir() or marker.exists():
            return
        report = retention.retire_parallel(supervisor.root, only=name)
        if report["skipped"] or report.get("deferred"):
            logging.warning("PX historical scratch retirement deferred: %s",
                            report["skipped"])
    except (GuardExceeded, OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        logging.warning("PX historical scratch retirement deferred: %s", exc)


def start_parallel(supervisor, *, dispatch_cls=Dispatcher):
    """Drain on registry/maintenance changes; never cancel an active future.

    Receipts are the authority. A checkpoint is written by this single
    coordinator only, and only after a worker's final publication returns.
    """
    root = supervisor.root
    budget, _digest = resource_pool.read_budget(root)
    from .exploratory_runtime.pilot import RAM_LIMIT
    if budget.arm_memory_bytes != RAM_LIMIT:
        raise ValueError("parallel budget differs from fixed PX container memory")
    if not budget.background_slots:
        raise ValueError("parallel budget has no background slots")
    coordinator = root / ".px-parallel-coordinator.lock"
    with resource_pool.locked(coordinator, blocking=False):
        if maintenance_requested(supervisor):
            return {"status": "stopped", "completed": [], "deferred": []}
        # Legacy immutable readers cannot race the creation of a new index
        # lock at the first parallel writer.
        with sched.receipt_transaction(root, write=True):
            pass
        sup.terminal_recovery.consume_records(root)
        # A host restart can leave durable claims whose exact controller
        # and container have disappeared. Only the independent recovery
        # transaction may retire them, and ambiguous claims still block.
        if any((root / "state" / "parallel-claims").iterdir()) \
                or parallel_stale_stop.tokens(root):
            try:
                for row in parallel_recovery_sweep.from_registry(root, supervisor.registry):
                    logging.info("parallel PX startup recovery %s", row)
            except (GuardExceeded, OSError, ValueError) as exc:
                logging.warning("parallel PX recovery deferred: %s", exc)
        fingerprint = sup.eligibility_fingerprint(root, supervisor.registry)
        plan = sched.build_plan(supervisor.registry, supervisor.source, root)
        if plan.get("blocked"):
            logging.warning("PX arms blocked: %s",
                            [(sched.receipt_id(x["arm"]), x["reason"])
                             for x in plan["blocked"]])
        if plan.get("recovered"):
            logging.warning("PX receipt index recovered: %s",
                            [x["receipt_id"] for x in plan["recovered"]])
        runnable = {t for t in plan["tools"]
                    if sup.verify_handoff(root, supervisor.registry, t)}
        if supervisor.remap_runner is not None and supervisor.remap_runner.ready():
            runnable.add(sched.REMAP_TOOL_ID)
        if not runnable:
            raise sup.HandoffRequired("no verified image-agent handoff")
        if fingerprint != sup.eligibility_fingerprint(root, supervisor.registry):
            return {"status": "replan", "completed": [], "deferred": []}
        pending = {request_key(a): a for a in sched.resume(plan, root)
                   if a["tool_id"] in runnable}
        if not pending:
            return {"status": "idle", "completed": [], "deferred": [],
                    "blocked": plan.get("blocked", [])}
        profile = ResourceProfile(budget.threads, budget.arm_memory_bytes, True)
        completed, deferred, retry_deferred = [], set(), set()
        draining, status = False, "advanced"
        # This is only a scheduling hint. execute_arm still independently
        # verifies receipts and every admission/teardown prerequisite.
        first_attempts = {
            key for key, arm in pending.items()
            if arm["tool_id"] == sched.REMAP_TOOL_ID
            or not os.path.lexists(sched.receipt_path(root, arm))
        }
        initial_fill = True

        def execute(req):
            return execute_arm(supervisor, pending[req.key], plan, req, fingerprint)

        with dispatch_cls(budget, execute) as dispatch:
            while pending or dispatch.inflight:
                if maintenance_requested(supervisor):
                    draining, status = True, "stopped"
                elif fingerprint != sup.eligibility_fingerprint(root, supervisor.registry):
                    draining, status = True, "replan"
                if not draining and len(dispatch.inflight) < budget.background_slots:
                    # Already dispatched jobs count toward catch-up planning,
                    # but a refused request remains outstanding. Do not spin
                    # on it until another job finishes, or a fresh cycle.
                    slots = budget.background_slots - len(dispatch.inflight)
                    unavailable = deferred | set(dispatch.inflight)
                    queue = (a for a in sup.balanced_pending(plan, list(pending.values()))
                             if request_key(a) not in unavailable)
                    if initial_fill:
                        # Fill the first batch with ordinary work before
                        # paying historical retry-preservation costs. Keep
                        # the neutral catch-up order within each class.
                        fresh, fallback = [], []
                        for arm in queue:
                            if request_key(arm) in first_attempts:
                                fresh.append(arm)
                                if len(fresh) == slots:
                                    break
                            elif len(fallback) < slots:
                                fallback.append(arm)
                        queue = iter(fresh + fallback)
                    chosen = dispatch.dispatch(
                        Request(request_key(a), PX, profile)
                        for a in islice(queue, slots))
                    if chosen:
                        initial_fill = False
                        logging.info("parallel PX dispatch %s", [r.key for r in chosen])
                if not dispatch.inflight:
                    if draining or not pending:
                        break
                    # A whole pass with no live work returns to s6's bounded
                    # retry loop. It does not relabel a deferred arm.
                    status = "deferred"
                    break
                results = dispatch.collect(timeout=1)
                if not results:
                    continue
                progressed = False
                for req, kind, value in results:
                    if kind == "error":
                        logging.error("parallel PX arm failed outside terminal contract: %s: %r",
                                      req.key, value)
                        draining, status = True, "error"
                    elif kind == "deferred":
                        deferred.add(req.key)
                        if value == RETRY_PRESERVATION_DEFERRED:
                            # An unrelated terminal receipt proves neither
                            # the exact arm's history nor an exclusive idle
                            # boundary. Reconsider on the next drained pass,
                            # not after every peer completion.
                            retry_deferred.add(req.key)
                        logging.info("parallel PX deferred %s: %s", req.key, value)
                    elif value == "retry":
                        retire_superseded_after_completion(supervisor, pending[req.key])
                        deferred.add(req.key)
                        retry_deferred.add(req.key)
                        progressed = True
                    else:
                        arm = pending.pop(req.key)
                        if value == "finished":
                            completed.append(sched.receipt_id(arm))
                            retire_superseded_after_completion(supervisor, arm)
                        progressed = True
                if progressed:
                    # Defer retries needing the exclusive boundary until
                    # the current batch drains; keep normal catch-up active.
                    deferred = set(retry_deferred)
                    sched.write_checkpoint(root, plan, completed)
        return {"status": status, "completed": completed,
                "deferred": sorted(deferred), "remaining": len(pending),
                "blocked": plan.get("blocked", [])}
