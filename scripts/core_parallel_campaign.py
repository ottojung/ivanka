#!/usr/bin/env python3
"""Run an operator-approved core campaign via independent shared-pool grants.

Each exact candidate/case gets its own manifest, grant, evidence directory
and controller lease. There is no global STOP or exclusive worker wait.
This launcher is deliberately separate from scientific scoring/readback.
"""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack, contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402
from benchmarks.expanded import p1_sanctioned_retry as retry  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402
from benchmarks.fail_closed_guard import terminal as stop_terminal  # noqa: E402
from benchmarks.fail_closed_guard.errors import GuardExceeded as _GuardExceeded  # noqa: E402
from benchmarks.assembler_bench import build_drain_claim  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validated_cases(text):
    cases = text.split(",")
    if (not cases or len(set(cases)) != len(cases)
            or any(not re.fullmatch(r"[a-zA-Z0-9_-]+", case) for case in cases)):
        raise ValueError("explicit unique safe case IDs required")
    return cases


def check_manifest(path, *, case, image, commit, owner, contract, grant, calibration_sha=None, rival=None):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError("missing prepared manifest")
    doc = json.loads(p.read_bytes())
    if (doc.get("candidate_source_commit") != commit
            or doc.get("candidate_image") != image
            or doc.get("candidate_image_contract", {}).get("image_digest") != image
            or doc.get("explicit_case_list") != [case]
            or doc.get("owner") != owner
            or doc.get("parallel_contract") != contract
            or doc.get("paths", {}).get("slot_auth") != str(grant)
            or doc.get("spawned") is not False
            or doc.get("truth_used_at_assembly_time") is not False
            or doc.get("calibration", {}).get("plan_sha256") != calibration_sha
            or doc.get("calibration_rival") != rival):
        raise ValueError("prepared core manifest differs from exact request")
    return doc


class PriorCalibrationGrant(ValueError):
    """This exact case/rival identity already has issuance evidence."""


def historical_grants(grant_dir):
    """Read and validate the immutable single-slot issuance ledger."""
    if not grant_dir.is_dir() or grant_dir.is_symlink():
        raise ValueError("unsafe historical parallel grant directory")
    for path in sorted(grant_dir.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("unsafe historical parallel grant")
        raw = path.read_bytes()
        previous = json.loads(raw)
        if (not isinstance(previous, dict)
                or previous.get("schema") != "ivanka.p1.operator-slot.v1"
                or not isinstance(previous.get("slot"), str)
                or hashlib.sha256(previous["slot"].encode()).hexdigest()+".json" != path.name
                or any(not isinstance(previous.get(key), str)
                       or not re.fullmatch(pattern, previous[key])
                       for key, pattern in (("cases_sha256", r"[0-9a-f]{64}"),
                                            ("image", r"[0-9a-f]{64}"),
                                            ("source_commit", r"[0-9a-f]{40}")))):
            raise ValueError("invalid historical parallel grant")
        rival = previous.get("calibration_rival")
        if rival is not None and (not isinstance(rival, dict)
                or not isinstance(rival.get("tool"), str)):
            raise ValueError("invalid historical calibration rival")
        yield path.stem, hashlib.sha256(raw).hexdigest(), previous


def matching_frozen_grants(records, bindings):
    """Match issuance, not execution, using the existing conservative rule."""
    target = bindings["calibration_rival"]["tool"]
    for identity, pin, previous in records:
        rival = previous.get("calibration_rival")
        if previous["cases_sha256"] == bindings["cases_sha256"] and (
                (rival is not None and rival["tool"] == target)
                or previous["image"] == bindings["image"]
                or previous["source_commit"] == bindings["source_commit"]):
            yield identity, pin


def require_new_frozen_rival(grant_dir, bindings, *, sanctioned_retry=None):
    """Refuse another grant for a previously issued named case/rival.

    Caller holds the global slot lock. A different plan, owner, expiry or
    evidence directory cannot make the same named calibration case novel.
    A missing rival label with the same frozen source/image is ambiguous.
    No historic grant is deleted, retired or declared a scientific result.
    An explicit authorization is honored only for the exact prior grant set it
    pins: one grant for an interrupted attempt, or every matching grant for a
    published success whose evidence was purged. Any further matching grant
    is a retry already taken and stays refused.
    """
    records = list(historical_grants(grant_dir))
    by_id = {identity: previous for identity, _pin, previous in records}
    matches = [(identity, pin, by_id[identity])
               for identity, pin in matching_frozen_grants(records, bindings)]
    if not matches:
        if sanctioned_retry is not None:
            raise ValueError("sanctioned retry authorization has no prior grant")
        return None
    accepts = getattr(sanctioned_retry, "accepts", None)
    if sanctioned_retry is None or not (accepts(matches) if accepts is not None
                                        else len(matches) == 1):
        raise PriorCalibrationGrant("prior frozen-rival calibration grant: "+matches[0][0])
    verify_matches = getattr(sanctioned_retry, "verify_matches", None)
    if verify_matches is not None:
        return verify_matches(matches, bindings)
    return sanctioned_retry.verify(matches[0], bindings)


def grant_ledger(grant_dir, bindings):
    """The issued grants that match this case and rival: all the proof depends on.

    Grants for other cases or rivals are issued all the time by other launchers
    (the candidate campaign among them); they cannot change this arm's proof.
    """
    return sorted(matching_frozen_grants(list(historical_grants(grant_dir)), bindings))


def early_rival_proof(grant_dir, bindings, sanctioned_retry):
    """Verify a sanctioned retry before taking the global slot lock.

    The verification reads every publication readback, which can take an hour
    on a busy storage disk; under the lock it would stall every other launcher.
    Returns the ledger it saw and the proof, or None when there is nothing to
    reuse (no authorization, or any refusal, which is then raised under the lock).
    """
    if sanctioned_retry is None:
        return None
    try:
        ledger = grant_ledger(grant_dir, bindings)
        return ledger, require_new_frozen_rival(grant_dir, bindings,
                                                sanctioned_retry=sanctioned_retry)
    except Exception:
        return None


def locked_rival_proof(grant_dir, bindings, sanctioned_retry, early):
    """Under the lock: reuse the early proof only if no grant for this case and
    rival was issued since and its authorization has not expired; otherwise
    verify again here."""
    if early is not None:
        ledger, proof = early
        now = getattr(sanctioned_retry, "now", time.time)()
        expires = proof.get("expires_utc") if isinstance(proof, dict) else None
        if (ledger == grant_ledger(grant_dir, bindings) and isinstance(expires, (int, float))
                and not isinstance(expires, bool) and now <= expires):
            return proof
    return require_new_frozen_rival(grant_dir, bindings, sanctioned_retry=sanctioned_retry)


def issue_grant(doc, *, slot, case, out, expires, require_novel=False, auth_root=None,
                sanctioned_retry=None):
    grant = runner.parallel_slot_path(slot, auth_root=auth_root)
    grant.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # The checked manifest refers to a separate preparation directory.
    # Bind the exact fresh execution root, not the check directory.
    case_sha = hashlib.sha256(json.dumps([case], sort_keys=True).encode()).hexdigest()
    bindings = runner.slot_bindings(doc, case_sha)
    bindings["evidence_root"] = str(Path(out).resolve())
    bindings["image"] = doc["candidate_image_contract"]["image_digest"]
    record = dict(schema="ivanka.p1.operator-slot.v1", slot=slot,
                  expires_utc=expires, **bindings)
    # Serialize the read-before-create operation with other current launchers
    # and with slot consumption. Older unupgraded launchers are not made
    # transactional by this change.
    if require_novel:
        from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS
        if (bindings.get("calibration_rival", {}).get("tool") not in ORIGINAL_RIVALS
                or not bindings.get("calibration_plan_sha256")):
            raise ValueError("novelty check requires frozen original-rival calibration")
    early = early_rival_proof(grant.parent, bindings, sanctioned_retry) if require_novel else None
    with resource_pool.locked(grant.parent.parent / runner.SLOT_AUTH_LOCK.name):
        if require_novel:
            proof = locked_rival_proof(grant.parent, bindings, sanctioned_retry, early)
            if proof is not None:
                record["sanctioned_retry"] = proof
        resource_pool._create(grant, record)
        runner.verify_operator_slot(slot, path=grant, **bindings)
    return grant


def terminal_summary_valid(result, case):
    """A terminal filename alone does not prove a completed controller write."""
    try:
        summary_path = result / "summary.json"
        prepared_path = result / "prepared_manifest.json"
        ledger_path = result / "results.jsonl"
        if any(p.is_symlink() or not p.is_file()
               for p in (summary_path, prepared_path, ledger_path)):
            return False
        summary = json.loads(summary_path.read_bytes())
        ledger = [json.loads(line) for line in ledger_path.read_text().splitlines() if line.strip()]
        return (summary.get("schema") == runner.SCHEMA
                and summary.get("prepared_manifest_sha256") == sha(prepared_path)
                and summary.get("spawned") is True
                and summary.get("cases_selected") == [case]
                and summary.get("cases_completed") == [case]
                and len(ledger) == 1 and ledger[0]["case_id"] == case)
    except (OSError, ValueError, KeyError, TypeError):
        return False


# These errors are invariant across the cases of one pinned campaign.
# This classification controls submission only; it is not measurement evidence.
GLOBAL_PREFLIGHT_ERRORS = (
    "copy-overlay admission pin mismatch:",
    "reviewed guard pin mismatch:",
    "exact frozen comparator image absent from shared store",
    "exact PX local image absent from shared store",
    "portable artifact plan pin mismatch:",
    "portable postbuild receipt pin mismatch:",
)


def global_preflight_refusal(log):
    """Extract only recognized campaign-wide failures, never input errors."""
    with Path(log).open("rb") as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell() - 16384))
        for line in reversed(stream.read().decode("utf-8", "replace").splitlines()):
            marker = ": error: gate failed closed: "
            if marker in line:
                reason = line.split(marker, 1)[1]
                return next((prefix for prefix in GLOBAL_PREFLIGHT_ERRORS
                             if reason == prefix or (prefix.endswith(":")
                                                     and reason.startswith(prefix))), None)
    return None


