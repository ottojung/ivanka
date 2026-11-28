"""Production default runner for scheduler-selected remap arms.

This is the missing operational wiring between ``px_supervisor`` and the
existing guarded remap path. It NEVER builds a new framework: the plan,
authorization, watchdog checker, preflight, execution and immutable receipt
are all produced and validated by ``remap_pilot_cli`` and
``remap_pilot_controller``. The runner only generates the *fresh case-bound*
gate records that an operator would otherwise type by hand, so the persistent
scheduler can dispatch a runnable remap arm without a manual per-case command.

No STOP, s6, lease, lock, watchdog, registry or frozen state is mutated here.
P1 ownership stays with the coordinator's owner-bound STOP: readiness fails
closed and the arm is deferred (ordinary PX backfill resumes) unless that
STOP is armed by the configured operator and the shared lock is free.
"""
import hashlib
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import px_cohort_scheduler as sched
from . import remap_pilot_cli as cli
from . import remap_pilot_controller as ctl
from . import remap_runner
from fail_closed_guard import heartbeat

AUTHORIZATION_TTL_SECONDS = 600
WATCHDOG_CHECKER_SCHEMA = cli.WATCHDOG_CHECKER_SCHEMA


def _atomic_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = (json.dumps(payload, sort_keys=True,
                       separators=(",", ":")) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(blob)
        handle.flush()
        os.fsync(handle.fileno())
    return hashlib.sha256(blob).hexdigest()


class RemapDispatch:
    """Default ``remap_runner`` adapter for ``BackgroundSupervisor``."""

    def __init__(self, root, *, operator, panel_path, config=None, probes=None,
                 execute=None, clock=None,
                 ttl_seconds=AUTHORIZATION_TTL_SECONDS):
        if not isinstance(operator, str) or not operator.strip():
            raise ValueError("remap stop owner is required")
        self.root = Path(root)
        self.operator = operator.strip()
        self.panel_path = Path(panel_path)
        self.config = config or cli.ReadinessConfig()
        self.probes = probes or cli.LiveProbes()
        self.execute = execute or ctl.execute_case
        self.clock = clock or time.time
        self.ttl_seconds = ttl_seconds
        if ttl_seconds <= 0:
            raise ValueError("remap authorization TTL must be positive")

    def _gate_files(self, *, alias, run_id, token):
        """Write and re-verify one fresh authorization and ALIVE-bound checker."""
        graphroot, _ = cli._storage_paths(self.config.storage_conf)
        now = self.clock()
        authorization = {
            "schema": cli.AUTHORIZATION_SCHEMA,
            "issue": cli.ISSUE_ID,
            "operator": self.operator,
            "alias": alias,
            "run_id": run_id,
            "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
            "scope": cli.AUTHORIZATION_SCOPE,
            "watchdog_graphroot": str(graphroot),
            "id": f"px-scheduler-remap-{alias}-{int(now)}-{uuid.uuid4().hex[:8]}",
            "expires_at_utc": now + self.ttl_seconds,
        }
        stamp = datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        attempt_dir = (self.root / "remap" / "attempts"
                       / f"{alias}-{stamp}-{run_id}")
        auth_path = attempt_dir / "authorization.json"
        _atomic_json(auth_path, authorization)
        cli._load_authorization(
            auth_path, operator=self.operator, alias=alias, run_id=run_id,
            token=token, graphroot=graphroot, clock=self.clock)

        alive = json.loads(heartbeat.alive_path(self.config.guard_root).read_bytes())
        starttime, pid_ns = alive["fingerprint"]
        checker = {"schema": WATCHDOG_CHECKER_SCHEMA, "ready": True,
                   "identity_bound": True, "pid_ns": pid_ns,
                   "starttime": starttime, "at_utc": now}
        checker_path = attempt_dir / "watchdog-checker.json"
        _atomic_json(checker_path, checker)
        cli._watchdog_checker(
            checker_path, config=self.config, graphroot=graphroot,
            clock=self.clock)()
        return attempt_dir, auth_path, checker_path

    def _publish_receipt(self, alias, attempt_dir):
        """Copy the controller's immutable receipt into the scheduler's index."""
        source = attempt_dir / "receipt.json"
        target = self.root / sched.REMAP_RECEIPT_DIR / (alias + ".json")
        if target.exists():
            raise ValueError("remap receipt already exists for " + alias)
        receipt = json.loads(source.read_bytes())
        expected = dict(receipt)
        expected.pop("receipt_sha256", None)
        if receipt.get("receipt_sha256") != remap_runner.digest(expected):
            raise ValueError("remap receipt digest mismatch")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        return receipt

    def __call__(self, arm, case, *, reserve_bytes=None):
        if arm["tool_id"] != sched.REMAP_TOOL_ID:
            raise ValueError("remap runner received an ordinary PX arm")
        alias = arm["alias"]
        if not alias.startswith("R"):
            # The merged remap CLI only executes physical cases. Defer instead
            # of fabricating a terminal failure for an unsupported cohort.
            return {"outcome": "deferred",
                    "blockers": ["only_physical_execute_supported"]}
        try:
            reads = remap_runner.isolate_reads(
                source_dir=case.r1.parent, r1_name=case.r1.name,
                r2_name=case.r2.name, r1_sha256=case.input_hashes()["R1"],
                r2_sha256=case.input_hashes()["R2"],
                destination_root=self.root / "remap" / "reads")
        except (OSError, ValueError) as exc:
            return {"outcome": "deferred", "blockers": ["reads_" + type(exc).__name__]}
        now = self.clock()
        stamp = datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        token = f"pxremap-{alias}-{uuid.uuid4().hex[:8]}"
        run_id = f"remap-real-{stamp.lower()}-{token}"
        try:
            attempt_dir, auth_path, checker_path = self._gate_files(
                alias=alias, run_id=run_id, token=token)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return {"outcome": "deferred", "blockers": ["gate_" + type(exc).__name__]}
        try:
            result = cli.execute_report(
                alias=alias, reads_dir=reads, attempt_dir=attempt_dir,
                cidfile=attempt_dir / "cid-exec", stamp=stamp, token=token,
                operator=self.operator, authorization_file=auth_path,
                watchdog_checker_file=checker_path,
                panel_path=self.panel_path, config=self.config,
                probes=self.probes, clock=self.clock, execute=self.execute)
        except (OSError, ValueError, TypeError) as exc:
            return {"outcome": "deferred",
                    "blockers": ["execute_" + type(exc).__name__]}
        if not result.get("executed"):
            return {"outcome": "deferred",
                    "blockers": list(result.get("blockers", []))}
        receipt = self._publish_receipt(alias, attempt_dir)
        report = {"alias": alias, "cohort": arm["cohort"],
                  "input_sha256": case.input_hashes(),
                  "outcome": ("success" if receipt["status"] == "measured"
                              else "failure"),
                  "failure_reason": (None if receipt["status"] == "measured"
                                     else receipt.get("failure_reason")
                                     or "remap_nonmeasured")}
        return report
