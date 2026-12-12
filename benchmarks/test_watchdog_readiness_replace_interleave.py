"""Readiness must never come from a superseded ALIVE journal inode.

``heartbeat._write`` publishes a new inode with ``os.replace``: a clean
observation advertises ALIVE and a failed one withdraws it. A reader that
opened the old inode before that replacement must not report the stale ALIVE
bytes afterwards, or admission is granted after the watchdog declared itself
unable to observe. These tests drive the exact interleave with a real
``os.replace`` and no shared journal.
"""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import heartbeat, watchdog_contract
from fail_closed_guard.errors import GuardExceeded

GRAPHROOT = "/store"
PID = 4242


def alive_record(at_utc=100.0):
    return {"schema": heartbeat.ALIVE_SCHEMA, "at_utc": at_utc, "pid": PID,
            "fingerprint": [11, 22], "cmdline_sha": "a" * 64,
            "graphroot": GRAPHROOT}


class ReadinessReplaceInterleaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.alive = heartbeat.alive_path(self.root)
        heartbeat._write(self.alive, alive_record())
        self.real_bytes = Path.read_bytes
        self.real_text = Path.read_text
        self.lock = threading.Lock()
        self.opened = threading.Event()
        self.replaced = threading.Event()
        self.fired = False

    def _blocking(self, real, path, opener):
        with self.lock:
            fire = path == self.alive and not self.fired
            if fire:
                self.fired = True
        if not fire:
            return real(path)
        with opener() as stream:
            self.opened.set()
            if not self.replaced.wait(10):
                raise AssertionError("withdrawal did not replace the record")
            return stream.read()

    def read_bytes(self, path):
        return self._blocking(self.real_bytes, path, lambda: self.alive.open("rb"))

    def read_text(self, path, encoding=None, errors=None):
        return self._blocking(
            lambda target: self.real_text(target, encoding=encoding, errors=errors),
            path, lambda: self.alive.open("r", encoding=encoding, errors=errors))

    def _run_across_withdrawal(self, target):
        results, errors, failures = [], [], []

        def run():
            try:
                results.append(target())
            except GuardExceeded as exc:
                errors.append(exc)
            except BaseException as exc:  # noqa: BLE001
                failures.append(exc)

        with patch.object(Path, "read_bytes",
                          lambda path: self.read_bytes(path)), \
                patch.object(Path, "read_text",
                             lambda path, encoding=None, errors=None:
                             self.read_text(path, encoding, errors)):
            worker = threading.Thread(target=run)
            worker.start()
            self.assertTrue(self.opened.wait(10), "reader did not open the record")
            heartbeat.withdraw(self.root, target=self.alive, wall=lambda: 102,
                               reason="wall_limit")
            self.replaced.set()
            worker.join(30)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        return results, errors

    def test_readiness_reader_waiting_across_withdrawal_fails_closed(self):
        results, errors = self._run_across_withdrawal(
            lambda: watchdog_contract.require_watchdog_readiness(
                self.alive, graphroot=GRAPHROOT, wall=lambda: 101))
        self.assertEqual(results, [], "readiness was granted from a stale record")
        self.assertTrue(errors)
        self.assertEqual(errors[0].reason, "watchdog_failed")

    def test_alive_reader_waiting_across_withdrawal_fails_closed(self):
        results, errors = self._run_across_withdrawal(
            lambda: heartbeat.read_alive(self.root, wall=lambda: 101))
        self.assertEqual(results, [], "readiness was granted from a stale record")
        self.assertTrue(errors)
        self.assertEqual(errors[0].reason, "watchdog_unavailable")


if __name__ == "__main__":
    unittest.main()