WATCHDOG_PREFLIGHT_REASONS = frozenset((
    "watchdog_failed", "watchdog_unavailable", "watchdog_unbound",
))


def preflight_hint(log):
    """Label an already-refused per-case preflight with its actionable cause.

    The row stays ``preflight_refused`` (never global), preserving the
    separate exact watchdog no-dispatch proof and admission semantics.
    Known watchdog failures additionally stop new submissions in this
    producer; already-dispatched peers finish. Two other causes observed on
    marceline-dev for fresh P1 s011 (2026-12-06): a stale wrapper RT
    (``profile-live`` absent) surfacing as ``ModuleNotFoundError`` before
    argparse runs, and a torn watchdog journal surfacing as
    ``copy_overlay journal unavailable: journal_unreadable``.
    """
    with Path(log).open("rb") as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell() - 16384))
        tail = stream.read().decode("utf-8", "replace")
    lines = tail.splitlines()
    marker = ": error: gate failed closed: live watchdog readiness failed: "
    if lines and marker in lines[-1]:
        reason = lines[-1].split(marker, 1)[1]
        if reason in WATCHDOG_PREFLIGHT_REASONS:
            return reason
    for line in lines:
        if "ModuleNotFoundError" in line:
            return "runner_runtime_unavailable: " + line.strip()[-300:]
    for line in reversed(tail.splitlines()):
        if "copy_overlay journal unavailable: journal_unreadable" in line:
            return "journal_unreadable"
    return None


