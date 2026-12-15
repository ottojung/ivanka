"""Controller heartbeat reads on the admission path stay bounded and classified.

``watchdog.read_heartbeat`` validates every live peer claim during
``resource_pool.active_claims`` admission. Like the budget, claim and
spawn-permit record readers, it must refuse a foreign or damaged heartbeat
record as one guard refusal instead of allocating without bound or letting
an unclassified decoder crash escape admission.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import heartbeat, watchdog
from fail_closed_guard.errors import GuardExceeded


def record(at_monotonic=1000.0):
    return {"schema": heartbeat.SCHEMA, "lease": "lease-1", "pid": 4242,
            "fingerprint": [110, 55], "cmdline_sha": "ab" * 32,
            "cid": None, "at_monotonic": at_monotonic, "at_utc": 1000.0}


class WatchdogHeartbeatBoundedReadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / ".watchdog-heartbeat-x.json"

    def read(self):
        return watchdog.read_heartbeat(
            self.path, monotonic=lambda: 1010.0, worker="lease-1")

    def test_valid_fresh_heartbeat_reads(self):
        self.path.write_text(json.dumps(record()) + "\n")
        beat = self.read()
        self.assertEqual(beat["pid"], 4242)
        self.assertEqual(beat["fingerprint"], (110, 55))
        self.assertEqual(beat["lease"], "lease-1")

    def test_missing_heartbeat_stays_missing(self):
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_missing")

    def test_stale_heartbeat_stays_stale(self):
        self.path.write_text(json.dumps(record(at_monotonic=100.0)) + "\n")
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_stale")

    def test_deeply_nested_heartbeat_is_one_guard_refusal(self):
        self.path.write_text("[" * 10000 + "]" * 10000 + "\n")
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")

    def test_oversized_heartbeat_is_refused_without_parsing(self):
        padding = "x" * (heartbeat.RECORD_LIMIT + 2)
        self.path.write_text(padding + "\n" + json.dumps(record()) + "\n")
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")

    def test_non_utf8_heartbeat_is_one_guard_refusal(self):
        self.path.write_bytes(b"\xff\xfe{}")
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")

    def test_symlinked_heartbeat_is_refused(self):
        target = Path(self.tmp.name) / "elsewhere.json"
        target.write_text(json.dumps(record()) + "\n")
        self.path.symlink_to(target)
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")

    def test_fifo_heartbeat_is_refused_without_blocking(self):
        os.mkfifo(self.path)
        with self.assertRaises(GuardExceeded) as caught:
            self.read()
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")


if __name__ == "__main__":
    unittest.main()
