"""Quarantine reader for torn interleaved watchdog-evidence lines.

A crashed or raced append can glue two records onto one journal line: a
truncated prefix (a partial canonical observation whose bytes were never
durably completed) immediately followed by a complete canonical observation.
The prefix is unique partial evidence: completing it by invention would be
fabrication, and deleting it would destroy evidence. This module detects
only that exact shape, quarantines the prefix as an explicit fail-closed
marker, and preserves the complete suffix as an ordinary valid event.

Nothing here repairs, rewrites, deletes or completes shared history. The
quarantined fragment stays excluded from every success computation and
remains auditable through the returned marker and quarantine_report().
Any other malformed line still fails closed with journal_unreadable.
"""
import hashlib
import json
import math
import re

from .errors import GuardExceeded

SCHEMA = "ivanka.watchdog-evidence.v1"
EVIDENCE_NAME = ".watchdog-evidence.jsonl"
CID = re.compile(r"[0-9a-f]{64}\Z")
_ACTION_START = b'{"action": '
_ACTION_RE = re.compile(rb'^\{"action": "([A-Za-z_]+)"')
_AT_UTC_RE = re.compile(rb'"at_utc": ([0-9]+(?:\.[0-9]+)?)')
_CID_RE = re.compile(rb'"cid": ("[0-9a-f]{64}"|null)')


def _finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def split_interleaved(line):
    """Split one glued line into (prefix, suffix) or raise GuardExceeded.

    The exact recognized shape: the line holds exactly one embedded record
    start after index 0, the prefix alone is not valid JSON, the suffix is a
    complete canonical event, and the prefix carries a finite at_utc no later
    than the suffix timestamp. Anything else is unknown damage.
    """
    if not isinstance(line, (bytes, bytearray)):
        raise GuardExceeded("journal_unreadable")
    raw = bytes(line)
    first = raw.find(_ACTION_START, 1)
    if first <= 0:
        raise GuardExceeded("journal_unreadable")
    if raw.find(_ACTION_START, first + 1) != -1:
        raise GuardExceeded("journal_unreadable")
    prefix, suffix = raw[:first], raw[first:]
    try:
        json.loads(prefix)
    except ValueError:
        pass
    else:
        raise GuardExceeded("journal_unreadable")
    if not _ACTION_RE.match(prefix):
        raise GuardExceeded("journal_unreadable")
    at = _AT_UTC_RE.search(prefix)
    if at is None:
        raise GuardExceeded("journal_unreadable")
    try:
        prefix_at = float(at.group(1))
    except ValueError as exc:
        raise GuardExceeded("journal_unreadable") from exc
    if not _finite(prefix_at):
        raise GuardExceeded("journal_unreadable")
    try:
        following = json.loads(suffix)
    except ValueError as exc:
        raise GuardExceeded("journal_unreadable") from exc
    if (not isinstance(following, dict) or following.get("schema") != SCHEMA
            or json.dumps(following, sort_keys=True, default=str).encode() != suffix
            or not _finite(following.get("at_utc"))):
        raise GuardExceeded("journal_unreadable")
    if prefix_at > following["at_utc"]:
        raise GuardExceeded("journal_unreadable")
    return prefix, prefix_at, following


def quarantine_marker(prefix, prefix_at, raw):
    """Build the explicit fail-closed marker for one quarantined prefix.

    The marker is never a success: result fail_closed, worker unattributed,
    action/cid taken only when fully present in the durable prefix bytes.
    """
    action_match = _ACTION_RE.match(prefix)
    cid_match = _CID_RE.search(prefix)
    return {
        "schema": SCHEMA,
        "worker": None,
        "result": "fail_closed",
        "reason": "interrupted_evidence_write",
        "action": action_match.group(1).decode() if action_match else "unknown",
        "at_utc": prefix_at,
        "cid": (cid_match.group(1).decode().strip('"')
                if cid_match and cid_match.group(1) != b"null" else None),
        "raw_line_sha256": hashlib.sha256(bytes(raw)).hexdigest(),
        "partial_record_sha256": hashlib.sha256(bytes(prefix)).hexdigest(),
        "recovered_from_partial_write": True,
        "quarantined": True,
        "unattributed": True,
    }


def recover_interleaved(root, line, events):
    """Quarantine one torn interleave; never accept arbitrary damage.

    The marker stays unattributed (worker None, fail_closed) even when the
    durable prefix bytes name a CID owned by a known lease: a truncated
    fragment cannot prove whose observation it was, so it is never bound
    to any worker and can never count as any lease's success. The complete
    suffix is preserved as an ordinary valid event. The shared journal is
    never modified. `events` is accepted for call-signature uniformity
    with the other recovery paths and for future collision auditing.
    """
    del root, events
    prefix, prefix_at, following = split_interleaved(line)
    marker = quarantine_marker(prefix, prefix_at, line)
    if isinstance(marker.get("cid"), str) and not CID.fullmatch(marker["cid"]):
        raise GuardExceeded("journal_unreadable")
    return [marker, following]


def quarantine_report(root):
    """List quarantined interleaved lines without mutating shared history.

    Returns one entry per recognized torn line: line number, timestamps,
    action, CID (when fully present) and hashes. Unrecognized damage raises
    journal_unreadable instead of being silently skipped.
    """
    from . import watchdog_frontier

    raw = watchdog_frontier.raw_journal(root)
    report = []
    for number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            watchdog_frontier.complete(line)
            continue
        except GuardExceeded:
            pass
        from . import lease
        prefix, prefix_at, following = split_interleaved(line)
        marker = quarantine_marker(prefix, prefix_at, line)
        # The fragment must be quarantinable under the same rules as the
        # admission reader; otherwise report the line as unrecoverable.
        recover_interleaved(root, line, lease.events(root))
        report.append({
            "line": number,
            "action": marker["action"],
            "at_utc": marker["at_utc"],
            "cid": marker["cid"],
            "suffix_action": following.get("action"),
            "suffix_at_utc": following.get("at_utc"),
            "suffix_worker": following.get("worker"),
            "raw_line_sha256": marker["raw_line_sha256"],
            "partial_record_sha256": marker["partial_record_sha256"],
        })
    return report


def quarantined_markers(table):
    """Return only the quarantined fail-closed markers of a read table."""
    return [event for event in table
            if event.get("recovered_from_partial_write") and event.get("quarantined")]


def valid_events(table):
    """Return the table without quarantined fragments (never successes)."""
    return [event for event in table
            if not (event.get("recovered_from_partial_write") and event.get("quarantined"))]
