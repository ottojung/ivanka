"""Explicit one-time retry authorization for exhausted PX infrastructure arms.

The ordinary two-attempt infrastructure budget stays fixed. Under Intent 025
an arm whose grants end in harness faults is issued again on the same terms,
at most five grants in total. Attempt 3 keeps the original v1 authorization;
attempts 4 and 5 use v2 chain documents that bind the prior consumed
authorization, its dispatch marker, its terminal receipt and every preserved
attempt. A newer grant supersedes an older one for dispatch only: the older
files stay byte-identical as history for receipt verification.

Every grant is single-issuance. An exclusive, fsynced dispatch marker is
written before any process is spawned, so an interrupted dispatch can never be
re-run against the same authorization. This module only reads PX evidence and
writes authorization/marker files; it never launches a process or edits a
receipt, checkpoint, registry or result.
"""
import hashlib
import json
import os
from pathlib import Path

from . import px_cohort_scheduler as sched
from . import px_guard_source as guard_source
from . import px_missing_history

SCHEMA = "ivanka.px.retry.authorization.v1"
DISPATCH_SCHEMA = "ivanka.px.retry.dispatch.v1"
SCHEMA_V2 = "ivanka.px.retry.authorization.v2"
DISPATCH_SCHEMA_V2 = "ivanka.px.retry.dispatch.v2"
# Kept as the reviewed commit identity; the source digest below is what the
# authorization actually verifies at run time.
GUARD_COMMIT = guard_source.GUARD_COMMIT
EXTRA_ATTEMPT = sched.MAX_INFRA_ATTEMPTS + 1
MAX_GRANTS = sched.MAX_GRANTS
PROCEDURE = {"intent": "025", "max_grants": MAX_GRANTS}
_FIELDS = ("tool_id", "cohort", "alias", "input_sha256", "source_commit",
           "adapter_commit", "image_sha256")


def _json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _fsync_dir(path):
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def authorization_path(root, arm):
    return Path(root) / "authorizations" / (sched.receipt_id(arm) + ".json")


def dispatch_path(root, arm):
    """The durable, exclusive one-shot consumption marker for this arm."""
    return authorization_path(root, arm).with_name(
        sched.receipt_id(arm) + ".dispatched.json")


def authorization_path_for(root, arm, attempt):
    """The authorization file for one grant of the Intent 025 procedure."""
    base = authorization_path(root, arm)
    if attempt == EXTRA_ATTEMPT:
        return base
    if attempt not in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2):
        raise ValueError("retry attempt is outside the procedure bound")
    return base.with_name(base.stem + f".attempt-{attempt:03d}.json")


def dispatch_path_for(root, arm, attempt):
    path = authorization_path_for(root, arm, attempt)
    return path.with_name(path.name[:-5] + ".dispatched.json")


def arm_identity(arm):
    """Copy only the canonical identity fields; reject incomplete callers."""
    if not isinstance(arm, dict) or any(key not in arm for key in _FIELDS):
        raise ValueError("retry arm lacks canonical identity")
    return {key: arm[key] for key in _FIELDS}


def _prior_receipt(root, arm, indexed=None):
    """Read the v1 prior receipt bytes without a recursive verification.

    The preserved attempt is used rather than the canonical receipt because the
    canonical entry advances once the authorized attempt runs. The recorded
    digest is the stable anchor before and after that dispatch; a fresh
    authorization must match the live receipt index as well.
    """
    identifier = sched.receipt_id(arm)
    path = sched.attempt_path(root, arm, sched.MAX_INFRA_ATTEMPTS)
    if not path.is_file():
        raise ValueError("no indexed prior receipt to authorize")
    blob = path.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if indexed is None:
        indexed = sched._load_index(root).get(identifier)
    if not isinstance(indexed, str):
        raise ValueError("no indexed prior receipt to authorize")
    if digest != indexed:
        raise ValueError("indexed receipt bytes changed")
    data = json.loads(blob)
    if (data.get("schema") != sched.RECEIPT_SCHEMA
            or data.get("terminal") is not True):
        raise ValueError("indexed receipt is not terminal")
    identity = arm_identity(arm)
    if any(data.get(key) != value for key, value in identity.items()):
        raise ValueError("indexed receipt identity drift")
    return data, indexed


