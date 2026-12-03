import json
import tempfile
import unittest
from pathlib import Path
from fail_closed_guard import lease, watchdog
from fail_closed_guard.errors import GuardExceeded


class TornEvidenceTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.cid = "a" * 64
        self.prefix = ('{"action": "teardown_failed", "at_utc": 2.0, '
                       '"cid": "' + self.cid + '", "cid_')
        self.following = {"schema": watchdog.SCHEMA, "worker": "other",
                          "action": "none", "result": "released"}
        lease.append(self.root, {"schema": lease.SCHEMA, "lease": "interrupted",
                                 "owner": "interrupted", "state": "active",
                                 "mode": "pilot", "cid": self.cid, "at_utc": 1.0})

    def close(self, **changes):
        row = {"schema": lease.SCHEMA, "lease": "interrupted",
               "owner": "interrupted", "state": "reconciled",
               "cid": self.cid, "reason": "proven_absent", "at_utc": 3.0}
        lease.append(self.root, {**row, **changes})

    def write(self, prefix=None):
        path = watchdog.evidence_path(self.root)
        path.write_text((self.prefix if prefix is None else prefix)
                        + json.dumps(self.following, sort_keys=True) + "\n")
        return path

    def test_conservative_recovery_preserves_raw_bytes(self):
        lease.append(self.root, {"schema": lease.SCHEMA, "event": "teardown_unverified",
                                 "lease_id": "interrupted", "owner": "interrupted",
                                 "cid": self.cid, "at_utc": 2.1})
        self.close()
        path = self.write()
        before = path.read_bytes()
        first, second = watchdog.read_evidence(self.root)
        self.assertEqual(first["worker"], "interrupted")
        self.assertEqual(first["result"], "fail_closed")
        self.assertEqual(first["action"], "teardown")
        self.assertEqual(second, self.following)
        self.assertEqual(path.read_bytes(), before)

    def test_refuses_active_or_wrong_close(self):
        self.write()
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)
        self.close(owner="foreign")
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)

    def test_refuses_unknown_prefix(self):
        self.close()
        self.write(prefix="incomplete")
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)
