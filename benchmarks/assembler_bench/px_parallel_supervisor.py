"""Explicit production adapter for the neutral concurrent dispatcher.

The global worker inode is a shared barrier for ordinary arms, including
posthoc publication, and remains exclusive for registry changes, old-style
campaigns and maintenance. A second coordinator cannot run this loop.
"""
import hashlib
import logging
import os
import time
from itertools import islice
from pathlib import Path

from benchmarks.kernel_accounting.profile import ResourceProfile
from fail_closed_guard import parallel_recovery_sweep, parallel_stale_stop, resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import PX, Request

from . import px_cohort_scheduler as sched, px_supervisor as sup
from . import px_supervisor_status as supervisor_status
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

# A retry whose preservation proof is unavailable is reconsidered after a
# bounded number of peer completions, doubling up to a cap. Excluding it for
# the lifetime of one long-lived coordinator starves it while fresh work never
# drains; reconsidering it after every completion churns on arms whose proof is
# still unavailable.
RETRY_RECONSIDER_INITIAL = 16
RETRY_RECONSIDER_MAX = 512


def retry_reconsider_step(previous):
    """Next cooldown for a repeatedly unpreservable retry, in completions."""
    return min(RETRY_RECONSIDER_MAX,
               max(RETRY_RECONSIDER_INITIAL, 2 * previous))


def request_key(arm):
    # Opaque canonical output identity, not an assembler preference.
    return "px:" + sched.receipt_id(arm)


def maintenance_requested(supervisor):
    """Respect the existing pool boundary without cancelling live work."""
    return (supervisor._stopped()
            or resource_pool.boundary_present(supervisor.root / "P1_BOUNDARY_CLAIM"))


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


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _archive_binds_receipt(root, arm, prior, archive):
    """True only when the attempt archive's sealed terminal evidence names
    the current canonical receipt and its launcher log, so the archive is
    this attempt's and not an older image's that reused the attempt number."""
    from benchmarks.retained_artifacts import RetentionGateError, sealed_document
    from . import px_attempt_retention as retention

    seal = archive / "terminal_evidence.json"
    if (archive.is_symlink() or not archive.is_dir() or seal.is_symlink()
            or not seal.is_file()):
        return False
    try:
        evidence = sealed_document(seal)
        sources = evidence["source_hashes"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError,
            RetentionGateError):
        return False
    runner = prior.get("runner_receipt_sha256")
    return (isinstance(sources, dict) and isinstance(runner, str)
            and sources.get("receipt") == retention._sha(sched.receipt_path(root, arm))
            and sources.get("launcher_log") == runner
            and evidence.get("failure") == prior)


def _terminal_evidence_proof(root, arm, prior):
    """Bind a retry to the launcher CID sealed in its terminal evidence.

    A launcher report can be missing or ambiguous, but the arm's sealed
    terminal record still names its launcher container beside the exact
    canonical receipt and launcher-log digests. Require that whole binding,
    the immutable sidecar, and a fresh exact-CID absence proof; a changed,
    unsealed or foreign seal refuses so the caller keeps its other proofs.
    """
    from benchmarks.retained_artifacts import sealed_document
    from . import px_attempt_retention as retention
    from .px_retention import _observed_dead, arm_output_dir

    runner = prior.get("runner_receipt_sha256")
    if not isinstance(runner, str) or not sched.SHA256.fullmatch(runner):
        raise ValueError("retry has no launcher log digest")
    attempt = prior.get("attempt")
    if type(attempt) is not int or not 1 <= attempt <= sched.MAX_ATTEMPT:
        raise ValueError("retry has no canonical attempt")
    output = arm_output_dir(root, arm)
    # Default-deny retirement moves a closed attempt's output into the
    # preserved archive. The seal there still names the exact canonical
    # receipt, so it is the same proof from a different project-owned path.
    archive = (root / "outputs" / "attempts"
               / (arm["tool_id"] + "-" + arm["alias"]
                  + f".attempt-{attempt:03d}"))
    sealed = None
    for base in (output, archive):
        if base.is_symlink() or (base.exists() and base.resolve() != base):
            raise ValueError("terminal evidence path is unsafe")
        candidate = base / "terminal_evidence.json"
        if base.is_dir() and candidate.is_file():
            sealed = candidate
            break
    if sealed is None:
        raise ValueError("terminal evidence output is unavailable")
    evidence = sealed_document(sealed)
    sources = evidence["source_hashes"]
    cid = evidence.get("launcher_container_id")
    if (not isinstance(cid, str) or not sched.SHA256.fullmatch(cid)
            or sources.get("launcher_container_id") != cid
            or sources.get("receipt") != retention._sha(sched.receipt_path(root, arm))
            or sources.get("launcher_log") != runner
            or evidence.get("failure") != prior):
        raise ValueError("terminal evidence does not bind the retry receipt")
    if not _observed_dead(root, cid):
        raise ValueError("terminal launcher container is present")
    return cid, {"terminal_evidence": retention._sha(
        sealed), "launcher_container_id": cid}