def _preserved_attempts(root, arm, through=sched.MAX_INFRA_ATTEMPTS):
    """Digest and validate every preserved infrastructure-failure attempt.

    Binding only the last receipt would let an earlier preserved attempt drift
    without invalidating the authorization, so the digest of each attempt is
    returned and included in the canonical binding. Every grant of the chain
    is bound, up to the last attempt before the authorized one.
    """
    identity = arm_identity(arm)
    digests = {}
    for attempt in range(1, through + 1):
        path = sched.attempt_path(root, arm, attempt)
        if not path.is_file():
            # One authenticated retirement of unscored intermediate tables
            # contributes no digest, but only while its record still pins the
            # preserved next attempt's exact bytes. Anything else refuses.
            if px_missing_history.proof(root, arm, attempt) is not None:
                continue
            raise ValueError("preserved attempt receipt is missing")
        blob = path.read_bytes()
        data = json.loads(blob)
        if (data.get("schema") != sched.RECEIPT_SCHEMA
                or data.get("attempt") != attempt
                or data.get("terminal") is not True
                or any(data.get(key) != value
                       for key, value in identity.items())):
            raise ValueError("preserved attempt receipt drift")
        if (data.get("outcome") != "failure"
                or data.get("failure_reason")
                not in sched.INFRASTRUCTURE_FAILURE_REASONS):
            raise ValueError("preserved attempt is not an infrastructure failure")
        digests[str(attempt)] = hashlib.sha256(blob).hexdigest()
    return digests


_GUARD_FIELDS = ("guard_commit", "guard_control_source_sha256",
                 "guard_identity_sha256", "reserve_origin_commit",
                 "guard_source_sha256", "guard_stack_sha256")


def _live_guard_fields():
    # Re-derive both service identities instead of trusting a constant. The
    # guard stack digest map is the leaf of the reviewed manifest chain.
    guard = guard_source.verify()
    return {"guard_commit": GUARD_COMMIT,
            "guard_control_source_sha256": guard_source.CONTROL_RETRY_SHA256,
            "guard_identity_sha256": guard_source.IDENTITY_SHA256,
            "reserve_origin_commit": guard_source.RESERVE_COMMIT,
            "guard_source_sha256": guard[guard_source.RESERVE_SOURCE],
            "guard_stack_sha256": guard}


def _recorded_guard_fields(record):
    """Preserve the guard identity recorded by an already consumed grant.

    This is not a new trust anchor: the authorization self-digest covers these
    exact fields and the durable dispatch marker binds that digest. It is used
    only for spent readback, never to make a grant available or consume it.
    """
    fields = {key: record.get(key) for key in _GUARD_FIELDS}
    stack = fields["guard_stack_sha256"]
    if (any(not isinstance(fields[key], str) or not fields[key]
            for key in _GUARD_FIELDS if key != "guard_stack_sha256")
            or not isinstance(stack, dict) or not stack
            or any(not isinstance(k, str) or not isinstance(v, str)
                   or not v for k, v in stack.items())):
        raise ValueError("retry authorization historical guard binding is incomplete")
    return fields


def binding(root, arm, prior_digest=None, *, guard_fields=None):
    """Build the canonical v1 binding for an exhausted infrastructure arm.

    ``guard_fields`` reconstructs the historical binding of an already
    consumed authorization. Live authorization always re-derives the current
    deployed guard source; only spent readback supplies recorded fields.
    """
    receipt, digest = _prior_receipt(root, arm, prior_digest)
    if (receipt.get("outcome") != "failure"
            or receipt.get("failure_reason")
            not in sched.INFRASTRUCTURE_FAILURE_REASONS
            or receipt.get("attempt") != sched.MAX_INFRA_ATTEMPTS):
        raise ValueError("only exhausted infrastructure failure may be authorized")
    preserved = _preserved_attempts(root, arm)
    fields = _live_guard_fields() if guard_fields is None else guard_fields
    return {"schema": SCHEMA, "arm": arm_identity(arm),
            "prior_receipt_sha256": digest,
            "preserved_attempt_sha256": preserved,
            **fields,
            "extra_attempt": EXTRA_ATTEMPT}