def run_one(a, case, contract, *, attempt=0):
    home = a.out / case
    if attempt:
        home = home / f"retry-{attempt:04d}"
    home.mkdir(mode=0o700)
    slot = a.owner + "-" + case + "-" + secrets.token_hex(8)
    owner = a.owner + "-" + case
    grant = runner.parallel_slot_path(slot)
    if sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256:
        raise ValueError("pinned campaign launcher/receipt drift")
    base = [a.python, str(a.runner), "--image", a.image, "--commit", a.commit,
            "--owner", owner, "--cases", case, "--parallel-priority", str(a.priority),
            "--watchdog-path", str(a.lease_root / ".watchdog-alive.json"),
            "--storage-conf", str(a.lease_root / "storage.conf"),
            "--lock", str(a.lease_root / ".global-worker.lock"),
            "--lease-root", str(a.lease_root), "--stop", runner.DEFAULT_STOP,
            "--slot", slot]
    rival = None
    if a.calibration_rival is not None:
        rival = {"tool": a.calibration_rival, "attestation_sha256": a.receipt_sha256}
        base += ["--calibration-rival", a.calibration_rival,
                 "--frozen-rival-attestation", str(a.receipt),
                 "--frozen-rival-attestation-sha256", a.receipt_sha256]
    elif getattr(a, "retained_image", False):
        base += ["--retained-image-evidence", str(a.receipt),
                 "--retained-image-evidence-sha256", a.receipt_sha256]
    else:
        base += ["--portable-postbuild-receipt", str(a.receipt),
                 "--portable-postbuild-receipt-sha256", a.receipt_sha256]
    if a.calibration_plan is not None:
        if sha(a.calibration_plan) != a.calibration_plan_sha256:
            raise ValueError("pinned calibration plan drift")
        base += ["--calibration-plan", str(a.calibration_plan),
                 "--calibration-plan-sha256", a.calibration_plan_sha256]
    if getattr(a, "physical_cohort", None) is not None:
        if sha(a.physical_cohort) != a.physical_cohort_sha256:
            raise ValueError("pinned hidden physical cohort drift")
        base += ["--physical-cohort", str(a.physical_cohort),
                 "--physical-cohort-sha256", a.physical_cohort_sha256]
    check = home / "check"
    result = home / "result"
    with (home / "controller.log").open("x") as log:
        # A dead earlier arm's claim must not make the watchdog refuse this
        # one; clear provably dead claims before the preflight observes them.
        recover_dead_claims(a.lease_root, log)
        preflight = subprocess.run(base + ["--check", "--out", str(check)],
                                   stdout=log, stderr=subprocess.STDOUT)
        if preflight.returncode:
            reason = global_preflight_refusal(home / "controller.log")
            row = {"case": case, "status": ("global_preflight_refused" if reason
                                             else "preflight_refused"),
                   "returncode": preflight.returncode}
            if reason:
                row["global_preflight_reason"] = reason
            else:
                hint = preflight_hint(home / "controller.log")
                if hint:
                    row["preflight_reason"] = hint
            return row
        doc = check_manifest(check / "prepared_manifest.json", case=case,
                             image=a.image, commit=a.commit, owner=owner,
                             contract=contract, grant=grant,
                             calibration_sha=a.calibration_plan_sha256, rival=rival)
        if not a.armed:
            return {"case": case, "status": "prepared"}
        reason = retained_watchdog_refusal(a.lease_root)
        if reason is not None:
            return {"case": case, "status": "global_preflight_refused",
                    "returncode": 2, "global_preflight_reason": reason}
        drain = lambda: (a.out / "DRAIN").exists() or (a.out / "DRAIN").is_symlink()
        # Retire a finished or expired terminal STOP reservation before the
        # existing boundary/hold checks observe it (never raises).
        retire_finished_stop(a.lease_root, log)
        if getattr(a, "register_calibration_version", False):
            # A known-full shared pool must not consume a permanent
            # single-issuance grant. This hint is not a reservation; the
            # armed runner still makes the authoritative admission decision.
            # The cooperative hold only stops other producers running this
            # launcher from taking the same free slot before our child's
            # admission (a grant spent on a lost race is never reissued).
            total = getattr(a, "pregrant_wait_seconds", 0)
            began = time.monotonic()
            while True:
                left = total - (time.monotonic() - began) if total else 0
                if total and left <= 0:
                    return {"case": case, "status": "pregrant_capacity_deferred", "returncode": 2}
                reason = wait_pregrant_capacity(a.lease_root, left, drain=drain)
                if reason:
                    return {"case": case, "status": reason, "returncode": 2}
                hold = take_hold(a.lease_root, owner)
                if hold is not None:
                    break
                if not total:
                    return {"case": case, "status": "pregrant_capacity_deferred",
                            "returncode": 2, "pregrant_reason": HOLD_REASON}
                time.sleep(1)
        else:
            if getattr(a, "retained_image", False) or getattr(a, "register_core_version", False):
                # Ordinary registered campaigns can observe the same existing
                # shared boundary before issuing a grant. This is not a new
                # admission rule or a reservation; the armed runner still
                # handles races and independently decides admission.
                marker = shared_boundary_marker(a.lease_root)
                if marker is not None:
                    return {"case": case, "status": "pregrant_capacity_deferred",
                            "returncode": 2, "pregrant_reason": marker}
            # Yield to a cooperating producer's hold instead of racing it.
            hold = take_hold(a.lease_root, owner)
            if hold is None:
                return {"case": case, "status": "pregrant_capacity_deferred",
                        "returncode": 2, "pregrant_reason": HOLD_REASON}
        try:
            if (sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256
                    or (a.calibration_plan is not None
                        and sha(a.calibration_plan) != a.calibration_plan_sha256)):
                raise ValueError("pinned campaign launcher/receipt/plan drift")
            try:
                issue_grant(doc, slot=slot, case=case, out=result,
                            expires=int(time.time()) + 3600,
                            require_novel=getattr(a, "register_calibration_version", False),
                            sanctioned_retry=getattr(a, "sanctioned_retry", None))
            except PriorCalibrationGrant as exc:
                return {"case": case, "status": "prior_calibration_grant",
                        "returncode": 2, "reason": str(exc)}
            requested = time.time()
            request = {"schema": "ivanka.core.parallel-request.v1", "case": case,
                       "owner": owner, "requested_utc": requested,
                       "prepared_manifest_sha256": sha(check / "prepared_manifest.json"),
                       "parallel_contract": contract}
            resource_pool._create(home / "request.json", request)
            child = subprocess.run(base + ["--armed", "--out", str(result)],
                                   stdout=log, stderr=subprocess.STDOUT)
        finally:
            drop_hold(hold)
    # A child exit without a complete terminal summary is an infrastructure
    # interruption, not a scientific outcome. Do not feed more queued work
    # into an unavailable evidence writer. Existing in-flight arms finish.
    terminal = terminal_summary_valid(result, case)
    return {"case": case, "status": ("controller_terminal" if terminal
                                      else "controller_unsealed"),
            "returncode": child.returncode if terminal else 1, "child_returncode": child.returncode,
            "requested_utc": requested,
            "terminal_utc": time.time(), "evidence_root": str(result)}


