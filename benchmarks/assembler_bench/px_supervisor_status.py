"""Durable, bounded PX supervisor cycle status for the liveness observer.

The receipt index proves durable scientific progress, but not why an arm made
none: a safety-gated retry, a blocked arm and an idle complete roster all
leave the index unchanged. The supervisor publishes its own account of each
cycle here so the observer can tell those states apart without parsing logs.

This document is advisory telemetry. Receipts remain the authority for
resume, retry preservation and retirement, and nothing recorded here can
dispatch or stop an arm. Readers must treat it as untrusted durable input:
every field is a bounded public scalar, never a path or an arm identity that
is not already canonical.
"""
from pathlib import Path

from . import px_cohort_scheduler as sched

SCHEMA = "ivanka.px.supervisor-status.v1"
MODES = ("parallel", "serial")
CYCLE_STATUSES = ("advanced", "idle", "deferred", "stopped", "replan", "error")
# One cycle cannot need more rows than the whole roster, but the observer
# needs only the shape of a backlog. Bound every list so a corrupt or hostile
# writer cannot grow the liveness status without limit.
MAX_ROWS = 256
MAX_TEXT = 160


def status_path(root):
    return Path(root) / "state" / "supervisor-status.json"


def _text(value):
    """A bounded printable scalar, or None when durable JSON has another type."""
    return value[:MAX_TEXT] if isinstance(value, str) else None


def _row(values, names):
    """Keep only named string fields from one durable row."""
    if not isinstance(values, dict):
        return None
    row = {name: _text(values.get(name)) for name in names}
    row = {name: value for name, value in row.items() if value is not None}
    return row or None


def _rows(values, names):
    rows = []
    for value in values or ():
        row = _row(value, names)
        if row is not None:
            rows.append(row)
    return rows


def blocked_rows(blocked):
    """Normalize plan block entries to canonical public arm identities."""
    rows = []
    for entry in blocked or ():
        if not isinstance(entry, dict):
            continue
        arm = entry.get("arm")
        identity = (sched.receipt_id(arm) if isinstance(arm, dict)
                    else _text(arm))
        row = {"arm": identity, "reason": _text(entry.get("reason"))}
        attempt = entry.get("missing_attempt")
        if type(attempt) is int and attempt >= 0:
            row["missing_attempt"] = attempt
        rows.append({k: v for k, v in row.items() if v is not None})
    return rows


def live_reasons(result, deferred_reasons):
    """Keep reasons only for arms the cycle still reports as deferred.

    A retry can be deferred, wait out its cooldown and complete in the same
    long cycle; its old reason must not survive as a backlog entry.
    """
    live = set(result.get("deferred") or ()) if isinstance(result, dict) else set()
    if not isinstance(deferred_reasons, dict):
        return {}
    return {key: reason for key, reason in deferred_reasons.items()
            if key in live}


def document(result, *, mode, now, deferred_reasons=(), safety_gates=()):
    """One validated cycle document; raises on a programmer error, never writes.

    ``result`` is exactly a supervisor cycle result. Reasons are the
    supervisor's own bounded refusal tokens, so a row without one still keeps
    its arm visible rather than dropping the backlog entry.
    """
    if mode not in MODES:
        raise ValueError("invalid PX supervisor status mode")
    if not isinstance(result, dict) or result.get("status") not in CYCLE_STATUSES:
        raise ValueError("invalid PX supervisor cycle status")
    if type(now) is not int or now < 0:
        raise ValueError("invalid PX supervisor status clock")
    reasons = deferred_reasons if isinstance(deferred_reasons, dict) else {}
    deferred = [{"arm": _text(arm), "reason": _text(reason)}
                for arm, reason in sorted(reasons.items(), key=lambda pair: str(pair[0]))]
    deferred = [{k: v for k, v in row.items() if v is not None}
                for row in deferred]
    for key in result.get("deferred") or ():
        if not any(row.get("arm") == _text(key) for row in deferred):
            deferred.append({"arm": _text(key)})
    remaining = result.get("remaining")
    completed = result.get("completed")
    return {
        "schema": SCHEMA,
        "observed_epoch": now,
        "mode": mode,
        "cycle_status": result["status"],
        "remaining": remaining if type(remaining) is int and remaining >= 0 else 0,
        "completed": len(completed) if isinstance(completed, (list, tuple)) else 0,
        "deferred": deferred[:MAX_ROWS],
        "blocked": blocked_rows(result.get("blocked"))[:MAX_ROWS],
        "safety_gates": _rows(safety_gates, ("gate", "state", "stop", "reason"))[:MAX_ROWS],
    }


def publish(root, result, *, mode, now, deferred_reasons=(), safety_gates=()):
    """Atomically replace the cycle document; returns its digest.

    A failed advisory write must not stop dispatch, so only an OSError is
    swallowed here. A ValueError is a malformed document and stays loud for
    its caller and tests.
    """
    document_ = document(result, mode=mode, now=now,
                         deferred_reasons=deferred_reasons,
                         safety_gates=safety_gates)
    sched._assert_public(document_)
    try:
        return sched._atomic_json(status_path(root), document_)
    except OSError:
        return None
