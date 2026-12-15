#!/usr/bin/env python3
"""Run the neutral publisher's data-branch mode in a fresh owned staging directory.

The existing publisher retains its lock, benchmark reads and registry ordering.
This supervisor owns only the temporary staging directory for one cycle.
The production service must be explicitly switched after live preflight.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import tempfile
import time


def cycle(script, parent):
    script = Path(script).resolve(strict=True)
    parent = Path(parent).resolve(strict=True)
    if "IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1" not in script.read_text():
        raise ValueError("publisher script lacks the data branch staging protocol")
    with tempfile.TemporaryDirectory(prefix="ivanka-data-branch-stage-", dir=parent) as staging:
        # All descendant TemporaryDirectory allocations belong to this cycle.
        # A killed Python child cannot run its own finalizers, but the surviving
        # supervisor removes its entire staging tree on ordinary cycle return.
        scratch = Path(staging) / "tmp"
        scratch.mkdir(mode=0o700)
        env = dict(os.environ, IVANKA_BRANCH_STAGE_ROOT=staging, TMPDIR=str(scratch))
        return subprocess.run(["sh", str(script)], env=env, check=False).returncode


IDLE_SECONDS = 300
CACHE_POLL_SECONDS = 10
MIN_CYCLE_GAP_SECONDS = 30
STATUS_SCHEMA = "ivanka.publisher-cycle-status.v1"
STATUS_HISTORY = 20
LOG_TAIL_BYTES = 65536
LOG_MARKER_CHARS = 200


def cache_revision(root):
    """Observe proof directory changes; never use these metadata as evidence."""
    if root is None:
        return None
    try:
        infos=[(root/kind).stat() for kind in ("archive","archive-upgrades","px")]
    except OSError:
        return None
    return tuple((info.st_dev,info.st_ino,info.st_mtime_ns) for info in infos)


def receipt_revision(path):
    """Atomic index replacement is a wake-up hint, never receipt evidence."""
    if path is None:
        return None
    try:
        info = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size)


def memory_observation(cgroup):
    """Read one cgroup v2 memory observation; an unreadable field stays None."""
    if cgroup is None:
        return None
    directory = Path(cgroup)
    try:
        before = directory.stat()
    except OSError:
        return None

    def read(name):
        try:
            return (directory / name).read_text().strip()
        except OSError:
            return None

    events = {}
    for line in (read("memory.events") or "").splitlines():
        key, _, value = line.partition(" ")
        if value.isdigit():
            events[key] = int(value)
    if not events:
        return None
    limit = read("memory.max")
    current = read("memory.current")
    try:
        after = directory.stat()
    except OSError:
        return None
    if not os.path.samestat(before, after):
        return None
    return {
        "cgroup": str(directory),
        "device": before.st_dev, "inode": before.st_ino,
        "current_bytes": int(current) if current and current.isdigit() else None,
        "limit_bytes": int(limit) if limit and limit.isdigit() else None,
        "events": events,
    }


def oom_kill_delta(before, after):
    """Observe a cgroup OOM delta, not the identity of a killed process."""
    if not before or not after:
        return None
    if any(before.get(key) is None or before.get(key) != after.get(key)
           for key in ("cgroup", "device", "inode")):
        return None
    old = before["events"].get("oom_kill")
    new = after["events"].get("oom_kill")
    if old is None or new is None or new < old:
        return None
    return new - old


def signal_identity(returncode):
    """Return (number, name) for a signal-terminated wait status, else (None, None)."""
    if -127 <= returncode < 0:
        number = -returncode  # direct subprocess termination
    elif 128 < returncode < 256:
        number = returncode - 128  # shell convention
    else:
        return None, None
    try:
        return number, signal.Signals(number).name
    except ValueError:
        return number, None


def log_marker(path):
    """Last non-empty publisher log line: the stage that was running, bounded."""
    if path is None:
        return None
    try:
        with open(path, "rb") as stream:
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - LOG_TAIL_BYTES))
            tail = stream.read()
    except OSError:
        return None
    for line in reversed(tail.decode("utf-8", "replace").splitlines()):
        line = line.strip()
        if line:
            return line[:LOG_MARKER_CHARS]
    return None


def cycle_record(result, elapsed, before, after, marker):
    number, name = signal_identity(result)
    return {
        "finished_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "returncode": result,
        "signal": number,
        "signal_name": name,
        "elapsed_seconds": round(elapsed, 1),
        "outcome": "success" if result == 0 else ("killed" if number else "failure"),
        "last_log_marker": marker,
        "memory_before": before,
        "memory_after": after,
        "oom_kill_delta": oom_kill_delta(before, after),
    }


def write_status(path, record):
    """Atomically keep bounded cycle history; a status error never stops publication."""
    path = Path(path)
    try:
        previous = json.loads(path.read_text())
        history = (previous.get("cycles", [])
                   if isinstance(previous, dict) and previous.get("schema") == STATUS_SCHEMA
                   else [])
        if not isinstance(history, list):
            history = []
    except (OSError, ValueError):
        history = []
    document = {
        "schema": STATUS_SCHEMA,
        "updated_at_utc": record["finished_at_utc"],
        "cycles": (history + [record])[-STATUS_HISTORY:],
    }
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
        with os.fdopen(fd, "w") as stream:
            json.dump(document, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    except OSError as exc:
        print("NEUTRAL_PUBLICATION_STATUS_FAILED", type(exc).__name__, flush=True)
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


def environment_path(name):
    value = os.environ.get(name)
    return Path(value) if value else None


def wait_after_cycle(root,before,result,*,receipt_index=None,receipt_before=None):
    """Wake early for evidence changes; failures retain full backoff."""
    if result or (before is None and receipt_before is None):
        time.sleep(IDLE_SECONDS)
        return
    start=time.monotonic()
    while True:
        elapsed=time.monotonic()-start
        if elapsed>=IDLE_SECONDS:
            return
        if elapsed>=MIN_CYCLE_GAP_SECONDS:
            if before is not None and cache_revision(root)!=before:
                print("NEUTRAL_PUBLICATION_CACHE_WAKE",flush=True)
                return
            if receipt_before is not None and receipt_revision(receipt_index)!=receipt_before:
                print("NEUTRAL_PUBLICATION_RECEIPT_WAKE",flush=True)
                return
        time.sleep(min(CACHE_POLL_SECONDS,IDLE_SECONDS-elapsed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", required=True, type=Path)
    parser.add_argument("--stage-parent", required=True, type=Path)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--receipt-index", type=Path,
                        default=os.environ.get("PX_RECEIPT_INDEX"))
    parser.add_argument("--memory-cgroup", type=Path,
                        default=environment_path("IVANKA_PUBLISHER_MEMORY_CGROUP"))
    parser.add_argument("--publisher-log", type=Path,
                        default=environment_path("IVANKA_PUBLISHER_LOG"))
    parser.add_argument("--status", type=Path,
                        default=environment_path("IVANKA_PUBLISHER_STATUS"))
    args = parser.parse_args()
    cache=os.environ.get("AUTOMATIC_READ_METRICS_CACHE")
    root=Path(cache) if cache else None
    while True:
        before=cache_revision(root)
        receipt_before=receipt_revision(args.receipt_index)
        memory_before=memory_observation(args.memory_cgroup)
        started=time.monotonic()
        result=cycle(args.script,args.stage_parent)
        elapsed=time.monotonic()-started
        record=cycle_record(result,elapsed,memory_before,
                            memory_observation(args.memory_cgroup),
                            log_marker(args.publisher_log))
        print("NEUTRAL_PUBLICATION_CYCLE",f"rc={result}",
              f"elapsed_seconds={elapsed:.1f}",
              f"signal={record['signal_name'] or 'none'}",
              "oom_kill_delta="
              + ("unavailable" if record["oom_kill_delta"] is None
                 else str(record["oom_kill_delta"])),
              flush=True)
        if args.status is not None:
            write_status(args.status,record)
        if args.once:
            raise SystemExit(result if result >= 0 else 128 - result)
        wait_after_cycle(root,before,result,receipt_index=args.receipt_index,
                         receipt_before=receipt_before)


if __name__ == "__main__":
    main()
