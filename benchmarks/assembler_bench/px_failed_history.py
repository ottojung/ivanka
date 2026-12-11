"""Keep every terminal failed attempt of one PX arm as exact, bound history.

An infrastructure failure may be retried within the fixed budget and once
more under an explicit authorization. Both attempts are genuine terminal
observations of different executions, so a later failure must never replace
or be merged into the published one. The public case row remains the first
published failure; later attempts are appended verbatim here.

Each entry binds the preserved attempt receipt by digest. Readback can
therefore prove that a nested observation came from its own execution rather
than from the canonical receipt or resource file of another attempt.
"""
import copy
import hashlib
import json
import re

from . import px_cohort_scheduler as sched
from . import px_failed_accounting as failed

KEY = "failed_attempt_history"
SCHEMA = "ivanka.px.failed-attempt-history.v1"
SHA = re.compile(r"[0-9a-f]{64}\Z")
IDENTITY = ("cohort", "canonical_alias", "canonical_manifest_sha256",
            "reference_panel_sha256", "score_origin", "input_sha256",
            "source_commit", "adapter_commit", "image_sha256")


def _digest(blob):
    return hashlib.sha256(blob).hexdigest()


def _arm(receipt):
    return {key: receipt[key] for key in (
        "tool_id", "cohort", "alias", "input_sha256", "source_commit",
        "adapter_commit", "image_sha256")}


def validate(case):
    """Return the exact history entries, or raise on any incoherence.

    The top-level row stays a terminal failure. Entries are older-to-newer,
    strictly after it, and share its canonical arm identity. A nested case is
    never itself a history or a success supersession.
    """
    entries = case.get(KEY)
    if entries is None:
        return []
    if (not isinstance(entries, list) or not entries
            or case.get("outcome") != "failure"
            or case.get("score") is not None):
        raise ValueError("invalid failed-attempt history")
    attempt = case.get("attempt")
    if type(attempt) is not int:
        raise ValueError("failed-attempt history lacks a published attempt")
    seen = set()
    for item in entries:
        if (not isinstance(item, dict)
                or set(item) != {"schema", "receipt_sha256", "case"}
                or item["schema"] != SCHEMA
                or not isinstance(item["receipt_sha256"], str)
                or not SHA.fullmatch(item["receipt_sha256"])):
            raise ValueError("invalid failed-attempt history entry")
        prior = item["case"]
        if (not isinstance(prior, dict) or prior.get("outcome") != "failure"
                or prior.get("score") is not None
                or prior.get("runtime_seconds") is not None
                or KEY in prior or "superseded" in prior
                or type(prior.get("attempt")) is not int
                or prior["attempt"] <= attempt or prior["attempt"] in seen
                or not prior.get("failure_reason")):
            raise ValueError("failed-attempt history identity differs")
        if any(case.get(key) is not None and prior.get(key) != case.get(key)
               for key in IDENTITY):
            raise ValueError("failed-attempt history identity differs")
        if failed.KEY in prior:
            failed.validate(prior[failed.KEY], "failure")
        attempt = prior["attempt"]
        seen.add(attempt)
    return entries


def latest(case):
    """The newest represented attempt: the last exact observation."""
    entries = case.get(KEY) or []
    return entries[-1]["case"] if entries else case


def preserves(old, expected):
    """Whether ``old`` already keeps ``expected`` as its newest attempt."""
    if KEY not in old:
        return False
    entries = validate(old)
    return entries[-1]["case"] == expected


def _preserved(root, arm, attempt):
    path = sched.attempt_path(root, arm, attempt)
    if not path.is_file():
        raise ValueError("failed-attempt history lacks its preserved receipt")
    return path.read_bytes()


def _check_published(root, arm, case):
    """Bind the top-level observation to its own preserved receipt."""
    blob = _preserved(root, arm, case["attempt"])
    receipt = json.loads(blob)
    if (blob != sched._json_bytes(receipt)
            or receipt.get("attempt", 1) != case["attempt"]
            or receipt.get("failure_reason") != case.get("failure_reason")
            or failed.observation(receipt) != case.get(failed.KEY)):
        raise ValueError("published failed-attempt observation changed")


def _check_entry(root, arm, item):
    prior = item["case"]
    blob = _preserved(root, arm, prior["attempt"])
    if _digest(blob) != item["receipt_sha256"]:
        raise ValueError("failed-attempt history receipt changed")
    receipt = json.loads(blob)
    if (receipt.get("attempt") != prior["attempt"]
            or receipt.get("failure_reason") != prior["failure_reason"]
            or failed.observation(receipt) != prior.get(failed.KEY)):
        raise ValueError("failed-attempt history observation changed")


def extend(root, existing, candidate, receipt):
    """Append a later failure, or return None when ordinary extension applies.

    ``existing`` is never rewritten: the returned case keeps every top-level
    field byte-for-byte and only adds the exact newer attempt. Repeating the
    same candidate returns ``existing`` unchanged.
    """
    if (existing.get("outcome") != "failure"
            or candidate.get("outcome") != "failure"
            or type(existing.get("attempt")) is not int):
        return None
    target = candidate.get("attempt")
    if type(target) is not int:
        return None
    arm = _arm(receipt)
    entries = validate(existing)
    if entries:
        _check_published(root, arm, existing)
        for item in entries:
            _check_entry(root, arm, item)
    elif target <= existing["attempt"]:
        return None
    if entries and target < entries[-1]["case"]["attempt"]:
        raise ValueError("failed-attempt history attempt regressed")
    canonical = sched.receipt_path(root, arm)
    if not canonical.is_file() or json.loads(canonical.read_bytes()) != receipt:
        raise ValueError("failed-attempt history canonical receipt changed")
    item = {"schema": SCHEMA, "receipt_sha256": _digest(canonical.read_bytes()),
            "case": copy.deepcopy(candidate)}
    if entries and target == entries[-1]["case"]["attempt"]:
        if item != entries[-1]:
            raise ValueError("failed-attempt history observation changed")
        return existing
    result = copy.deepcopy(existing)
    result[KEY] = [copy.deepcopy(entry) for entry in entries] + [item]
    validate(result)
    return result