def authorize(root, arm):
    """Create the single v1 authorization, or re-verify an identical repeat."""
    bind = binding(root, arm)
    digest = hashlib.sha256(_json_bytes(bind)).hexdigest()
    payload = _json_bytes(dict(bind, authorization_sha256=digest))
    path = authorization_path(root, arm)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if path.read_bytes() != payload:
            raise ValueError("retry authorization already exists for another binding")
    _fsync_dir(path.parent)
    return path, digest


def _verified_record(root, arm, *, live_guard=True):
    """Verify v1 authorization bytes against live evidence; None when absent.

    ``live_guard=False`` is spent readback: the guard identity recorded in the
    consumed authorization is preserved while arm identity, the prior receipt
    and every preserved attempt receipt are still re-derived from live PX
    evidence. It never reads the deployed guard source, so a later guard
    upgrade cannot invalidate an attempt-3 receipt dispatched under the old
    one. Availability and consumption still require the live guard.
    """
    path = authorization_path(root, arm)
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("retry authorization is unreadable") from exc
    if not isinstance(record, dict):
        raise ValueError("retry authorization does not bind this arm")
    fields = None if live_guard else _recorded_guard_fields(record)
    bind = binding(root, arm, record.get("prior_receipt_sha256"),
                   guard_fields=fields)
    digest = hashlib.sha256(_json_bytes(bind)).hexdigest()
    if (record.get("schema") != SCHEMA
            or record.get("authorization_sha256") != digest
            or any(record.get(key) != value for key, value in bind.items())):
        raise ValueError("retry authorization does not bind this arm")
    return record


def _v2_paths(root, arm):
    """Every v2 file for this arm, authorization and marker alike."""
    return [path(root, arm, attempt)
            for attempt in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2)
            for path in (authorization_path_for, dispatch_path_for)]


def verify(root, arm):
    """Return the still-available v1 authorization, or None.

    A v2 authorization supersedes the v1 grant for dispatch, so the v1 entry
    point reports nothing available as soon as any v2 file exists. The v1
    documents remain valid history for spent readback.
    """
    if any(path.exists() for path in _v2_paths(root, arm)):
        return None
    if dispatch_path(root, arm).exists():
        # A consumed grant is never available again. Check the durable marker
        # before live guard verification so a later guard upgrade cannot make
        # an already consumed arm raise instead of reporting it spent.
        return None
    return _verified_record(root, arm)


def claim(root, arm):
    """Consume the one-shot v1 authorization before a process is spawned.

    The exclusive create is fsynced before returning, so a dispatched arm that
    is interrupted before recording a receipt can never be dispatched again
    under the same authorization. A changed or duplicated marker fails closed.
    """
    path = dispatch_path(root, arm)
    if path.exists():
        raise ValueError("retry authorization was already consumed")
    record = verify(root, arm)
    if record is None:
        raise ValueError("retry authorization is not available")
    payload = _json_bytes({
        "schema": DISPATCH_SCHEMA,
        "authorization_sha256": record["authorization_sha256"],
        "extra_attempt": EXTRA_ATTEMPT,
    })
    try:
        with path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError as exc:
        raise ValueError("retry authorization was already consumed") from exc
    _fsync_dir(path.parent)
    return path