def capability_refusal_detail(root):
    """Name the exact source modules an otherwise-opaque capability refusal saw.

    Read-only diagnostics for an already-decided refusal; this returns no
    authority and never substitutes for ``require_live_capability``. The
    deployed observer advertises the exact bytes it runs, so a mixed-version
    observer/controller is otherwise reported only as
    ``parallel_spawn_authority_unavailable``. Naming the differing modules
    makes the stall observable without weakening the exact-source binding.
    """
    from benchmarks.fail_closed_guard import parallel_spawn_permit
    path = parallel_spawn_permit.capability_path(root)
    try:
        if path.is_symlink() or not path.is_file():
            return None
        row = json.loads(path.read_bytes())
        if not isinstance(row, dict):
            return None
        sources = row.get("sources")
        if not isinstance(sources, dict):
            return None
        local = parallel_spawn_permit._source_identity()
        differing = []
        for name in sorted(set(local) | set(sources)):
            observed, expected = sources.get(name), local.get(name)
            if observed == expected:
                continue
            differing.append(
                f"{name} (observer {str(observed)[:16]} != controller {str(expected)[:16]})")
    except (OSError, ValueError):
        return None
    if not differing:
        return None
    return "watchdog_source_mismatch: " + ", ".join(differing)


def retained_watchdog_refusal(root):
    """Report the current guard's readiness before issuing any parallel slot.

    This is advisory. The armed guard still rechecks the exact observer
    at admission and immediately before spawn.
    """
    from benchmarks.fail_closed_guard import parallel_spawn_permit, proc
    from benchmarks.fail_closed_guard.errors import GuardExceeded
    try:
        parallel_spawn_permit.require_live_capability(
            root, snapshot=proc.snapshot,
            controller_pid_ns=Path("/proc/self/ns/pid").stat().st_ino)
    except GuardExceeded as exc:
        return capability_refusal_detail(root) or exc.reason
    except (OSError, ValueError):
        return "parallel_spawn_authority_unavailable"
    return None


# The ordinary dead-claim sweep holds the pool lock and lists containers, so
# the polling loops run it at most this often; run_one runs it every time.
DEAD_CLAIM_SWEEP_SECONDS = 60
_last_dead_claim_sweep = [None]


def recover_dead_claims(root, log=None, *, force=True, sweep=None,
                        monotonic=time.monotonic):
    """Run the ordinary exact dead-claim sweep before a run (never raises).

    A controller that dies before its arm finishes (killed campaign, host
    restart, startup abort) leaves a parallel claim and lease behind, and the
    watchdog then refuses every new arm. The separate recovery monitor service
    is not always running, so every campaign runs the same reviewed sweep
    itself. The sweep touches only claims whose recorded controller identity
    is absent, repeats every absence proof, and archives; anything ambiguous
    is left in place and only logged. Operator-only cases stay operator-only.
    """
    now = monotonic()
    last = _last_dead_claim_sweep[0]
    if not force and last is not None and now - last < DEAD_CLAIM_SWEEP_SECONDS:
        return []
    _last_dead_claim_sweep[0] = now
    try:
        from benchmarks.fail_closed_guard import parallel_recovery, store
        root = Path(root)
        conf = root / "storage.conf"
        if sweep is None:
            from benchmarks.fail_closed_guard import parallel_recovery_sweep
            sweep = parallel_recovery_sweep.sweep
        rows = sweep(root, graphroot=store._configured_graphroot(conf),
                     storage_sha=parallel_recovery.digest(conf))
    except (_GuardExceeded, OSError, ValueError, TypeError, KeyError) as exc:
        rows = [{"state": "refused",
                 "reason": getattr(exc, "reason", type(exc).__name__)}]
    done = [row for row in rows if row.get("state") != "refused"]
    rows_to_log = rows if log is not None else done
    if rows_to_log:
        try:
            (log or sys.stderr).write("DEAD_CLAIM_SWEEP " + json.dumps(
                rows_to_log, sort_keys=True, default=str) + "\n")
            (log or sys.stderr).flush()
        except (OSError, ValueError):
            pass
    return rows


def retire_finished_stop(root, log=None):
    """Run the one shared terminal STOP consumer before any grant.

    ``terminal.consume_all`` retires only a STOP whose current reservation is
    finished or has expired, under the existing non-blocking worker lock and
    with no active lease; anything ambiguous stays and is merely logged. This
    makes sure a consumer always runs before measurements even when the PX
    supervisor is down. It never raises: a refusal must not crash or block the
    campaign, whose existing boundary checks still run next.
    """
    try:
        rows = stop_terminal.consume_all(Path(root))
    except (_GuardExceeded, OSError, ValueError, TypeError) as exc:
        rows = [{"status": "refused",
                 "reason": getattr(exc, "reason", type(exc).__name__)}]
    if log is None:
        # Polling callers: report only real retirements and refusals, not the
        # normal "still deferred" answer repeated every second.
        rows_to_log = [row for row in rows if row.get("status") != "deferred"]
        log = sys.stderr
    else:
        rows_to_log = rows
    if rows_to_log:
        try:
            log.write("PREGRANT_STOP_CONSUME " + json.dumps(
                rows_to_log, sort_keys=True, default=str) + "\n")
            log.flush()
        except (OSError, ValueError):
            pass
    return rows


def shared_boundary_marker(root):
    """Observe existing shared admission boundary markers; never modify them."""
    root = Path(root)
    return next((name for name in ("STOP", "P1_BOUNDARY_CLAIM")
                 if (root / name).exists() or (root / name).is_symlink()), None)


HOLDS = ".pregrant-holds"
HOLD_LOCK = ".pregrant-holds.lock"
HOLD_TTL = 900
HOLD_REASON = "cooperative_capacity_hold"


def _process_start(pid):
    """Kernel start time of a live process, or None (identity, not liveness alone)."""
    try:
        stat = Path(f"/proc/{int(pid)}/stat").read_text()
    except (OSError, ValueError, TypeError):
        return None
    return stat.rsplit(")", 1)[1].split()[19]


