"""Quarantine torn watchdog-evidence lines under an exclusive lock.

Historical torn writes (two JSON records glued on one physical line with no
newline separator) fail closed as ``journal_unreadable`` by design; automatic
read-path recovery stays limited to the proven ``teardown_failed`` prefix.
This tool lets a coordinator split already-torn lines offline:

- takes an exclusive flock on the journal (serializes with live appenders;
  does NOT pause supervisors or arms),
- backs up the journal before touching it,
- splits each unparseable line at its second ``{"action"`` boundary,
- keeps a line only when the suffix parses as canonical schema JSON,
- quarantines the truncated prefix bytes (never re-admitted as evidence),
- atomically replaces the journal and fsyncs the directory.

Refuses to write anything when any torn line is not exactly one truncated
prefix plus one canonical suffix. Dry-run by default; pass ``--apply`` to
replace the journal. Never broadens automatic read-path recovery.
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
from benchmarks.fail_closed_guard import watchdog  # noqa: E402


def split_torn_line(line, schema):
    """Split one glued line into (prefix_text, suffix_text, suffix_obj).

    Returns None when the line parses cleanly (no tear). Raises ValueError
    when the line is unparseable but not exactly one truncated prefix plus
    one canonical suffix; the caller must leave the journal untouched then.
    """
    try:
        json.loads(line)
        return None
    except ValueError:
        pass
    starts = []
    probe = 0
    while True:
        found = line.find('{"action"', probe)
        if found < 0:
            break
        starts.append(found)
        probe = found + 1
    if len(starts) != 2 or starts[0] != 0:
        raise ValueError("torn line is not one prefix plus one record")
    prefix, suffix = line[:starts[1]], line[starts[1]:]
    try:
        json.loads(prefix)
    except ValueError:
        pass
    else:
        raise ValueError("torn prefix parses; not a truncation")
    try:
        obj = json.loads(suffix)
    except ValueError as exc:
        raise ValueError("torn suffix does not parse") from exc
    if (not isinstance(obj, dict) or obj.get("schema") != schema
            or json.dumps(obj, sort_keys=True, default=str) != suffix):
        raise ValueError("torn suffix is not canonical schema JSON")
    return prefix, suffix, obj


def quarantine(root, *, backup_dir, apply):
    """Inspect (and optionally repair) the watchdog journal. Returns report."""
    journal = watchdog.evidence_path(root)
    report = {"journal": str(journal), "torn": [], "kept_lines": 0,
              "backup": None, "applied": False}
    fd = os.open(journal, os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with os.fdopen(os.dup(fd), "r") as stream:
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
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        backup_dir = Path(backup_dir) / f"watchdog-journal-{stamp}.bak"
        backup_dir.parent.mkdir(parents=True, exist_ok=True)
        with open(backup_dir, "xb") as backup:
            with open(journal, "rb") as original:
                while True:
                    chunk = original.read(1 << 20)
                    if not chunk:
                        break
                    backup.write(chunk)
            backup.flush()
            os.fsync(backup.fileno())
        report["backup"] = str(backup_dir)
        tmp = journal.with_name(journal.name + f".quarantine-{os.getpid()}.tmp")
        with open(tmp, "xb") as out:
            out.write(("\n".join(kept) + "\n").encode())
            out.flush()
            os.fsync(out.fileno())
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