def verify_spent(root, arm):
    """Return the v1 authorization only when consumed by its dispatch.

    A terminal extra-attempt receipt is valid only if the dispatch was claimed
    first; this distinguishes an authorized run from a receipt written without
    pre-spawn consumption. The guard identity is the historical one recorded by
    the consumed authorization, not the currently deployed guard.
    """
    record = _verified_record(root, arm, live_guard=False)
    if record is None:
        return None
    path = dispatch_path(root, arm)
    if not path.is_file():
        return None
    try:
        marker = json.loads(path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("retry dispatch marker is unreadable") from exc
    if (not isinstance(marker, dict)
            or path.read_bytes() != _json_bytes(marker)
            or marker.get("schema") != DISPATCH_SCHEMA
            or marker.get("authorization_sha256") != record["authorization_sha256"]
            or marker.get("extra_attempt") != EXTRA_ATTEMPT):
        raise ValueError("retry dispatch marker does not bind authorization")
    return record


def _classify(receipt):
    """Outcome class of one grant from that grant's own sealed receipt."""
    if not isinstance(receipt, dict) or receipt.get("terminal") is not True:
        return "harness_fault"
    if receipt.get("outcome") == "success":
        return "measured"
    reason = receipt.get("failure_reason")
    if (receipt.get("outcome") == "failure"
            and reason in sched.INFRASTRUCTURE_FAILURE_REASONS):
        return "harness_fault"
    if (receipt.get("outcome") == "failure"
            and reason in sched.FAILURE_REASONS):
        return "assembler_failure"
    return "unproven"


def _prior_receipt_bytes(root, arm, attempt, recorded=None):
    """Exact prior receipt bytes for a v2 binding.

    A fresh mint reads the canonical indexed receipt. Historical readback
    matches the recorded digest against the preserved attempt first, so a
    later canonical attempt cannot invalidate an older chain document.
    """
    canonical = sched.receipt_path(root, arm)
    if recorded is None:
        if not canonical.is_file():
            raise ValueError("no indexed prior receipt to authorize")
        blob = canonical.read_bytes()
        digest = hashlib.sha256(blob).hexdigest()
        indexed = sched._load_index(root).get(sched.receipt_id(arm))
        if not isinstance(indexed, str):
            raise ValueError("no indexed prior receipt to authorize")
        if digest != indexed:
            raise ValueError("indexed receipt bytes changed")
    else:
        digest = recorded
        blob = None
        for path in (sched.attempt_path(root, arm, attempt), canonical):
            if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
                blob = path.read_bytes()
                break
        if blob is None:
            raise ValueError("prior receipt drift")
    try:
        data = json.loads(blob)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("prior receipt is unreadable") from exc
    identity = arm_identity(arm)
    if (not isinstance(data, dict)
            or data.get("attempt", 1) != attempt
            or any(data.get(key) != value for key, value in identity.items())):
        raise ValueError("prior receipt identity drift")
    return data, digest


def _spent_grant(root, arm, attempt):
    """Verify one consumed extra grant and return its chain record."""
    if attempt == EXTRA_ATTEMPT:
        record = verify_spent(root, arm)
    else:
        record = verify_spent_attempt(root, arm, attempt)
    if record is None:
        raise ValueError("prior extra grant does not bind")
    receipt_path = sched.attempt_path(root, arm, attempt)
    if not receipt_path.is_file():
        raise ValueError("prior extra grant has no terminal receipt")
    try:
        receipt = json.loads(receipt_path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("prior extra grant receipt is unreadable") from exc
    if _classify(receipt) != "harness_fault":
        raise ValueError("prior extra grant is not a harness fault")
    return {"attempt": attempt,
            "authorization_sha256": record["authorization_sha256"],
            "authorization_file_sha256": _sha256(
                authorization_path_for(root, arm, attempt)),
            "dispatch_file_sha256": _sha256(
                dispatch_path_for(root, arm, attempt)),
            "receipt_sha256": _sha256(receipt_path)}


def _binding_for(root, arm, attempt, *, prior_digest=None, guard_fields=None):
    """Canonical v2 binding for the grant that authorizes ``attempt``."""
    if attempt not in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2):
        raise ValueError("retry authorization attempt is outside the v2 chain")
    prior_attempt = attempt - 1
    receipt, digest = _prior_receipt_bytes(root, arm, prior_attempt, prior_digest)
    if _classify(receipt) != "harness_fault":
        raise ValueError("only a harness fault may be authorized")
    if prior_digest is None:
        # A fresh mint never races an interrupted publication of the very
        # attempt it authorizes, and a newer grant makes this one unavailable.
        next_receipt = sched.attempt_path(root, arm, attempt)
        if next_receipt.exists() or next_receipt.is_symlink():
            raise ValueError("next PX attempt already has a preserved receipt")
        for later in range(attempt + 1, MAX_GRANTS + 1):
            if (authorization_path_for(root, arm, later).exists()
                    or dispatch_path_for(root, arm, later).exists()):
                raise ValueError(
                    "retry authorization already exists for another binding")
    preserved = _preserved_attempts(root, arm, prior_attempt)
    chain = [_spent_grant(root, arm, grant)
             for grant in range(EXTRA_ATTEMPT, prior_attempt + 1)]
    fields = _live_guard_fields() if guard_fields is None else guard_fields
    return {"schema": SCHEMA_V2, "arm": arm_identity(arm), "attempt": attempt,
            "procedure": dict(PROCEDURE),
            "prior_receipt_sha256": digest,
            "preserved_attempt_sha256": preserved,
            "prior_extra_grants": chain, **fields}


def _authorize_v2(root, arm, attempt):
    bind = _binding_for(root, arm, attempt)
    digest = hashlib.sha256(_json_bytes(bind)).hexdigest()
    payload = _json_bytes(dict(bind, authorization_sha256=digest))
    path = authorization_path_for(root, arm, attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if path.read_bytes() != payload:
            raise ValueError("retry authorization already exists for another binding")
    _fsync_dir(path.parent)
    return path, digest


def authorize_next(root, arm):
    """Mint exactly the next lawful grant of the Intent 025 procedure.

    Attempt 3 remains the v1 authorization. Attempts 4 and 5 are v2 chain
    documents. The call is idempotent for an identical binding and refuses
    anything that is not a sealed harness fault.
    """
    receipt = sched.verify_receipt(root, arm)
    if receipt is None:
        raise ValueError("no next PX attempt may be authorized")
    attempt = receipt.get("attempt", 1)
    if attempt >= MAX_GRANTS:
        raise ValueError("procedure grant bound reached")
    if attempt < 2:
        raise ValueError("no next PX attempt may be authorized")
    if _classify(receipt) != "harness_fault":
        raise ValueError("only a harness fault may be authorized")
    if attempt == 2:
        return authorize(root, arm)
    return _authorize_v2(root, arm, attempt + 1)


def _verified_record_v2(root, arm, attempt, *, live_guard=True):
    path = authorization_path_for(root, arm, attempt)
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("retry authorization is unreadable") from exc
    if not isinstance(record, dict):
        raise ValueError("retry authorization does not bind this arm")
    recorded = record.get("prior_receipt_sha256")
    if not isinstance(recorded, str) or not sched.SHA256.fullmatch(recorded):
        raise ValueError("retry authorization does not bind this arm")
    fields = None if live_guard else _recorded_guard_fields(record)
    bind = _binding_for(root, arm, attempt,
                        prior_digest=recorded,
                        guard_fields=fields)
    digest = hashlib.sha256(_json_bytes(bind)).hexdigest()
    if (record.get("schema") != SCHEMA_V2
            or record.get("authorization_sha256") != digest
            or any(record.get(key) != value for key, value in bind.items())):
        raise ValueError("retry authorization does not bind this arm")
    return record


def verify_for_attempt(root, arm, attempt):
    """Return the still-available grant for one attempt, or None."""
    if attempt == EXTRA_ATTEMPT:
        return verify(root, arm)
    if attempt not in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2):
        raise ValueError("retry attempt is outside the procedure bound")
    if dispatch_path_for(root, arm, attempt).exists():
        return None
    if attempt < MAX_GRANTS and authorization_path_for(
            root, arm, attempt + 1).exists():
        # A newer grant supersedes this one for dispatch.
        return None
    return _verified_record_v2(root, arm, attempt, live_guard=True)


def verify_next(root, arm):
    """Return the next available grant, or None when none is lawful."""
    receipt = None
    if sched.receipt_path(root, arm).is_file():
        receipt = sched.verify_receipt(root, arm)
    attempt = 2 if receipt is None else receipt.get("attempt", 1)
    if attempt < 2 or attempt >= MAX_GRANTS:
        return None
    if dispatch_path_for(root, arm, attempt + 1).exists():
        return None
    return verify_for_attempt(root, arm, attempt + 1)


def claim_attempt(root, arm, attempt):
    """Consume one grant durably before its process is spawned."""
    if attempt == EXTRA_ATTEMPT:
        return claim(root, arm)
    if attempt not in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2):
        raise ValueError("retry attempt is outside the procedure bound")
    path = dispatch_path_for(root, arm, attempt)
    if path.exists():
        raise ValueError("retry authorization was already consumed")
    record = verify_for_attempt(root, arm, attempt)
    if record is None:
        raise ValueError("retry authorization is not available")
    prior = dispatch_path_for(root, arm, attempt - 1)
    if not prior.is_file():
        raise ValueError("prior extra grant was not consumed")
    payload = _json_bytes({
        "schema": DISPATCH_SCHEMA_V2,
        "attempt": attempt,
        "authorization_sha256": record["authorization_sha256"],
        "authorization_file_sha256": _sha256(
            authorization_path_for(root, arm, attempt)),
        "prior_dispatch_file_sha256": _sha256(prior),
    })
    try:
        with path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError as exc:
        raise ValueError("retry authorization was already consumed") from exc
    _fsync_dir(path.parent)
    return path


