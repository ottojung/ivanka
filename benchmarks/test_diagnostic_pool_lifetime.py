"""Actual Linux process lifetime/lock tests, never touching live caches."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import diagnostic_pool as d, exact_likelihood as exact

PR_SET_CHILD_SUBREAPER = 36


def noop():
    pass


def announce_and_wait(path):
    path.write_text(str(os.getpid()))
    # This disposable calculation must never finish after its parent dies.
    time.sleep(60)
    path.with_suffix(".completed").touch()


def wait_file(path, *, timeout=10):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            return int(path.read_text())
        except (FileNotFoundError, ValueError):
            time.sleep(.02)
    raise AssertionError(f"fixture did not publish {path.name}")


def reap(pid, *, timeout=10):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        found, status = os.waitpid(pid, os.WNOHANG)
        if found:
            return status
        time.sleep(.02)
    raise AssertionError(f"fixture child {pid} did not exit")


def terminate_child(pid):
    """Only a known child of this isolated fixture; reap before returning."""
    try:
        found, _ = os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        return
    if not found:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.waitpid(pid, 0)


def clean_adopted_children():
    # This function runs only in the dedicated fixture subreaper, which
    # has no other children. Cover an exception before a ready file exists.
    path = Path(f"/proc/self/task/{os.getpid()}/children")
    for _ in range(4):
        children = [int(pid) for pid in path.read_text().split()]
        if not children:
            return
        for pid in children:
            terminate_child(pid)
    raise AssertionError("fixture descendants remained after cleanup")


def controller(root, mode):
    with exact.controller_lock(root) as lock:
        if mode == "before_bind":
            parent = os.getpid()
            child = os.fork()
            if child == 0:
                (root/"ready").write_text(str(os.getpid()))
                wait_file(root/"proceed")
                # The original parent has already been reaped. The first
                # parent check must refuse before any source initialization.
                d.bind_parent(parent)
                (root/"unexpected").touch()
                os._exit(0)
            time.sleep(60)
        else:
            # Reproduce the actual old default-fork lock leak separately
            # from the new guard. All subprocesses are disposable fixtures.
            import multiprocessing
            options = ({"mp_context": multiprocessing.get_context("fork")}
                       if mode == "legacy_idle" else d.kwargs(lock, noop, ()))
            with ProcessPoolExecutor(max_workers=2 if mode == "two_active" else 1,
                                     **options) as pool:
                if mode in ("idle", "legacy_idle"):
                    pid = pool.submit(os.getpid).result(timeout=10)
                    (root/"ready").write_text(str(pid))
                    time.sleep(60)
                elif mode == "active":
                    pool.submit(announce_and_wait, root/"ready").result(timeout=65)
                elif mode == "two_active":
                    futures = [pool.submit(announce_and_wait, root/f"ready{i}")
                               for i in range(2)]
                    for future in futures:
                        future.result(timeout=65)
                else:
                    raise AssertionError("unknown fixture mode")
    os._exit(0)


def fixture(root, mode):
    """Dedicated subreaper prevents orphan test zombies in the real host."""
    d._prctl(PR_SET_CHILD_SUBREAPER, 1)
    parent = os.fork()
    if parent == 0:
        try:
            controller(root, mode)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(2)
    workers = []
    try:
        ready = [root/"ready0", root/"ready1"] if mode == "two_active" else [root/"ready"]
        workers = [wait_file(path) for path in ready]
        assert len(set(workers)) == len(workers) and parent not in workers
        # Before controller death its inherited exclusive lock is live.
        try:
            with exact.controller_lock(root):
                raise AssertionError("concurrent controller acquired the lock")
        except BlockingIOError:
            pass
        os.kill(parent, signal.SIGKILL)
        assert os.waitstatus_to_exitcode(reap(parent)) == -signal.SIGKILL
        if mode == "before_bind":
            (root/"proceed").write_text("1")
        legacy_blocked = False
        if mode == "legacy_idle":
            # The forked worker's copy of the queue pipe prevents EOF.
            # Do not reap or kill a live-service process: this is the
            # exact child of our disposable subreaper.
            time.sleep(.1)
            assert os.waitpid(workers[0], os.WNOHANG) == (0, 0)
            try:
                with exact.controller_lock(root):
                    raise AssertionError("legacy child did not retain flock")
            except BlockingIOError:
                legacy_blocked = True
            terminate_child(workers[0])
            codes = []
        else:
            codes = [os.waitstatus_to_exitcode(reap(worker)) for worker in workers]
            assert all(code == (1 if mode == "before_bind" else -signal.SIGKILL)
                       for code in codes), codes
        assert not (root/"unexpected").exists()
        assert not list(root.glob("ready*.completed"))
        # The same inode is now free without unlinking/replacing the lock.
        with exact.controller_lock(root):
            pass
        print(json.dumps({"mode":mode, "worker_exits":codes, "lock_reacquired":True,
                          "legacy_lock_blocked":legacy_blocked}))
    finally:
        terminate_child(parent)
        clean_adopted_children()


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux worker lifetime")
class DiagnosticPoolLifetimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def run_fixture(self, mode):
        # No user data, service signals, container commands or live locks.
        # The killed PIDs are descendants of this disposable subprocess.
        lock = self.root/"scheduler"/"worker.lock"
        with exact.controller_lock(self.root):
            inode = lock.stat().st_ino
        result = subprocess.run([sys.executable, "-m", "benchmarks.test_diagnostic_pool_lifetime",
                                 "--fixture", str(self.root), mode],
                                capture_output=True, text=True, timeout=35)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        observed = json.loads(result.stdout)
        self.assertEqual(observed["mode"], mode)
        self.assertTrue(observed["lock_reacquired"])
        self.assertEqual(observed["legacy_lock_blocked"], mode == "legacy_idle")
        self.assertEqual(lock.stat().st_ino, inode)

    def test_legacy_pool_reproduces_orphan_lock(self):
        self.run_fixture("legacy_idle")

    def test_two_active_children_die_with_controller(self):
        self.run_fixture("two_active")

    def test_idle_pool_child_dies_with_controller(self):
        self.run_fixture("idle")

    def test_active_pool_child_dies_with_controller(self):
        self.run_fixture("active")

    def test_reparented_child_refuses_before_arming(self):
        self.run_fixture("before_bind")

    def test_normal_pool_exit_releases_lock(self):
        with exact.controller_lock(self.root) as lock:
            with ProcessPoolExecutor(max_workers=2, **d.kwargs(lock, noop, ())) as pool:
                workers = [pool.submit(os.getpid) for _ in range(2)]
                self.assertTrue(all(f.result(timeout=10) != os.getpid() for f in workers))
            exact.require_controller_lock(self.root, lock)
            with self.assertRaises(BlockingIOError):
                with exact.controller_lock(self.root):
                    self.fail("pool released controller's lock")
        with exact.controller_lock(self.root):
            pass

    def test_prctl_failure_never_initializes_source(self):
        with exact.controller_lock(self.root) as lock, \
                patch.object(d.os, "getppid", return_value=os.getpid()), \
                patch.object(d, "_prctl", side_effect=OSError("fixture failure")):
            kw = d.kwargs(lock, lambda: self.fail("source initialized"), ())
            with self.assertRaisesRegex(OSError, "fixture failure"):
                kw["initializer"](*kw["initargs"])

    def test_expired_controller_capability_refused(self):
        with exact.controller_lock(self.root) as lock:
            pass
        with self.assertRaisesRegex(ValueError, "controller lock"):
            d.kwargs(lock, noop, ())


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--fixture":
        fixture(Path(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
