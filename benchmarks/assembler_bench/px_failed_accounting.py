"""Display resource use of terminal failed attempts, never comparable results."""
import copy
import hashlib
import json
import math
import re

from benchmarks.kernel_accounting.public import values
from .metric_catalog_kernel import catalog

KEY = "failed_attempt_kernel"
SCHEMA = "ivanka.px.failed-attempt-kernel.v1"
HISTORY_KEY = "previous_failed_attempts"
HISTORY_SCHEMA = "ivanka.px.failed-attempt-history.v1"
IDENTITY = ("cohort", "canonical_alias", "canonical_manifest_sha256",
            "reference_panel_sha256", "score_origin", "input_sha256",
            "source_commit", "adapter_commit", "image_sha256")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def observation(receipt):
    """Extract validated numerics from the immutable, index-bound receipt."""
    record = receipt.get("kernel_accounting")
    if receipt.get("outcome") != "failure" or not isinstance(record, dict):
        return None
    measured = values(record)
    if not measured:
        return None
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    result = {"schema": SCHEMA, "accounting_sha256": hashlib.sha256(raw).hexdigest(),
              "values": measured}
    validate(result, "failure")
    return result


def validate(record, outcome):
    if (outcome != "failure" or not isinstance(record, dict)
            or set(record) != {"schema", "accounting_sha256", "values"}
            or record["schema"] != SCHEMA
            or not re.fullmatch("[0-9a-f]{64}", record["accounting_sha256"])
            or not isinstance(record["values"], dict) or not record["values"]
            or set(record["values"]) - set(catalog())
            or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0
                   for v in record["values"].values())):
        raise ValueError("invalid failed-attempt kernel observation")


def extend(existing, candidate):
    """Only attach the new field; an existing public observation is immutable."""
    if KEY not in candidate:
        return False
    validate(candidate[KEY], candidate.get("outcome"))
    if KEY in existing:
        if existing[KEY] != candidate[KEY]:
            raise ValueError("failed-attempt kernel observation changed")
        return False
    if existing != {k: v for k, v in candidate.items() if k != KEY}:
        raise ValueError("failed-attempt evidence differs from published case")
    existing[KEY] = candidate[KEY]
    return True


def history(case):
    """Return the preserved earlier failed attempts of one canonical arm."""
    entries = case.get(HISTORY_KEY)
    return [] if entries is None else entries


def validate_history(case):
    """Check that an attempt chain keeps every earlier failure exact."""
    entries = case.get(HISTORY_KEY)
    if entries is None:
        return
    attempt = case.get("attempt")
    if (KEY not in case or case.get("outcome") != "failure"
            or type(attempt) is not int or attempt < 2
            or not isinstance(entries, list) or not entries):
        raise ValueError("invalid failed-attempt history")
    seen = set()
    for entry in entries:
        if (not isinstance(entry, dict)
                or set(entry) != {"schema", "attempt", "receipt_sha256", "case"}
                or entry.get("schema") != HISTORY_SCHEMA
                or type(entry.get("attempt")) is not int
                or entry["attempt"] < 1 or entry["attempt"] >= attempt
                or entry["attempt"] in seen
                or not isinstance(entry.get("receipt_sha256"), str)
                or SHA256.fullmatch(entry["receipt_sha256"]) is None):
            raise ValueError("invalid failed-attempt history")
        seen.add(entry["attempt"])
        prior = entry.get("case")
        if (not isinstance(prior, dict)
                or prior.get("outcome") != "failure"
                or prior.get("score") is not None
                or not prior.get("failure_reason")
                or prior.get("attempt") != entry["attempt"]
                or HISTORY_KEY in prior
                or any(prior.get(k) != case.get(k) for k in IDENTITY)):
            raise ValueError("failed-attempt history identity differs")
        if KEY in prior:
            validate(prior[KEY], "failure")


def _attempt_receipt(root, arm, attempt):
    """Read the preserved receipt of one earlier attempt of the same arm."""
    from . import px_cohort_scheduler as sched
    path = sched.attempt_path(root, arm, attempt)
    if not path.is_file():
        return None, None
    prior = json.loads(path.read_bytes())
    identity = ("tool_id", "cohort", "alias", "input_sha256", "source_commit",
                "adapter_commit", "image_sha256")
    if (prior.get("outcome") != "failure"
            or prior.get("attempt") != attempt
            or any(prior.get(key) != arm.get(key) for key in identity)):
        raise ValueError("preserved failed attempt receipt differs from arm")
    return path, prior


def verify_history(root, arm, case):
    """Re-prove every preserved attempt from its immutable receipt file."""
    validate_history(case)
    from . import px_cohort_scheduler as sched
    for entry in history(case):
        path, prior = _attempt_receipt(root, arm, entry["attempt"])
        nested = entry["case"]
        if (path is None
                or entry["receipt_sha256"] != sched.sha256_file(path)
                or prior.get("failure_reason") != nested.get("failure_reason")
                or prior.get("output_sha256") != nested.get("output_sha256")
                or observation(prior) != nested.get(KEY)):
            raise ValueError("preserved failed attempt differs from receipt")


def preserve(root, arm, existing, candidate):
    """Keep a published failure verbatim while adopting its authorized retry.

    Only the canonical row advances to the later attempt; the earlier public
    case, including its kernel observation, survives under HISTORY_KEY. Return
    None when the pair is not such a transition so callers keep refusing.
    """
    if (existing.get("outcome") != "failure"
            or candidate.get("outcome") != "failure"
            or candidate.get(KEY) is None):
        return None
    entries = candidate.get(HISTORY_KEY)
    attempt = existing.get("attempt")
    if type(attempt) is not int or not isinstance(entries, list):
        return None
    matches = [entry for entry in entries
               if isinstance(entry, dict) and entry.get("attempt") == attempt]
    if len(matches) != 1:
        return None
    path, prior = _attempt_receipt(root, arm, attempt)
    if path is None:
        return None
    entry = matches[0]
    from . import px_cohort_scheduler as sched
    if (prior.get("failure_reason") != existing.get("failure_reason")
            or prior.get("output_sha256") != existing.get("output_sha256")
            or observation(prior) != existing.get(KEY)
            or entry.get("receipt_sha256") != sched.sha256_file(path)):
        raise ValueError("published failed attempt differs from preserved receipt")
    result = dict(candidate)
    result[HISTORY_KEY] = [
        dict(item, case=copy.deepcopy(existing)) if item is entry else item
        for item in entries]
    validate_history(result)
    return result


def verify_existing(root, arm, existing, candidate):
    """Idempotence: the published chain still matches its receipts."""
    if HISTORY_KEY not in existing:
        return False
    bare = {key: value for key, value in existing.items()
            if key != HISTORY_KEY}
    if bare != candidate:
        return False
    verify_history(root, arm, existing)
    return True


def archive_binding(old, expected):
    """Reattach an archived earlier attempt to its preserved history."""
    entries = expected.get(HISTORY_KEY)
    if not isinstance(entries, list):
        return None
    validate_history(expected)
    for position, entry in enumerate(entries):
        prior = entry["case"]
        if prior == old:
            return expected
        if (old.get("attempt") == entry["attempt"]
                and old.get("outcome") == "failure"
                and old.get(KEY) == prior.get(KEY)
                and all(old.get(key) == expected.get(key) for key in IDENTITY)):
            result = dict(expected)
            result[HISTORY_KEY] = [
                dict(item, case=copy.deepcopy(old)) if index == position else item
                for index, item in enumerate(entries)]
            validate_history(result)
            return result
    return None