def verify_spent_attempt(root, arm, attempt):
    """Return a consumed grant only when its exact v2 marker binds it."""
    if attempt == EXTRA_ATTEMPT:
        return verify_spent(root, arm)
    if attempt not in (EXTRA_ATTEMPT + 1, EXTRA_ATTEMPT + 2):
        raise ValueError("retry attempt is outside the procedure bound")
    record = _verified_record_v2(root, arm, attempt, live_guard=False)
    if record is None:
        return None
    path = dispatch_path_for(root, arm, attempt)
    if not path.is_file():
        return None
    try:
        marker = json.loads(path.read_bytes())
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("retry dispatch marker is unreadable") from exc
    prior = dispatch_path_for(root, arm, attempt - 1)
    if (not isinstance(marker, dict)
            or path.read_bytes() != _json_bytes(marker)
            or marker.get("schema") != DISPATCH_SCHEMA_V2
            or marker.get("attempt") != attempt
            or marker.get("authorization_sha256") != record["authorization_sha256"]
            or marker.get("authorization_file_sha256") != _sha256(
                authorization_path_for(root, arm, attempt))
            or marker.get("prior_dispatch_file_sha256") != _sha256(prior)):
        raise ValueError("retry dispatch marker does not bind authorization")
    return record


def verify_spent_for_receipt(root, arm, receipt):
    """Verify the consumed grant that produced a canonical receipt.

    Returns None below the first extra attempt. The caller compares the
    returned digest with the public evidence when it needs exact binding.
    """
    attempt = receipt.get("attempt", 1) if isinstance(receipt, dict) else 1
    if type(attempt) is not int or attempt < EXTRA_ATTEMPT:
        return None
    return verify_spent_attempt(root, arm, attempt)


def pinned_by_chain(root, arm, attempt):
    """Whether a later extra grant still binds this attempt as history."""
    if type(attempt) is not int or attempt < EXTRA_ATTEMPT:
        return False
    for later in range(attempt + 1, MAX_GRANTS + 1):
        if (authorization_path_for(root, arm, later).exists()
                or dispatch_path_for(root, arm, later).exists()):
            return True
    return False