def live_holds(root, owners, *, now=None):
    """Count cooperative pregrant holds not yet matched by an admitted claim.

    A hold is advisory bookkeeping between a producer's capacity hint and its
    child's real admission, so that two cooperating producers do not both
    see the same free core slot. A dead, reused or expired holder counts for
    nothing; the authoritative guard still decides every admission.
    """
    path = Path(root) / HOLDS
    if path.is_symlink() or not path.is_dir():
        return 0
    now = time.time() if now is None else now
    count = 0
    for item in path.iterdir():
        try:
            row = json.loads(item.read_bytes())
            owner, pid, start, created = row["owner"], row["pid"], row["start"], row["created"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not isinstance(owner, str) or not owner or not 0 <= now - created <= HOLD_TTL:
            continue
        if _process_start(pid) != start:
            continue
        if any(o.startswith(owner) for o in owners):
            continue
        count += 1
    return count


def capacity_hint(root):
    """Advisory only: the real guard still proves every peer and reserves capacity."""
    root = Path(root)
    if shared_boundary_marker(root) is not None:
        return False
    budget, _ = resource_pool.read_budget(root)
    claims = resource_pool._directory(root)
    count = 0
    owners = []
    for path in claims.iterdir():
        try:
            row = json.loads(path.read_bytes())
        except FileNotFoundError:
            continue
        if row["request"]["priority"] in (0, 1, 2):
            count += 1
            owners.append(str(row.get("lease_owner", "")))
    return count + live_holds(root, owners) < budget.core_slots


def take_hold(root, owner, *, hint=None):
    """Atomically check the hint and publish this producer's pregrant hold.

    Returns the hold path, or None when cooperating producers already fill
    the core budget. The caller removes the hold once its child has exited.
    """
    root = Path(root)
    holds = root / HOLDS
    if holds.is_symlink():
        return None
    holds.mkdir(mode=0o700, exist_ok=True)
    hint = capacity_hint if hint is None else hint
    with resource_pool.locked(root / HOLD_LOCK):
        if not hint(root):
            return None
        path = holds / (owner + "-" + secrets.token_hex(8) + ".json")
        start = _process_start(os.getpid())
        path.write_text(json.dumps({"owner": owner, "pid": os.getpid(),
                                    "start": start, "created": time.time()}))
        return path


def drop_hold(path):
    if path is not None:
        try:
            Path(path).unlink()
        except FileNotFoundError:
            pass


def wait_pregrant_capacity(root, seconds, *, hint=capacity_hint, drain=lambda: False,
                           sleep=time.sleep, monotonic=time.monotonic):
    """Wait only before issuing a registered frozen-rival grant.

    A zero wait performs one advisory check. No new resource threshold,
    reservation, post-issuance retry or maintenance credit is introduced.
    """
    deadline = monotonic() + seconds
    while True:
        if drain():
            return "not_launched_after_local_drain"
        if seconds and monotonic() >= deadline:
            return "pregrant_capacity_deferred"
        retire_finished_stop(root)
        recover_dead_claims(root, force=False)
        if hint(root):
            if drain():
                return "not_launched_after_local_drain"
            if seconds and monotonic() >= deadline:
                return "pregrant_capacity_deferred"
            return None
        remaining = deadline - monotonic()
        if remaining <= 0:
            return "pregrant_capacity_deferred"
        sleep(min(1, remaining))


def verified_capacity_refusal(a, case, row):
    """Only a proven no-spawn capacity refusal can be retried automatically."""
    # The runner exits via parser.error before writing a completed summary.
    # A completed measurement is never an admission refusal, even with rc=2.
    if row.get("status") != "controller_unsealed" or row.get("child_returncode") != 2:
        return None
    from benchmarks.expanded.calibration_execution import load_plan
    from benchmarks.expanded.p1_synthetic_readback import prelaunch_refusal, validate_batch
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    result = Path(row["evidence_root"])
    if (result / "summary.json").exists() or (result / "summary.json").is_symlink():
        return None
    ledger = result / "results.jsonl"
    if ledger.is_symlink() or not ledger.is_file():
        return None
    records = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    if len(records) != 1 or records[0]["case_id"] != case:
        return None
    receipt = records[0]
    if receipt.get("result", {}).get("error") != "parallel_capacity_unavailable":
        return None
    if a.calibration_plan is None:
        if not getattr(a, "original_admission_wait_seconds", 0) or receipt.get("calibration") is not None:
            raise ValueError("noncanonical original-cohort refusal")
        data = Path(DEFAULT_DATA)
        runner.verify_pins(data, runner.DEFAULT_FROZEN, runner.DEFAULT_TIMER)
        known, _, frozen_hash = runner.load_case_hashes(data, runner.DEFAULT_FROZEN)
        if case not in known or validate_batch(result, a.commit, a.image, known, frozen_hash) != records:
            raise ValueError("original-cohort refusal roster differs")
        return prelaunch_refusal(result, receipt, a.commit, a.image, data, known[case])
    plan = load_plan(a.calibration_plan, a.calibration_plan_sha256, Path(DEFAULT_DATA), [case])
    entry = plan["cases"][case]
    binding = {"plan_sha256": a.calibration_plan_sha256, **entry}
    if a.calibration_rival is not None:
        binding["frozen_rival"] = {"tool": a.calibration_rival, "attestation_sha256": a.receipt_sha256}
    if receipt.get("calibration") != binding:
        raise ValueError("refused calibration binding differs")
    return prelaunch_refusal(result, receipt, a.commit, a.image,
                             Path(plan["candidate_root"]), entry["candidate_sha256"])


def verified_retry_no_spawn(a, case, row, root):
    """Prove one unsealed calibration attempt never spawned a container.

    Reuses the ordinary pre-launch refusal verifier, which requires the exact
    pinned case inputs and an empty command with no CID, lease, timing or
    process evidence. An interruption that started a container is not
    accepted here; that shape needs the exact-CID teardown method instead.
    """
    from benchmarks.expanded.calibration_execution import load_plan
    from benchmarks.expanded.p1_synthetic_readback import prelaunch_refusal
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    reason = (row.get("result") or {}).get("error")
    if reason not in retry.INFRASTRUCTURE_INTERRUPTIONS:
        return None
    plan = load_plan(a.calibration_plan, a.calibration_plan_sha256,
                     Path(DEFAULT_DATA), [case])
    entry = plan["cases"][case]
    binding = {"plan_sha256": a.calibration_plan_sha256, **entry}
    if a.calibration_rival is not None:
        binding["frozen_rival"] = {"tool": a.calibration_rival,
                                   "attestation_sha256": a.receipt_sha256}
    if row.get("calibration") != binding:
        raise ValueError("refused calibration binding differs")
    return prelaunch_refusal(Path(root), row, a.commit, a.image,
                             Path(plan["candidate_root"]), entry["candidate_sha256"])


def verified_maintenance(root):
    """Advisory time accounting only; never override real admission."""
    path = Path(root) / build_drain_claim.CLAIM
    if not path.exists() and not path.is_symlink():
        return False
    state = build_drain_claim.observe(root, time.time())
    return (state["status"] == "bounded_drain"
            and state["controller_state"] == "live"
            and not state["stop_present"]
            and state["created"] <= time.time())


def run_calibration_with_retry(a, case, contract, *, worker=run_one, hint=capacity_hint,
                               refusal=verified_capacity_refusal, sleep=time.sleep,
                               monotonic=time.monotonic, maintenance=verified_maintenance,
                               drain=lambda: False):
    """Bound capacity wait separately from a verified live maintenance drain.

    At most MAX_DRAIN seconds can be credited over the entire case, even
    if multiple owners arrive. Unknown, stale or STOP-only barriers receive
    no credit. The real guard still controls every admission.
    """
    deadline = monotonic() + (a.admission_wait_seconds or getattr(a, "original_admission_wait_seconds", 0))
    remaining_credit = build_drain_claim.MAX_DRAIN
    history = []
    attempt = 0

    def stopped(status):
        return {"case": case, "status": status, "returncode": 2,
                "deferred_attempts": history}

    while True:
        while True:
            if drain():
                return stopped("not_launched_after_local_drain")
            if monotonic() >= deadline:
                return stopped("admission_wait_expired")
            # A finished or expired terminal STOP must not hold the wait.
            retire_finished_stop(a.lease_root)
            recover_dead_claims(a.lease_root, force=False)
            if hint(a.lease_root):
                break
            before = monotonic()
            credit = remaining_credit > 0 and maintenance(a.lease_root)
            sleep(1)
            if credit:
                # Credit actual time asleep, but no more than the remaining
                # fixed budget and no more than this single polling interval.
                elapsed = min(1, remaining_credit, max(0, monotonic() - before))
                remaining_credit -= elapsed
                deadline += elapsed
        if drain():
            return stopped("not_launched_after_local_drain")
        if monotonic() >= deadline:
            return stopped("admission_wait_expired")
        row = worker(a, case, contract, attempt=attempt)
        if row.get("returncode") == 0 or not a.armed:
            return {**row, "deferred_attempts": history}
        if (row.get("status") == "pregrant_capacity_deferred"
                and row.get("pregrant_reason") == HOLD_REASON):
            # No grant was issued: a cooperating producer holds the slot.
            attempt += 1
            sleep(1)
            continue
        proof = refusal(a, case, row)
        if not proof:
            return {**row, "deferred_attempts": history}
        history.append(proof)
        if monotonic() >= deadline:
            return {**row, "deferred_attempts": history}
        attempt += 1
        sleep(1)


def run_many(cases, slots, worker, *, stop_on_failure=False, drain=lambda: False):
    """Launch a bounded ordered campaign; retain independent controller errors."""
    def attempt(case):
        try:
            return worker(case)
        except Exception as exc:
            # A controller failure is not a scientific result. Other exact
            # requests can finish naturally; report this case as unresolved.
            # Keep the cause: a bare exception type cannot be traced afterwards.
            row = {"case": case, "status": "controller_error",
                   "error": type(exc).__name__, "message": str(exc)[:500], "returncode": 1}
            if isinstance(exc, OSError):
                row["errno"] = exc.errno
                if exc.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS, errno.EIO):
                    row["status"] = "controller_storage_error"
            return row
    if stop_on_failure and slots == 1:
        stopped = False
        draining = False
        for case in cases:
            draining = draining or drain()
            if stopped or draining:
                yield {"case": case, "status": ("not_launched_after_failure" if stopped
                       else "not_launched_after_local_drain"), "returncode": 2}
                continue
            row = attempt(case)
            yield row
            stopped = row.get("returncode", 0) != 0
        return
    # Submit at most the admitted core-slot count. Executor.map eagerly
    # queues the entire cohort and a real ENOSPC can then cascade into every
    # remaining case. Stop *new* submissions after a verified write failure
    # or an unsealed child exit; never cancel or kill an already running arm.
    cases = list(cases)
    if slots < 1:
        raise ValueError("positive controller slots required")
    with ThreadPoolExecutor(max_workers=slots) as pool:
        next_index = 0
        emit_index = 0
        pending = {}
        ready = {}
        stopped = False
        pregrant_deferred = False
        draining = False

        def refill():
            nonlocal next_index, draining
            while not stopped and not draining and len(pending) < slots and next_index < len(cases):
                draining = drain()
                if draining:
                    break
                future = pool.submit(attempt, cases[next_index])
                pending[future] = next_index
                next_index += 1

        refill()
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                index = pending.pop(future)
                row = future.result()
                ready[index] = row
                if (stop_on_failure and row.get("returncode", 0) != 0
                        or row.get("status") in ("controller_storage_error", "controller_unsealed",
                                                 "global_preflight_refused")
                        or (row.get("status") == "preflight_refused"
                            and row.get("preflight_reason") in WATCHDOG_PREFLIGHT_REASONS)):
                    stopped = True
                if row.get("status") == "pregrant_capacity_deferred":
                    stopped = True
                    pregrant_deferred = True
            refill()
            while emit_index in ready:
                yield ready.pop(emit_index)
                emit_index += 1
        for index in range(next_index, len(cases)):
            reason = ("not_launched_after_failure" if stop_on_failure else
                      "not_launched_after_pregrant_deferral" if pregrant_deferred
                      else "not_launched_after_infrastructure_error")
            yield {"case": cases[index], "status": (reason if stopped
                   else "not_launched_after_local_drain"), "returncode": 2}