UNRECORDED_ATTEMPT_SCHEMA = "ivanka.px.unrecorded-attempt.v1"


def _tree_entries(path):
    """Every entry below ``path``, refusing a directory that cannot be listed.

    ``Path.rglob`` silently skips an unreadable directory, which would let
    unchecked entries bypass the quarantine manifest and its refusals.
    """
    entries = []
    for entry in os.scandir(path):
        child = Path(entry.path)
        entries.append(child)
        if entry.is_dir(follow_symlinks=False):
            entries.extend(_tree_entries(child))
    return entries


def _quarantine_unrecorded_attempt(root, arm, attempt, audit, archive, output):
    """Preserve a later attempt's unrecorded output before retrying.

    The exact preservation audit and its archive prove attempt ``attempt`` was
    already archived, so the canonical output cannot hold that attempt's
    bytes: every entry is strictly younger than the archive. It belongs to a
    later dispatch that stopped before publishing any receipt. The caller
    holds the arm lock, so that dispatch cannot still be writing. Move the
    output byte for byte into a digest-named quarantine with a manifest;
    any symlink, special file, unreadable entry or older entry refuses.
    """
    base = root / "state" / "parallel-unrecorded-attempts"
    if base.is_symlink() or (base.exists() and not base.is_dir()):
        return False
    next_attempt = sched.attempt_path(root, arm, attempt + 1)
    if next_attempt.exists() or next_attempt.is_symlink():
        # A preserved next receipt may describe this output; never separate it.
        return False
    floor = archive.lstat().st_mtime
    for path in _tree_entries(archive):
        floor = max(floor, path.lstat().st_mtime)
    entries = []
    for path in sorted(_tree_entries(output)):
        relative = path.relative_to(output).as_posix()
        if path.is_symlink() or path.lstat().st_mtime <= floor:
            return False
        if path.is_dir():
            entries.append([relative, "dir", None, None])
        elif path.is_file():
            entries.append([relative, "file", path.stat().st_size,
                            sched.sha256_file(path)])
        else:
            return False
    record = {
        "schema": UNRECORDED_ATTEMPT_SCHEMA,
        "receipt_id": sched.receipt_id(arm),
        "preserved_attempt": attempt,
        "unrecorded_attempt": attempt + 1,
        "preserved_archive": archive.name,
        "preservation_audit_sha256": hashlib.sha256(
            sched._json_bytes(audit)).hexdigest(),
        "entries": entries,
    }
    digest = hashlib.sha256(sched._json_bytes(record)).hexdigest()
    key = hashlib.sha256(("px:" + sched.receipt_id(arm)).encode()).hexdigest()
    stem = f"{key}.attempt-{attempt + 1:03d}.{digest}"
    manifest, target = base / (stem + ".json"), base / stem
    if target.exists() or target.is_symlink():
        return False
    base.mkdir(exist_ok=True)
    if base.resolve() != base:
        return False
    if manifest.exists():
        if manifest.read_bytes() != sched._json_bytes(record):
            return False
    else:
        sched._atomic_json(manifest, record)
    output.rename(target)
    return True


