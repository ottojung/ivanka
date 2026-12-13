"""Quarantine torn watchdog-evidence lines under an exclusive lock.

Historical torn writes (two JSON records glued on one physical line with no
newline separator) fail closed as ``journal_unreadable`` by design; automatic
read-path recovery stays limited to the proven ``teardown_failed`` prefix.
This tool lets a coordinator split already-torn lines offline:

- takes an exclusive flock on the journal (serializes with live appenders;
  does NOT pause supervisors or arms),
- revalidates that the locked inode is still the one at the journal path,
- refuses to rewrite when a live lease's v1 acquisition frontier would no
  longer validate against the rewritten bytes (a v2 frontier records the
  logical digest of exactly this rewrite and is unaffected),
- backs up the locked journal before touching it,
- splits each unparseable line at its second ``{"action"`` boundary,
- keeps a line only when the suffix parses as canonical schema JSON,
- quarantines the truncated prefix bytes (never re-admitted as evidence),
- atomically replaces the journal and fsyncs the directory.

Refuses to write anything when any torn line is not exactly one truncated
prefix plus one canonical suffix, when the journal was replaced while
this process waited for the lock, or when a live v1 acquisition frontier
would be stranded by the rewrite: a stale snapshot would discard newer
evidence and an invalidated frontier can never be read back. Dry-run by
default; pass ``--apply`` to replace the journal. Never broadens automatic
read-path recovery.
"""
import argparse
import fcntl
import hashlib
import json
import os
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.fail_closed_guard import (  # noqa: E402
    evidence_quarantine, lease, watchdog, watchdog_frontier)
from benchmarks.fail_closed_guard.errors import GuardExceeded  # noqa: E402


def split_torn_line(line, schema):
    """Split one glued line into (prefix_text, suffix_text, suffix_obj).

    The exact rewrite rule lives with the guard reader
    (``evidence_quarantine.split_torn_line``) so the offline tool and the
    acquisition-frontier validator cannot drift. Returns None when the line
    parses cleanly (no tear). Raises ValueError when the line is unparseable
    but not exactly one truncated prefix plus one canonical suffix; the
    caller must leave the journal untouched then.
    """
    try:
        return evidence_quarantine.split_torn_line(line, schema)
    except GuardExceeded as exc:
        raise ValueError(
            f"torn line is not one prefix plus one record: {exc.reason}") from exc


def _locked_identity(fd):
    info = os.fstat(fd)
    return info.st_dev, info.st_ino


def _require_path_identity(fd, journal):
    """Fail closed unless the locked inode is still the one at ``journal``.

    Every writer that replaces the journal holds this inode's flock, so the
    path cannot change while the lock is held. A mismatch means another
    process replaced the journal while this one waited: the read snapshot is
    stale and must never be written back over newer evidence.
    """
    try:
        current = os.stat(journal, follow_symlinks=False)
    except FileNotFoundError:
        current = None
    if current is None or _locked_identity(fd) != (current.st_dev, current.st_ino):
        raise RuntimeError(
            f"journal was replaced while waiting for its lock: {journal}")


def _require_legacy_frontiers_survive(root, replacement):
    """Refuse a rewrite that a live v1 acquisition frontier could not survive.

    A v1 frontier proves only its exact raw prefix; the rewrite may split a
    torn line or normalize line endings before that prefix, and no later
    readback can revalidate it. v2 frontiers record the logical digest of
    exactly this rewrite, so they are the supported case. The caller holds
    the journal's exclusive flock, and every acquisition keeps its shared
    form from the frontier snapshot through the binding lease append, so the
    lease journal read here cannot miss a mid-acquisition lease.
    """
    try:
        events = lease.events(root)
    except (GuardExceeded, ValueError) as exc:
        reason = exc.reason if isinstance(exc, GuardExceeded) else "journal_unreadable"
        raise RuntimeError(
            "cannot prove live acquisition frontiers survive the rewrite: "
            f"{reason}") from exc
    active = {key for key, event in lease.latest(events).items()
              if event.get("state") == "active"}
    for event in events:
        bound = event.get("watchdog_acquisition_frontier")
        if (event.get("lease") not in active or event.get("state") != "active"
                or not isinstance(bound, dict)
                or bound.get("schema") != watchdog_frontier.SCHEMA_V1):
            continue
        try:
            watchdog_frontier._bound_offset(replacement, bound)
        except (GuardExceeded, KeyError, TypeError) as exc:
            raise RuntimeError(
                "quarantine rewrite would strand the v1 acquisition frontier "
                f"of live lease {event.get('lease')}") from exc


def quarantine(root, *, backup_dir, apply):
    """Inspect (and optionally repair) the watchdog journal. Returns report."""
    journal = watchdog.evidence_path(root)
    report = {"journal": str(journal), "torn": [], "kept_lines": 0,
              "backup": None, "applied": False}
    fd = os.open(journal, os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _require_path_identity(fd, journal)
        with os.fdopen(os.dup(fd), "r", encoding="utf-8") as stream:
            lines = stream.read().splitlines()
        kept, torn = [], []
        for lineno, line in enumerate(lines, start=1):
            if not line.strip():
                kept.append(line)
                continue
            try:
                event = json.loads(line)
            except ValueError:
                event = None
            if event is not None:
                if not isinstance(event, dict) or event.get("schema") != watchdog.SCHEMA:
                    raise ValueError(f"line {lineno}: non-schema record")
                kept.append(line)
                continue
            prefix, suffix, obj = split_torn_line(line, watchdog.SCHEMA)
            torn.append({"line": lineno, "action": obj.get("action"),
                         "prefix_sha256": hashlib.sha256(prefix.encode()).hexdigest(),
                         "suffix_sha256": hashlib.sha256(suffix.encode()).hexdigest()})
            kept.append(suffix)
        report["kept_lines"] = len(kept)
        report["torn"] = torn
        if not torn or not apply:
            return report
        replacement = ("\n".join(kept) + "\n").encode()
        _require_legacy_frontiers_survive(root, replacement)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        backup_dir = Path(backup_dir) / f"watchdog-journal-{stamp}.bak"
        backup_dir.parent.mkdir(parents=True, exist_ok=True)
        with open(backup_dir, "xb") as backup:
            # Copy the exact inode held under the lock; reopening the path
            # could capture a different file than the one being replaced.
            offset = 0
            while True:
                chunk = os.pread(fd, 1 << 20, offset)
                if not chunk:
                    break
                backup.write(chunk)
                offset += len(chunk)
            backup.flush()
            os.fsync(backup.fileno())
        report["backup"] = str(backup_dir)
        tmp = journal.with_name(journal.name + f".quarantine-{os.getpid()}.tmp")
        with open(tmp, "xb") as out:
            out.write(replacement)
            out.flush()
            os.fsync(out.fileno())
        _require_path_identity(fd, journal)
        os.replace(tmp, journal)
        dir_fd = os.open(str(journal.parent), os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        report["applied"] = True
        return report
    finally:
        os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--backup-dir", type=Path, required=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--report", type=Path, default=None)
    a = p.parse_args(argv)
    report = quarantine(a.root, backup_dir=a.backup_dir, apply=a.apply)
    text = json.dumps(report, indent=2, sort_keys=True)
    if a.report is not None:
        a.report.write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