def register_core_version(a):
    """Register an armed retained or newly built ordinary candidate image.

    Check-only preparation is never registered. Registration issues no grant.
    A fresh image uses the same portable build proof as the runner.
    """
    if a.armed and getattr(a, "physical_cohort", None) is not None:
        # Hidden physical cohort: the candidate and each frozen rival alike
        # publish to the hidden branch only (docs/bench/blind-test.md).
        from benchmarks.assembler_bench.version_publication import register_hidden_campaign
        return register_hidden_campaign(a.out, a.physical_cohort)
    if not a.armed or not (a.retained_image or a.register_core_version):
        return None
    from benchmarks.assembler_bench.version_publication import (
        register_core_calibration, register_core_campaign,
    )
    if getattr(a, "calibration_plan", None) is not None:
        # Candidate on calibrated replacement inputs (intent 024 cohort):
        # published as input variants of the parent aliases.
        # A retained image is bound by its published measurement instead of
        # a postbuild receipt, as for its original-input campaigns.
        return register_core_calibration(a.out, a.calibration_plan, a.calibration_plan_sha256,
                                         portable_receipt=None if a.retained_image else a.receipt)
    if a.retained_image:
        return register_core_campaign(a.out)
    return register_core_campaign(a.out, portable_receipt=a.receipt)