def _preservation_identity(root, arm, prior, request):
    """Exact identity or absence proof for one closed failed attempt.

    Returns ``(container_id, legacy_lease_id, store_absence, proof)``. The
    ordinary proofs bind a launcher report, a terminal seal or an archived
    interrupted retirement. When all are unavailable the pinned container
    inventory is still authoritative: the runner mounts the canonical arm
    output at /results, so a container from this arm is exactly one whose
    mount source is that directory. No matching container is a verifiable
    absence, not a guess from an unrelated empty store.
    """
    from . import px_attempt_retention as retention
    from .px_retention import _observed_dead, arm_store_containers

    try:
        cid, proof = retention._bound_report(
            root, prior, retention._reports(root), retention._leases(root),
            allow_watchdog_failed=True,
            allow_watchdog_retry_reasons=True,
            # Retry-only: the caller holds this arm's lock and rechecks
            # absence after the marker, so a launcher cleanup lost to a
            # storage failure or a reconciled lease can still be bound
            # by a fresh exact-CID probe. Retention never gets this.
            retry_absence=lambda value: _observed_dead(root, value))
        return cid, None, False, proof
    except ValueError:
        pass
    try:
        cid, proof = _terminal_evidence_proof(root, arm, prior)
        return cid, None, False, proof
    except (OSError, ValueError, RuntimeError, KeyError, TypeError,
            AttributeError):
        pass
    try:
        lease, proof = _legacy_reconciled_proof(root, arm, prior, request)
        return None, lease, False, proof
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        pass
    if arm.get("tool_id") == sched.REMAP_TOOL_ID:
        # Remap arms mount their own attempt directory at /results and have a
        # separate receipt publication path; the store invariant is PX-only.
        raise ValueError("remap arm has no PX store identity")
    matches = arm_store_containers(root, arm)
    if matches is None:
        raise ValueError("arm container inventory is unavailable")
    if len(matches) > 1:
        raise ValueError("multiple containers mount the arm output")
    if matches:
        cid = matches[0]
        if not _observed_dead(root, cid):
            raise ValueError("arm container is present")
        return cid, None, False, {"store_arm_container": cid}
    return None, None, True, {"store_arm_absence":
                              "no-container-mounts-arm-output"}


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
    from .px_retention import _observed_dead, arm_output_dir, arm_store_containers
    from benchmarks.migrate_scratch_archives import _active_fds

    root = supervisor.root
    attempt = prior.get("attempt")
    if (request.key != request_key(arm) or prior.get("outcome") != "failure"
            or prior.get("failure_reason") not in sched.INFRASTRUCTURE_FAILURE_REASONS
            or type(attempt) is not int or not 1 <= attempt < sched.MAX_ATTEMPT
            or (attempt >= sched.MAX_INFRA_ATTEMPTS
                and authz.verify_for_attempt(root, arm, attempt + 1) is None)):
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
            cid, legacy_lease, store_absence, proof = _preservation_identity(
                root, arm, prior, request)

            def container_absent():
                if store_absence:
                    return arm_store_containers(root, arm) == []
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
                # Nothing to preserve: the closed attempt wrote neither its
                # canonical output nor an archive. Exact-CID closure above is
                # the safety proof, and _preserve_attempt is then a no-op.
                if output.exists() or archive.exists():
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
            if marker.is_symlink():
                return False
            marker_exact = False
            if marker.exists():
                try:
                    current = retention._read(marker)
                except ValueError:
                    # An interrupted pre-atomic write can leave an unreadable
                    # marker that would otherwise wedge this arm forever.
                    # Replace it only under this exact arm lock when the
                    # preservation step is provably a no-op or a plain move:
                    # an existing archive beside a non-empty canonical output
                    # is the one ambiguous shape and stays refused. A readable
                    # conflicting audit remains a refusal.
                    if (archive.exists() and output.is_dir()
                            and any(output.iterdir())):
                        return False
                    marker.unlink()
                else:
                    if current != audit:
                        # A marker bound to another receipt is the audit of a
                        # superseded attempt (e.g. an assembler's earlier image
                        # that wrote the same attempt number). Set it aside,
                        # never delete it, only where no byte can be mislabelled:
                        # the output is empty and no archive exists, or this
                        # attempt's archive carries a seal that binds the
                        # current receipt, so any output left beside it is a
                        # later receipt-less dispatch that the quarantine below
                        # keeps byte for byte. Anything else stays refused.
                        old_sha = (current.get("receipt_sha256")
                                   if isinstance(current, dict) else None)
                        if (not isinstance(current, dict)
                                or current.get("receipt_id") != audit["receipt_id"]
                                or current.get("attempt") != attempt
                                or not isinstance(old_sha, str)
                                or not sched.SHA256.fullmatch(old_sha)
                                or old_sha == audit["receipt_sha256"]):
                            return False
                        output_empty = not output.exists() or (
                            output.is_dir() and not any(output.iterdir()))
                        bound = _archive_binds_receipt(root, arm, prior, archive)
                        if not ((output_empty and not archive.exists()) or bound):
                            return False
                        if not unchanged() or not container_absent():
                            return False
                        aside = audit_dir/"superseded"
                        aside.mkdir(exist_ok=True)
                        if aside.is_symlink() or aside.resolve()!=aside:
                            return False
                        target = aside/(marker.stem+"."+old_sha+".json")
                        if target.exists() or target.is_symlink():
                            # Only an interrupted earlier move of this very
                            # marker may have left a copy: finish that move.
                            # Any other copy is never overwritten.
                            if (target.is_symlink()
                                    or target.read_bytes() != marker.read_bytes()):
                                return False
                        else:
                            os.link(marker, target)
                            _fsync_dir(aside)
                        marker.unlink()
                        _fsync_dir(audit_dir)
                        marker_exact = bound
                    else:
                        marker_exact = True
            if not marker.exists():
                resource_pool._create(marker,audit)
            if not unchanged() or not container_absent():
                return False
            if (marker_exact and archive.is_dir() and output.is_dir()
                    and any(output.iterdir())):
                # The audited attempt is already archived. The remaining
                # output is a later, receipt-less dispatch; preserve it
                # separately instead of refusing this arm forever.
                return _quarantine_unrecorded_attempt(
                    root, arm, attempt, audit, archive, output)
            supervisor._preserve_attempt(arm,attempt)
            return True
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,AttributeError,
            GuardExceeded):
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
                # A retry may have published its attempt receipt and then lost
                # the canonical write. Finish that publication before deciding
                # to run the same retry again.
                adopted = sched.recover_preserved_failure(root, arm, prior)
                if adopted is not None:
                    prior = adopted
                else:
                    adopted = sched.recover_preserved_success(root, arm, prior)
                    if adopted is not None:
                        # The receipt is canonical now, but the interrupted
                        # writer never ran the ordinary posthoc diagnostics
                        # and retention; complete them before reporting the
                        # arm finished.
                        case = supervisor.source.case(arm["cohort"], arm["alias"])
                        supervisor._posthoc(arm, case, adopted)
                        return "finished"
                if (sched._receipt_accepted(prior)
                        and not sched._authorized_retry_available(root,arm,prior)):
                    return "already"
                if (not sched._receipt_accepted(prior)
                        and not sched._authorized_retry_available(root,arm,prior)
                        and not sched._ordinary_retry_pending(prior)
                        and not sched.preserved_success_pending(root,arm,prior)):
                    # A harness fault before the procedure bound with no next
                    # grant is waiting, not finished. Never dispatch or
                    # complete it silently.
                    raise Deferred("retry_grant_missing")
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
    safety_gates = []
    deferred_reasons = {}

    def finish(result):
        """Publish this cycle's bounded status before returning it.

        The document is advisory: a failed write must not change the cycle's
        outcome, and receipts remain the authority for every later decision.
        Only arms still deferred in this result keep a reason; a retry that
        completed after its cooldown is not a backlog entry.
        """
        supervisor_status.publish(
            root, result, mode="parallel", now=int(time.time()),
            deferred_reasons=supervisor_status.live_reasons(result, deferred_reasons),
            safety_gates=safety_gates)
        return result

    budget, _digest = resource_pool.read_budget(root)
    from .exploratory_runtime.pilot import RAM_LIMIT
    if budget.arm_memory_bytes != RAM_LIMIT:
        raise ValueError("parallel budget differs from fixed PX container memory")
    if not budget.background_slots:
        raise ValueError("parallel budget has no background slots")
    coordinator = root / ".px-parallel-coordinator.lock"
    with resource_pool.locked(coordinator, blocking=False):
        if maintenance_requested(supervisor):
            return finish({"status": "stopped", "completed": [], "deferred": []})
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
                    if isinstance(row, dict):
                        safety_gates.append({"gate": "startup_recovery", **row})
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
        if plan.get("retry_recovered"):
            logging.warning("PX preserved retry receipts completed: %s",
                            [(x["receipt_id"], x["attempt"])
                             for x in plan["retry_recovered"]])
        runnable = {t for t in plan["tools"]
                    if sup.verify_handoff(root, supervisor.registry, t)}
        if supervisor.remap_runner is not None and supervisor.remap_runner.ready():
            runnable.add(sched.REMAP_TOOL_ID)
        if not runnable:
            raise sup.HandoffRequired("no verified image-agent handoff")
        if fingerprint != sup.eligibility_fingerprint(root, supervisor.registry):
            return finish({"status": "replan", "completed": [], "deferred": []})
        pending = {request_key(a): a for a in sched.resume(plan, root)
                   if a["tool_id"] in runnable}
        if not pending:
            return finish({"status": "idle", "completed": [], "deferred": [],
                           "blocked": plan.get("blocked", [])})
        profile = ResourceProfile(budget.threads, budget.arm_memory_bytes, True)
        completed, deferred = [], set()
        # Retry keys stay unavailable until their cooldown of peer completions
        # expires; the last step doubles on each repeated deferral.
        retry_cooldown, retry_backoff = {}, {}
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
                advances = 0
                for req, kind, value in results:
                    if kind == "error":
                        arm = pending.get(req.key)
                        try:
                            receipt = (sched.verify_receipt(root, arm)
                                       if arm is not None else None)
                        except (OSError, ValueError, RuntimeError,
                                KeyError, TypeError):
                            receipt = None
                        if (receipt is not None
                                and sched._receipt_accepted(receipt)):
                            # A terminal receipt is the authority for
                            # completion. Diagnostics or retention after its
                            # publication may fail without invalidating the
                            # arm or starving unrelated pending peers; keep
                            # the raw error in the log for maintenance.
                            logging.warning(
                                "parallel PX arm completed with post-publication "
                                "error: %s: %r", req.key, value)
                            pending.pop(req.key, None)
                            completed.append(sched.receipt_id(arm))
                            progressed = True
                        else:
                            logging.error(
                                "parallel PX arm failed outside terminal contract: %s: %r",
                                req.key, value)
                            draining, status = True, "error"
                    elif kind == "deferred":
                        deferred.add(req.key)
                        deferred_reasons[req.key] = value
                        if value == RETRY_PRESERVATION_DEFERRED:
                            # Reconsider after a bounded number of peer
                            # completions: an unrelated terminal receipt proves
                            # neither this arm's history nor an idle boundary,
                            # but permanent exclusion would starve the retry.
                            step = retry_reconsider_step(
                                retry_backoff.get(req.key, 0))
                            retry_backoff[req.key] = step
                            retry_cooldown[req.key] = step
                        logging.info("parallel PX deferred %s: %s", req.key, value)
                    elif value == "retry":
                        # The worker has released its arm lock. Attempt to
                        # retire the failed working tree before a retry moves it.
                        retire_superseded_after_completion(supervisor, pending[req.key])
                        deferred.add(req.key)
                        deferred_reasons[req.key] = "retry"
                        retry_cooldown[req.key] = retry_reconsider_step(
                            retry_backoff.get(req.key, 0))
                        retry_backoff[req.key] = retry_cooldown[req.key]
                        progressed = True
                    else:
                        arm = pending.pop(req.key)
                        retry_backoff.pop(req.key, None)
                        if value == "finished":
                            completed.append(sched.receipt_id(arm))
                            retire_superseded_after_completion(supervisor, arm)
                        progressed = True
                        advances += 1
                if progressed:
                    # Age the bounded retry cooldowns by the peer completions
                    # in this batch; expired keys become dispatchable again.
                    for key in list(retry_cooldown):
                        retry_cooldown[key] -= advances
                        if retry_cooldown[key] <= 0:
                            del retry_cooldown[key]
                    deferred = set(retry_cooldown)
                    sched.write_checkpoint(root, plan, completed)
        return finish({"status": status, "completed": completed,
                       "deferred": sorted(deferred), "remaining": len(pending),
                       "blocked": plan.get("blocked", [])})
