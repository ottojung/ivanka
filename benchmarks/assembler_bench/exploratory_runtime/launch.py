"""Exclusive, monitored nonqualifying build or pilot runner."""
from contextlib import contextmanager
import fcntl
import hashlib
import os
import subprocess
import time
from pathlib import Path


from benchmarks.kernel_accounting import ProfileUnavailable, measured_spawn, finish_spawn
from fail_closed_guard import heartbeat, identity, lease, teardown, watchdog_contract
from fail_closed_guard import legacy_resource, resource_pool
from fail_closed_guard import proc as process_snapshot
from fail_closed_guard.errors import GuardExceeded

from .. import job_temp
from .cleanup import clean_stopped_build
from .monitor import attest, watch
from .pilot import bind_pilot, prove_pilot_absent, stop_pilot
from .setup import prepare
from .terminate import group


@contextmanager
def _exclusive(root):
    with (root / ".global-worker.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _release_failed_spawn(root, ident, mode, cidfile, *, references=None):
    """Best effort: close this launcher's own CID-null pilot lease after a
    failed spawn. Any doubt leaves the lease active for exact recovery."""
    if mode != "pilot" or cidfile is None:
        return None
    try:
        from fail_closed_guard import parallel_retirement
        from fail_closed_guard.p1_harness import _release_pre_spawn
        cidfile = Path(cidfile)
        if cidfile.exists() or cidfile.is_symlink():
            return None
        scan = references or parallel_retirement.process_references
        if scan([str(cidfile)]) != []:
            return None
        if cidfile.exists() or cidfile.is_symlink():
            return None
        return _release_pre_spawn(root, ident, ident, "spawn_failed")
    except Exception:
        # The original failure is the one to report; an unproven release
        # stays with the dead-controller recovery path.
        return None


def operate(registry_path, baseline_path, tool, mode, argv, reserve_bytes,
            *, parallel_request=None):
    root, base, reg, cfg = prepare(registry_path, baseline_path, tool,
                                   mode, argv, reserve_bytes)
    ident = tool + "-" + str(time.time_ns())
    if parallel_request is None:
        slot = _exclusive(root)
    else:
        if mode != "pilot" or os.environ.get("WATCHDOG_ARMED") != "1":
            raise GuardExceeded("parallel_guard_unarmed")
        if not parallel_request.profile.background:
            raise GuardExceeded("invalid_background_profile")
        parallel_request.profile.validate_argv(argv)
        def ready():
            return watchdog_contract.require_watchdog_readiness(
                heartbeat.alive_path(root),
                graphroot=str(Path(base["image_store"]).resolve() / "store"),
                snapshot=process_snapshot.snapshot, wall=time.time)
        slot = resource_pool.Slot(root, parallel_request, ident, ident, readiness=ready,
                                  spawn_permit=True)
    with slot:
        # The advisory lock dies with a crashed launcher; the durable lease
        # journal does not. Never admit a new job while a prior owned resource
        # is alive or its liveness cannot be proven.
        guard_env = {**os.environ,
                     "CONTAINERS_STORAGE_CONF": str(root / "storage.conf")}
        # The strict watchdog contract applies only when the operator has
        # explicitly armed deployment (WATCHDOG_ARMED=1). There is no silent
        # fallback: if armed but the watchdog ALIVE/readiness contract is not
        # satisfied, admission fails closed. Unarmed operation keeps the
        # legacy watchdog-path liveness check only.
        graphroot = str(Path(base["image_store"]).resolve() / "store")
        alive = heartbeat.alive_path(root)
        if parallel_request is not None:
            watchdog_contract.require_supported_mode(mode)
        elif os.environ.get("WATCHDOG_ARMED") == "1":
            lease.require_clear(root, guard_env,
                                watchdog_path=alive, graphroot=graphroot,
                                snapshot=process_snapshot.snapshot,
                                wall=time.time)
            watchdog_contract.require_supported_mode(mode)
        else:
            lease.require_clear(root, guard_env,
                                watchdog_path=heartbeat.alive_path(root))
        # Founder Intent 018: no available-space admission gate.
        del reserve_bytes
        argv, cidfile = bind_pilot(root, mode, argv, ident)
        # Ownership is durably recorded before a process/container exists, so
        # a crash between spawn and teardown still blocks the next admission.
        record = root / ("run-" + ident + ".json")
        log = root / ("run-" + ident + ".log")
        # Podman/import/build temporaries must stay inside the metered project
        # tree; inheriting the host TMPDIR would hide them from real disk accounting.
        # A per-job directory makes teardown provably scoped to this job alone.
        temp = job_temp.job_temp_dir(root, ident)
        temp.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "CONTAINERS_STORAGE_CONF": str(root / "storage.conf"),
               "TMPDIR": str(temp), "TMP": str(temp), "TEMP": str(temp)}
        # Opening the local log cannot create a worker. Do it before durable
        # ownership so ENOSPC or an existing log cannot strand an unbound lease.
        with log.open("xb") as output:
            # Prove controller identity and acquire ownership before spawning.
            # A failure after acquisition remains subject to exact recovery.
            emitter = heartbeat.Emitter(root, ident)
            emitter.before_spawn()
            lease.acquire(root, ident, mode, cidfile=cidfile)
            spawn = measured_spawn if mode == "pilot" else subprocess.Popen
            extra = ({"resource_profile": parallel_request.profile}
                     if parallel_request is not None else {})
            try:
                if parallel_request is not None:
                    slot.authorize_spawn()
                proc = spawn(argv, **extra, cwd=root, env=env,
                             stdin=subprocess.DEVNULL, stdout=output,
                             stderr=subprocess.STDOUT, start_new_session=True)
            except ProfileUnavailable as exc:
                # This exception is raised only before Popen. Do not leave
                # a phantom active lease or terminal scientific receipt.
                if cidfile is None or cidfile.exists() or cidfile.is_symlink():
                    raise
                from fail_closed_guard.p1_harness import _release_pre_spawn
                _release_pre_spawn(root, ident, ident, "resource_profile_unavailable")
                raise GuardExceeded("resource_profile_unavailable") from exc
            except Exception:
                # Neither the permit nor the spawn callback returns a live
                # child when it raises: Popen reaps a child whose exec failed
                # and the accounting attempt is prepared before Popen. An
                # ENOSPC or similar failure here previously stranded an active
                # CID-null lease and its slot claim, which blocked every later
                # admission in the shared pool. Release only when the pinned
                # cidfile is absent and no process names it.
                _release_failed_spawn(root, ident, mode, cidfile)
                raise
            state = {"tool": tool, "mode": mode, "status": "unknown",
                     "peak_rss": None, "argv_sha256":
                     hashlib.sha256(repr(argv).encode()).hexdigest()}
            # Preserve the command-name token in the immutable guarded receipt.
            # It is independently checked against argv_sha256 during pilot
            # admission; Podman event retention must not expire that proof.
            if mode == "pilot" and argv.count("--name") == 1:
                name_index = argv.index("--name") + 1
                if name_index < len(argv):
                    state["container_name"] = argv[name_index]
            if mode == "build":
                # Bind the launcher after spawn; a very short build may exit
                # before its snapshot is readable, in which case bare-PID
                # liveness is recorded and still fails closed on ambiguity.
                try:
                    observed = process_snapshot.snapshot().get(proc.pid)
                    fingerprint = None
                    if observed is not None:
                        try:
                            fingerprint = identity.bind(observed)
                        except GuardExceeded:
                            pass
                    lease.bind(root, ident, proc.pid, fingerprint)
                except Exception:
                    group(proc)
                    raise
            # Identity-bound guard path: pilots bind the exact issued CID and
            # stop by CID only; builds bind the launcher tree and stop by its
            # exact process group. Legacy positional watch() call preserved.
            cfg["guard_mode"] = mode
            cfg["heartbeat"] = emitter.refresh
            if cidfile is not None:
                cfg["cidfile"] = cidfile
                cfg["env"] = env
            teardown_proof = None

            def on_bind(bound):
                # Keep the exact CID in both the receipt and the durable lease
                # before the monitor can be killed. Cleanup never reads the
                # transient cidfile again once this binding exists.
                state["bound_cid"] = bound["cid"]
                emitter.bound(bound["cid"])
                try:
                    lease.bind_cid(root, ident, bound["cid"], cidfile=cidfile,
                                   pid=bound.get("pid"),
                                   fingerprint=bound.get("fingerprint"))
                except Exception as exc:
                    # An unowned container must not outlive a failed journal
                    # append; remove it by the exact CID just bound.
                    try:
                        teardown.stop_cid(env, bound["cid"])
                    except Exception:
                        pass
                    raise GuardExceeded("lease_unavailable") from exc

            try:
                observation = watch(
                    proc, cfg, on_bind=on_bind if cidfile is not None else None)
                # Publisher RAM scope stays authoritative in PR475/476: attest
                # the observed sampler without changing its public semantics.
                state.update(attest(observation))
                if isinstance(observation, dict):
                    state["guard_result"] = observation
                    state["bound_cid"] = (observation.get("cid")
                                          or state.get("bound_cid"))
                    teardown_proof = observation.get("teardown")
                    state["peak_rss"] = observation.get("peak_rss")
                else:
                    state["peak_rss"] = observation
                state["peak_rss"] = state["peak_rss_bytes"]
                state["status"] = "finished" if proc.returncode == 0 else "failed"
                # A bound monitor may only report success after it proved
                # teardown of the exact resource it watched.
                if teardown_proof is None and (cidfile is not None or mode == "build"):
                    state["status"] = "failed"
                    state["reason"] = "teardown_unverified"
            except GuardExceeded as exc:
                state["status"], state["reason"] = "killed", str(exc)
                # A killed arm keeps its genuine peak and teardown record;
                # failure reason and observed attestation are never replaced
                # by a generic upward error.
                guard_result = getattr(exc, "guard_result", None)
                if guard_result is not None:
                    state["guard_result"] = guard_result
                    # A failed arm attests the same real sampler as a finished
                    # one; carry method/version/scope out of the error path.
                    state.update(attest(guard_result))
                    state["peak_rss"] = state["peak_rss_bytes"]
                elif getattr(exc, "peak_rss", None) is not None:
                    state["peak_rss"] = exc.peak_rss
                if getattr(exc, "teardown", None) is not None:
                    state["bound_cid"] = state.get("bound_cid") or exc.teardown.get("cid")
                if getattr(exc, "teardown_error", None):
                    state["teardown_error"] = exc.teardown_error
                cause = exc.__cause__
                if cause is not None:
                    # Preserve actual measurement failure; never invent an
                    # allocated-byte or RSS reading. Cap forensic details.
                    state["measurement_error_type"] = type(cause).__name__
                    state["measurement_error"] = str(cause)[:320]
                    if isinstance(cause, subprocess.CalledProcessError) and cause.stderr:
                        state["measurement_stderr_tail"] = str(cause.stderr)[-320:]
            finally:
                state["exit_code"] = group(proc)
                if cidfile is not None:
                    cid = state.get("bound_cid")
                    if cid is not None:
                        # The guard proved teardown of this exact CID. Reuse
                        # that proof with a fresh scoped absence check instead
                        # of re-reading a cidfile --rm may already have deleted.
                        try:
                            state["pilot_cleanup"] = prove_pilot_absent(
                                root, env, cid, teardown_proof)
                        except (OSError, ValueError, RuntimeError,
                                subprocess.SubprocessError) as exc:
                            state["pilot_cleanup_error"] = str(exc)[:320]
                    else:
                        # No binding ever happened: the only available exact
                        # identity is still the issued cidfile.
                        try:
                            state["pilot_cleanup"] = stop_pilot(root, env, cidfile)
                        except (OSError, ValueError, RuntimeError,
                                subprocess.SubprocessError) as exc:
                            state["pilot_cleanup_error"] = str(exc)[:320]
                    if "pilot_cleanup_error" in state and state["status"] == "finished":
                        state["status"] = "failed"
                        state["reason"] = "pilot_cleanup_unverified"
                if mode == "build":
                    # External Buildah "Storage" work containers survive a
                    # build and are invisible to ordinary podman ps/prune.
                    # They leak on SUCCESS as well as on failure, so every
                    # stopped build must reclaim them before its lease closes;
                    # otherwise the next image build is blocked by orphans the
                    # launcher itself left behind. Cleanup stays restricted to
                    # this project's exact graphroot and runs ONLY after the
                    # monitored process group has been reaped above.
                    try:
                        state["orphan_cleanup"] = clean_stopped_build(root, env)
                    except (OSError, ValueError, RuntimeError,
                            subprocess.SubprocessError) as exc:
                        state["orphan_cleanup_error"] = str(exc)[:320]
                if mode == "pilot":
                    state["kernel_accounting"] = finish_spawn(proc)
                # Reclaim ONLY this job's temp directory after the monitored
                # group is reaped and every pilot/build teardown check passed.
                # A stopped infrastructure attempt is safe once its container
                # is reaped; an unverified teardown keeps its temp for diagnosis.
                teardown_ok = (
                    state.get("exit_code") is not None
                    and "pilot_cleanup_error" not in state
                    and not state.get("orphan_cleanup_error")
                    # A build must carry a real cleanup proof, not merely the
                    # absence of an error, before its lease may be released.
                    and (mode != "build" or bool(state.get("orphan_cleanup"))))
                if teardown_ok:
                    try:
                        state["job_temp_cleanup"] = job_temp.clean_job_temp(
                            root, ident, env=env, lock_held_by_caller=True)
                    except (OSError, ValueError, RuntimeError) as exc:
                        state["job_temp_cleanup_error"] = str(exc)[:320]
                else:
                    state["job_temp_cleanup"] = {
                        "removed": False, "reason": "teardown_unverified"}
                # Close the durable lease only after teardown is proven. An
                # unverified teardown leaves it active so startup reconciliation
                # refuses the next admission until an owner reconciles it.
                if teardown_ok:
                    cid = (state.get("bound_cid")
                           or (state.get("pilot_cleanup") or {}).get("pilot_container_id"))
                    lease.release(root, ident, cid=cid,
                                  proof=(state.get("pilot_cleanup")
                                         or state.get("orphan_cleanup")
                                         or state.get("guard_result")))
                else:
                    state["lease_state"] = "active_unreleased"
                # A watchdog that fail-closed and tore down this arm must never
                # leave a "finished" receipt, even if the launcher itself
                # exited cleanly before the observer acted.
                try:
                    state = watchdog_contract.downgrade_on_watchdog_teardown(
                        root, ident, state)
                except GuardExceeded as exc:
                    state["status"] = "failed"
                    state["reason"] = "watchdog_evidence_unreadable"
                    state["watchdog_error"] = exc.reason
                # An exact legacy guard violation is the actual sampled-resource
                # stop and outranks any watchdog reason; it is not a recoverable
                # infrastructure failure merely because the runner said "error".
                # No proof means no attribution and no change to the reason.
                # The host-tree journal alone is never proof: the same arm's
                # live cgroup accounting must confirm the limit was reached.
                resource = legacy_resource.attributed_resource_event(
                    root, ident, log, argv=argv,
                    kernel_accounting=state.get("kernel_accounting")
                ) if mode == "pilot" else None
                if resource is not None:
                    state["status"] = "failed"
                    state["reason"] = "observed_rss_limit"
                    state["resource_evidence_reason"] = state["reason"]
                    proof = legacy_resource.resource_stop_proof(resource)
                    if proof is not None:
                        state["resource_stop_observation"] = proof
                state["recorded_utc"] = time.time()
                output.flush()
                os.fsync(output.fileno())
                with log.open("rb") as log_stream:
                    state["log_sha256"] = hashlib.file_digest(log_stream, "sha256").hexdigest()
                # A full disk or interruption must not expose a torn receipt
                # under the authoritative run-*.json name. Publish only the
                # complete durable bytes, and never replace a prior receipt.
                resource_pool._create(record, state)
        return state
