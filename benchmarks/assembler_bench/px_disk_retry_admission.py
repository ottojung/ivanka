"""PX disk_stop retry admission after Founder Intent 018.

Available-space checks are not part of benchmark execution or admission paths.
A disk_stop retry may proceed subject to the normal scheduler/guard contracts;
filesystem capacity is never queried to decide admission.
"""
import json
from pathlib import Path

from . import px_cohort_scheduler as sched

SCHEMA = "ivanka.px.disk-retry-deferred.v1"
ADMISSION_SCHEMA = "ivanka.px.disk-retry-admission.v1"
DEFAULT_EXTRA_BYTES = 0
_IDENTITY = ("tool_id", "cohort", "alias", "input_sha256", "source_commit",
             "adapter_commit", "image_sha256")


def proposed_reservation(reserve_bytes, extra_bytes=DEFAULT_EXTRA_BYTES):
    """Compatibility helper: no space-based extra headroom is required."""
    if (isinstance(reserve_bytes, bool) or not isinstance(reserve_bytes, int)
            or reserve_bytes < 1):
        raise ValueError("PX base reservation must be a positive integer")
    return reserve_bytes


def retry_reservation_or_reason(reserve_bytes, extra_bytes=DEFAULT_EXTRA_BYTES):
    """No free-space admission: retry reservation is the base reservation."""
    try:
        return proposed_reservation(reserve_bytes, extra_bytes), None
    except ValueError as exc:
        return None, str(exc)


def deferred_path(root, arm):
    """Durable, arm-scoped record; never reuses a case receipt path."""
    return (Path(root) / "deferred" / (sched.receipt_id(arm) + ".json"))


def evaluate(registry, baseline, root, reserve_bytes, *,
             extra_bytes=DEFAULT_EXTRA_BYTES, available=None):
    """Admit disk_stop retry without filesystem-capacity checks (Intent 018)."""
    proposed, reason = retry_reservation_or_reason(reserve_bytes, extra_bytes)
    decision = {
        "schema": ADMISSION_SCHEMA,
        "action": "defer" if proposed is None else "retry",
        "base_reservation_bytes": reserve_bytes,
        "extra_headroom_bytes": 0,
        "proposed_reservation_bytes": proposed,
        "reason": reason or "disk_space_gate_removed",
        "free_bytes": None,
    }
    if proposed is None:
        return decision
    if not isinstance(baseline, dict):
        baseline = json.loads(Path(baseline).read_text())
    try:
        admitted = sched.admit_arm(registry, baseline, root, proposed)
    except ValueError as exc:
        decision.update(action="defer", reason=str(exc))
    else:
        decision.update(free_bytes=admitted.get("free_bytes"),
                        admitted_reservation_bytes=admitted.get(
                            "admitted_reservation_bytes", proposed))
    return decision


def _same_deferral(existing, payload):
    identity = (*_IDENTITY, "attempt", "failure_reason", "schema")
    return all(existing.get(key) == payload.get(key) for key in identity)


def record_deferred(root, arm, decision, *, prior):
    """Persist durable, append-only deferral evidence for one disk_stop arm.

    Repeated deferrals of the same armed failure keep earlier decisions: changed
    measured headroom or reason is appended to ``history`` and the latest
    decision is exposed at ``decision``. Contradictory identity is rejected.
    """
    if not isinstance(decision, dict) or decision.get("action") != "defer":
        raise ValueError("only a deferred decision is recordable")
    if (not isinstance(prior, dict) or prior.get("outcome") != "failure"
            or prior.get("failure_reason") != "disk_stop"):
        raise ValueError("only a disk_stop failure can be deferred")
    payload = {"schema": SCHEMA,
               **{key: arm[key] for key in _IDENTITY},
               "attempt": prior["attempt"], "failure_reason": "disk_stop",
               "decision": decision, "history": [decision]}
    path = deferred_path(root, arm)
    if path.exists():
        existing = json.loads(path.read_bytes())
        if not _same_deferral(existing, payload):
            raise ValueError("deferred PX state changed for this arm")
        history = existing.get("history")
        if not isinstance(history, list) or not history:
            history = [existing["decision"]]
        if history[-1] != decision:
            history = [*history, decision]
        payload["history"] = history
        blob = (json.dumps(payload, sort_keys=True, separators=(",", ":"))
                + "\n").encode()
        if path.read_bytes() != blob:
            sched._atomic_write(path, blob)
        return path
    blob = (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode()
    sched._atomic_write(path, blob)
    return path
