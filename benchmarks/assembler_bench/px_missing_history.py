"""Bounded readback of one authenticated missing-attempt retirement.

``px_unbound_archive_gc`` may delete only the known intermediate tables of an
earlier failed attempt. Before deleting anything it records the exact archive,
the missing receipt path and the canonical receipt digest in an immutable
ledger under ``state/missing-history-retirements``. This module reads that
record back as one piece of retry-chain evidence; it never recovers, rewrites
or invents the missing receipt.

The record is usable only while the preserved next attempt still hashes to the
recorded canonical digest. A canonical retry receipt can only be published
from a prior infrastructure failure (the writer preserves that prior receipt
first), so the missing attempt had no counted outcome. The caller still
validates the next attempt's identity, outcome and whole retry chain: an
absent, unreadable or disagreeing record leaves the ordinary
``MissingRetryHistory`` refusal exactly in place.
"""
import hashlib
import json
import os
import stat
from pathlib import Path

SCHEMA = "ivanka.px.unbound-intermediates-retirement.v1"
DISPOSITION = "delete-unscored-intermediate-tables"
INTERMEDIATES = frozenset({
    "g2p.csv", "g2p_aligned.csv", "g2p_summary.csv", "merge_lengths.csv",
    "merged_contigs.csv", "read_entropy.csv", "read_summary.csv",
})
MAX_BYTES = 64 * 1024


def _sched():
    from . import px_cohort_scheduler
    return px_cohort_scheduler


def receipt_relative(arm, attempt):
    """The exact preserved receipt path a retirement must name."""
    return ("receipts/attempts/"
            + _sched().receipt_id(arm) + f".attempt-{attempt:03d}.json")


def archive_relative(arm, attempt):
    """The exact scratch-only archive the retirement was written for."""
    return ("outputs/attempts/"
            + f"{arm['tool_id']}-{arm['alias']}.attempt-{attempt:03d}")


def marker_path(root, arm, attempt):
    """The one immutable ledger record for this arm and missing attempt."""
    name = f"{arm['tool_id']}-{arm['alias']}.attempt-{attempt:03d}.json"
    return Path(root) / "state" / "missing-history-retirements" / name


def _read(path):
    """Bounded exact bytes of a regular, non-symlink ledger record."""
    if path.is_symlink():
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            return None
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            raw = stream.read(MAX_BYTES + 1)
        named = path.lstat()
    except OSError:
        return None
    finally:
        if fd >= 0:
            os.close(fd)
    if (len(raw) != info.st_size or not stat.S_ISREG(named.st_mode)
            or (named.st_dev, named.st_ino, named.st_size)
            != (info.st_dev, info.st_ino, info.st_size)):
        return None
    return raw


def _valid_digest(value):
    return (isinstance(value, str)
            and _sched().SHA256.fullmatch(value) is not None)


def proof(root, arm, attempt):
    """The validated retirement record, or None when it proves nothing.

    Every disagreement is a refusal, never a partial adoption: the caller
    falls back to its ordinary missing-history error.
    """
    if type(attempt) is not int or not 1 <= attempt < _sched().MAX_ATTEMPT:
        # The record always describes one attempt followed by a preserved
        # next attempt; the last grant has no successor.
        return None
    raw = _read(marker_path(root, arm, attempt))
    if raw is None:
        return None
    try:
        record = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    if (not isinstance(record, dict) or record.get("schema") != SCHEMA
            or record.get("disposition") != DISPOSITION
            or record.get("missing_receipt") != receipt_relative(arm, attempt)
            or record.get("archive") != archive_relative(arm, attempt)
            or not _valid_digest(record.get("canonical_receipt_sha256"))):
        return None
    files = record.get("files")
    if (not isinstance(files, dict) or not files
            or set(files) - INTERMEDIATES
            or any(not _valid_digest(digest) for digest in files.values())):
        return None
    preserved = _sched().attempt_path(root, arm, attempt + 1)
    if preserved.is_symlink() or not preserved.is_file():
        return None
    if (hashlib.sha256(preserved.read_bytes()).hexdigest()
            != record["canonical_receipt_sha256"]):
        return None
    return record