def retry_authorization(a, cases):
    """Build the one explicit re-issuance authorization, or None normally.

    A retry is meaningful only for one armed, registered frozen original-rival
    calibration. The grant path re-verifies the pinned record under the slot
    lock; this function enforces only the exact request shape.
    """
    path = a.sanctioned_retry_authorization
    pin = a.sanctioned_retry_authorization_sha256
    if path is None and pin is None:
        return None
    if path is None or pin is None:
        raise ValueError("sanctioned retry requires exact authorization path and sha256")
    if (not a.armed or not a.register_calibration_version
            or a.calibration_rival is None or a.calibration_plan is None
            or len(cases) != 1):
        raise ValueError("sanctioned retry requires one armed registered frozen-rival case")

    def no_spawn(case, row, root):
        return verified_retry_no_spawn(a, case, row, root)

    def inspect_absent(cid):
        from benchmarks.expanded.p1_synthetic_cohort import _inspected
        env = runner.pinned_inspect_env(a.lease_root / "storage.conf")
        return _inspected(env, cid) is False

    return retry.SanctionedRetry(path, pin, case=cases[0],
                                 no_spawn=no_spawn, inspect_absent=inspect_absent)


class CampaignCaseUnavailable(RuntimeError):
    """A cooperating ordinary campaign cannot reserve its whole roster."""

    def __init__(self, case):
        self.case = case
        super().__init__(f"ordinary candidate campaign case unavailable: {case}")


@contextmanager
def ordinary_campaign_cases(a, cases):
    """Reserve a cooperating armed original-input campaign until it drains.

    This is ordinary scheduling coordination, not spawn authority. The same
    image and case must not appear in two simultaneous original-input
    campaigns, even if the first has finished that particular case but its
    remaining cases or terminal publication are still in flight. Check-only
    and calibrated experiments retain their existing independent paths.
    Locks do not replace terminal evidence or authorize any retry; all
    existing resource-pool and receipt checks still apply.
    """
    from benchmarks.fail_closed_guard.errors import GuardExceeded

    if not a.armed or a.calibration_plan is not None or a.calibration_rival is not None:
        yield
        return
    root = a.lease_root / "state" / "ordinary-core-case-locks"
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or root.resolve() != root.absolute():
        raise CampaignCaseUnavailable("lock-directory")
    with ExitStack() as stack:
        for case in sorted(cases):
            key = hashlib.sha256(f"{a.image}:{case}".encode()).hexdigest()
            try:
                stack.enter_context(resource_pool.locked(root / (key + ".lock"),
                                                        blocking=False))
            except (GuardExceeded, OSError) as exc:
                raise CampaignCaseUnavailable(case) from exc
        yield


