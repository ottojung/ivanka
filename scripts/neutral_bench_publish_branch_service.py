#!/usr/bin/env python3
"""Run the neutral publisher's data-branch mode in a fresh owned staging directory.

The existing publisher retains its lock, benchmark reads and registry ordering.
This supervisor owns only the temporary staging directory for one cycle.
The production service must be explicitly switched after live preflight.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import time


def cycle(script, parent):
    script = Path(script).resolve(strict=True)
    parent = Path(parent).resolve(strict=True)
    if "IVANKA_DATA_BRANCH_STAGE_PROTOCOL=v1" not in script.read_text():
        raise ValueError("publisher script lacks the data branch staging protocol")
    with tempfile.TemporaryDirectory(prefix="ivanka-data-branch-stage-", dir=parent) as staging:
        env = dict(os.environ, IVANKA_BRANCH_STAGE_ROOT=staging)
        return subprocess.run(["sh", str(script)], env=env, check=False).returncode


IDLE_SECONDS = 300
CACHE_POLL_SECONDS = 10
MIN_CYCLE_GAP_SECONDS = 30


def cache_revision(root):
    """Observe proof directory changes; never use these metadata as evidence."""
    if root is None:
        return None
    try:
        infos=[(root/kind).stat() for kind in ("archive","archive-upgrades","px")]
    except OSError:
        return None
    return tuple((info.st_dev,info.st_ino,info.st_mtime_ns) for info in infos)


def wait_after_cycle(root,before,result):
    """Wake early for verified cache additions; failures retain full backoff."""
    if result or root is None or before is None:
        time.sleep(IDLE_SECONDS)
        return
    start=time.monotonic()
    while True:
        elapsed=time.monotonic()-start
        if elapsed>=IDLE_SECONDS:
            return
        if elapsed>=MIN_CYCLE_GAP_SECONDS and cache_revision(root)!=before:
            print("NEUTRAL_PUBLICATION_CACHE_WAKE",flush=True)
            return
        time.sleep(min(CACHE_POLL_SECONDS,IDLE_SECONDS-elapsed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", required=True, type=Path)
    parser.add_argument("--stage-parent", required=True, type=Path)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    cache=os.environ.get("AUTOMATIC_READ_METRICS_CACHE")
    root=Path(cache) if cache else None
    while True:
        before=cache_revision(root)
        result = cycle(args.script, args.stage_parent)
        if args.once:
            raise SystemExit(result)
        wait_after_cycle(root,before,result)


if __name__ == "__main__":
    main()
