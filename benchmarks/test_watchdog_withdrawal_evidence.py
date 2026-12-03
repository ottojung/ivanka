"""Withdrawal observations survive exact-CID failure without granting readiness."""
import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import heartbeat, startup, watch, watchdog_contract
from fail_closed_guard.errors import GuardExceeded


class WithdrawalEvidenceTests(unittest.TestCase):
    def test_failure_receipt_keeps_marker_seen_before_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "alive.json"
            heartbeat.withdraw(tmp, target=marker, wall=lambda: 42, reason="wall_limit")
            original = marker.read_bytes()
            cid = "a" * 64
            anchor = {"pid": 100, "ppid": 1, "starttime": 1, "pid_ns": 10,
                      "cmdline_sha": "b" * 64, "rss": 100, "state": "S"}
            bound = startup.bind(cid, 100, anchor)
            proof = {"cid": cid, "container_removed": True, "fresh_absence_check": True}

            def stop(_):
                marker.write_text(json.dumps({"schema": heartbeat.ALIVE_SCHEMA}))
                return proof

            def check():
                watchdog_contract.require_watchdog_readiness(marker, graphroot="/store")

            with self.assertRaises(GuardExceeded) as caught:
                watch.watch_bound(bound, limit=1000, wall_seconds=10, running=lambda: True,
                                  snapshot=lambda: {100: anchor}, measure=lambda: None,
                                  stop=stop, heartbeat=check, strict_proof=True)
            exc = caught.exception
            self.assertEqual(exc.reason, "watchdog_failed")
            self.assertEqual(exc.guard_result["teardown"], proof)
            evidence = exc.guard_result["watchdog_withdrawal"]
            self.assertEqual(base64.b64decode(evidence["marker_base64"]), original)
            self.assertEqual(evidence["sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(evidence["byte_count"], len(original))
            self.assertEqual(evidence["expected_graphroot"], "/store")
            self.assertNotEqual(marker.read_bytes(), original)

    def test_large_marker_fails_closed_without_embedding_unbounded_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "alive.json"
            heartbeat.withdraw(tmp, target=marker, reason="x" * 5000)
            with self.assertRaises(GuardExceeded) as caught:
                watchdog_contract.require_watchdog_readiness(marker, graphroot="/store")
            self.assertEqual(caught.exception.reason, "watchdog_failed")
            self.assertIsNone(caught.exception.watchdog_withdrawal["marker_base64"])
            self.assertEqual(caught.exception.watchdog_withdrawal["sha256"],
                             hashlib.sha256(marker.read_bytes()).hexdigest())
            self.assertIsNone(caught.exception.guard_result)