def finalize_controller_summary(out, rows):
    """Publish once; a write error is unresolved infrastructure, never an outcome."""
    try:
        resource_pool._create(out / "controller-summary.json", {"controllers": rows})
    except OSError as exc:
        # A failed directory sync can leave a complete but not durably
        # committed file. Never replace it, synthesize a seal or authorize
        # another grant from this observational error marker.
        print("CONTROLLER_SUMMARY_WRITE_FAILED", json.dumps({
            "error_type": type(exc).__name__, "errno": exc.errno,
            "observed_controller_rows": len(rows),
            "qualification_claim": False,
        }, sort_keys=True), file=sys.stderr, flush=True)
        return 1
    return int(any(r.get("returncode", 0) != 0 for r in rows))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runner", type=Path, required=True)
    p.add_argument("--runner-sha256", required=True)
    p.add_argument("--image", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--receipt-sha256", required=True)
    p.add_argument("--retained-image", action="store_true",
                   help="--receipt is a previously measured integrated-image reuse record")
    p.add_argument("--register-core-version", action="store_true",
                   help="publish sealed ordinary candidate arms from a verified portable build")
    p.add_argument("--cases", required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lease-root", type=Path,
                   default=Path(runner.DEFAULT_LEASE_ROOT))
    p.add_argument("--priority", type=int, choices=(0, 1, 2), required=True)
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--armed", action="store_true")
    p.add_argument("--slots", type=int, default=None,
                   help="cap this producer below the shared core pool (parallel workstreams)")
    p.add_argument("--risk-order", type=Path, default=None)
    p.add_argument("--risk-order-sha256", default=None)
    p.add_argument("--calibration-plan", type=Path, default=None)
    p.add_argument("--calibration-plan-sha256", default=None)
    p.add_argument("--calibration-rival", default=None)
    p.add_argument("--physical-cohort", type=Path, default=None,
                   help="hidden physical spec (B### cases) held on this host")
    p.add_argument("--physical-cohort-sha256", default=None)
    p.add_argument("--register-calibration-version", action="store_true",
                   help="register an armed frozen original-rival source before any grant")
    p.add_argument("--pregrant-wait-seconds", type=int, default=0,
                   help="registered frozen-rival only: bounded advisory wait before first grant, never reissue")
    p.add_argument("--sanctioned-retry-authorization", type=Path, default=None,
                   help="pinned operator record authorizing one re-issued frozen-rival grant")
    p.add_argument("--sanctioned-retry-authorization-sha256", default=None)
    p.add_argument("--admission-wait-seconds", type=int, default=0,
                   help="calibration-only bounded capacity waiting and exact no-spawn retries")
    p.add_argument("--original-admission-wait-seconds", type=int, default=0,
                   help="bounded capacity wait and proven no-spawn retries on original synthetic cases")
    a = p.parse_args(argv)
    if not a.out.is_absolute():
        p.error("--out must be an absolute path for Podman bind mounts")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", a.owner):
        p.error("safe owner identity required")
    cases = validated_cases(a.cases)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit) or not re.fullmatch(r"[0-9a-f]{64}", a.image):
        p.error("exact immutable source and image required")
    if sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256:
        p.error("exact launcher and receipt hash required")
    if ((a.calibration_plan is None) != (a.calibration_plan_sha256 is None)
            or (a.calibration_plan is not None and sha(a.calibration_plan) != a.calibration_plan_sha256)):
        p.error("exact calibration plan and digest required")
    if a.retained_image and a.calibration_rival is not None:
        p.error("a retained integrated image is never a frozen rival")
    if a.register_core_version and a.calibration_rival is not None:
        p.error("candidate publication cannot register a frozen rival calibration")
    if (a.physical_cohort is None) != (a.physical_cohort_sha256 is None) or (
            a.physical_cohort is not None and sha(a.physical_cohort) != a.physical_cohort_sha256):
        p.error("exact hidden physical cohort and digest required")
    if a.physical_cohort is not None and (
            a.calibration_plan is not None
            or any(not runner.HIDDEN_PHYSICAL_CASE.fullmatch(case) for case in cases)):
        p.error("a hidden physical cohort runs only its own B### cases")
    if a.calibration_rival is not None:
        from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS, RIVALS, attestation_identity
        hidden_rival = a.physical_cohort is not None and a.calibration_rival in ORIGINAL_RIVALS
        if ((a.calibration_plan is None and not hidden_rival) or a.calibration_rival not in RIVALS
                or a.receipt_sha256 != attestation_identity(a.calibration_rival)[1]):
            p.error("frozen rival requires a pinned calibration-only request")
    if a.register_calibration_version:
        from benchmarks.expanded.calibration_rival import ORIGINAL_RIVALS
        if not a.armed or a.calibration_rival not in ORIGINAL_RIVALS:
            p.error("version registration requires an armed frozen original-rival calibration")
        if a.admission_wait_seconds:
            p.error("registered frozen-rival calibration cannot automatically reissue grants")
    if (not 0 <= a.pregrant_wait_seconds <= 86400
            or (a.pregrant_wait_seconds and not a.register_calibration_version)):
        p.error("pregrant waiting requires registered frozen-rival calibration")
    if (not 0 <= a.admission_wait_seconds <= 86400
            or (a.admission_wait_seconds and (a.calibration_plan is None or not a.armed))):
        p.error("bounded admission waiting requires an armed calibration request")
    if not 0 <= a.original_admission_wait_seconds <= 86400:
        p.error("original admission wait must be bounded")
    if a.original_admission_wait_seconds:
        if (not a.armed or a.calibration_plan is not None or a.admission_wait_seconds
                or a.priority != 1 or a.calibration_rival is not None):
            p.error("original admission waiting requires armed P1 original synthetic request")
        runner.verify_pins(Path(runner.DEFAULT_DATA), runner.DEFAULT_FROZEN, runner.DEFAULT_TIMER)
        known, _, _ = runner.load_case_hashes(Path(runner.DEFAULT_DATA), runner.DEFAULT_FROZEN)
        if not set(cases) <= set(known):
            p.error("original admission waiting requires canonical synthetic cases")
    try:
        a.sanctioned_retry = retry_authorization(a, cases)
    except ValueError as exc:
        p.error(str(exc))
    a.parallel_priority = a.priority
    contract = runner.parallel_contract(a)
    budget, _ = resource_pool.read_budget(a.lease_root)
    if a.slots is not None and not 1 <= a.slots <= budget.core_slots:
        p.error("producer slots must fit the shared core budget")
    if bool(a.risk_order) != bool(a.risk_order_sha256):
        p.error("exact risk order and digest required together")
    if a.risk_order:
        from benchmarks.expanded.p0_risk_order import SCHEMA as RISK_SCHEMA
        order = json.loads(a.risk_order.read_bytes())
        if (a.priority != 0 or a.calibration_plan is not None
                or a.risk_order.is_symlink() or sha(a.risk_order) != a.risk_order_sha256
                or order["schema"] != RISK_SCHEMA
                or order["candidate_image"] != a.image
                or order["candidate_source_commit"] != a.commit
                or order["ordered_cases"] != cases
                or order["qualification_claim"] is not False):
            p.error("risk ordering does not bind exact requested physical roster")
    try:
        with ordinary_campaign_cases(a, cases):
            return execute_campaign(a, cases, contract, budget)
    except CampaignCaseUnavailable as exc:
        print("CAMPAIGN_CASE_UNAVAILABLE", json.dumps({
            "case": exc.case, "candidate_image": a.image,
            "status": "not_launched", "qualification_claim": False,
        }, sort_keys=True), file=sys.stderr, flush=True)
        return 2


def execute_campaign(a, cases, contract, budget):
    a.out.mkdir(mode=0o700)
    resource_pool._create(a.out / "campaign.json", {
        "schema": "ivanka.core.parallel-campaign.v1", "owner": a.owner,
        "candidate_source_commit": a.commit, "candidate_image": a.image,
        "explicit_case_list": cases, "parallel_contract": contract,
        "runner_sha256": a.runner_sha256, "receipt_sha256": a.receipt_sha256,
        "armed": a.armed, "calibration_plan_sha256": a.calibration_plan_sha256,
        **({"retained_integrated_image": True} if a.retained_image else {}),
        "calibration_rival": a.calibration_rival, "admission_wait_seconds": a.admission_wait_seconds,
        **({"physical_cohort_sha256": a.physical_cohort_sha256} if a.physical_cohort else {}),
        "producer_slots": a.slots, "risk_order_sha256": a.risk_order_sha256,
        "pregrant_wait_seconds": a.pregrant_wait_seconds,
        "sanctioned_retry_authorization_sha256": a.sanctioned_retry_authorization_sha256,
        "original_admission_wait_seconds": a.original_admission_wait_seconds})
    register_core_version(a)
    if a.register_calibration_version:
        from benchmarks.assembler_bench.version_publication import register_frozen_calibration
        register_frozen_calibration(a.out,a.calibration_plan,a.calibration_plan_sha256)
    rows = []
    # Every worker gets independent grants and directories. Exact shared-pool
    # admission remains authoritative even if an unrelated core producer races.
    def worker(case):
        return (run_calibration_with_retry(a, case, contract, drain=drain)
                if a.admission_wait_seconds or a.original_admission_wait_seconds else run_one(a, case, contract))
    # A second calibration campaign competes for existing slots, not more
    # hardware. Only one waiting producer per retry-enabled campaign.
    slots = 1 if a.admission_wait_seconds else (a.slots or budget.core_slots)
    # A campaign-private sentinel is only a request to cease new submissions.
    # It never modifies global admission, existing grants, containers or receipts.
    def drain():
        return (a.out / "DRAIN").exists() or (a.out / "DRAIN").is_symlink()
    for row in run_many(cases, slots, worker, stop_on_failure=bool(a.admission_wait_seconds or a.original_admission_wait_seconds),
                        drain=drain):
        rows.append(row)
        print(json.dumps(row, sort_keys=True), flush=True)
    return finalize_controller_summary(a.out, rows)


if __name__ == "__main__":
    raise SystemExit(main())
