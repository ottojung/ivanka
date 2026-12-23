"""Run one command so that stopping the runner stops all of it.

storage_ns.sh enters namespaces through `podman unshare`, which does not pass
a supervisor's stop signal on. Without this, restarting a service left its
old process running in its own namespace beside the new one. This process
asks the kernel for SIGTERM when its parent dies, runs the command in its own
process group, and passes SIGTERM, SIGINT and SIGHUP to the whole group.
"""
import ctypes
import os
import signal
import subprocess
import sys
import time

PR_SET_PDEATHSIG = 1
GRACE_SECONDS = 30


def _ask_for_parent_death_signal():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM, 0, 0, 0)
    except (OSError, AttributeError):
        pass


def main(argv):
    if not argv:
        print("reap: missing command", file=sys.stderr)
        return 2
    parent = os.getppid()
    _ask_for_parent_death_signal()
    child = subprocess.Popen(argv, start_new_session=True)
    stopping = []

    def stop(signum, _frame):
        if not stopping:
            stopping.append(time.monotonic())
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, stop)
    if os.getppid() != parent:  # the parent died before the signal was armed
        stop(signal.SIGTERM, None)
    while True:
        try:
            code = child.wait(timeout=1 if stopping else None)
            break
        except subprocess.TimeoutExpired:
            if time.monotonic() - stopping[0] > GRACE_SECONDS:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    if stopping:
        try:
            os.killpg(child.pid, signal.SIGTERM)  # stragglers left in the group
        except ProcessLookupError:
            pass
    return 128 - code if code < 0 else code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
