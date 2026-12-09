"""parallel_spawn_authorized lease audit is skipped, never an ownership row."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import px_attempt_retention as retention

ACTIVE = {"schema": retention.LEASE_SCHEMA, "state": "active",
          "lease": "lease-a", "cid": "a" * 64, "owner": "owner-a",
          "at_utc": 1.0}
# Exact shape appended by fail_closed_guard.parallel_spawn_permit.authorize.
AUTHORIZED = {"schema": retention.LEASE_SCHEMA,
              "event": "parallel_spawn_authorized",
              "lease_id": "lease-a", "owner": "owner-a",
              "permit_sha256": "b" * 64, "claim_sha256": "c" * 64,
              "at_utc": 1796796001.3671467}


class SpawnAuthorizedAuditTests(unittest.TestCase):
    def journal(self, root, *rows):
        path = Path(root) / ".worker-lease.jsonl"
        path.write_text("".join(
            json.dumps(row, sort_keys=True, default=str) + "\n" for row in rows))
        return path

    def test_writer_shape_is_audit_only_and_bytes_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = self.journal(root, ACTIVE, AUTHORIZED)
            before = path.read_bytes()
            records = retention._leases(root)
            self.assertEqual(set(records), {"lease-a"})
            self.assertEqual(retention._latest_active(records["lease-a"]),
                             ACTIVE)
            self.assertEqual(path.read_bytes(), before)

    def test_malformed_spawn_authorized_fails_closed(self):
        missing = dict(AUTHORIZED)
        del missing["permit_sha256"]
        variants = (
            missing,
            dict(AUTHORIZED, extra=True),
            dict(AUTHORIZED, state="released"),
            dict(AUTHORIZED, lease_id=""),
            dict(AUTHORIZED, owner=None),
            dict(AUTHORIZED, at_utc="now"),
            dict(AUTHORIZED, at_utc=float("nan")),
            dict(AUTHORIZED, at_utc=True),
            dict(AUTHORIZED, permit_sha256="bad"),
            dict(AUTHORIZED, claim_sha256="C" * 64),
            dict(AUTHORIZED, event="parallel_spawn_authorized_v2"),
        )
        for row in variants:
            with self.subTest(row=row):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp).resolve()
                    self.journal(root, ACTIVE, row)
                    with self.assertRaisesRegex(
                            ValueError, "unknown worker lease schema"):
                        retention._leases(root)

    def test_existing_audit_shapes_still_skip(self):
        teardown = {"schema": retention.LEASE_SCHEMA,
                    "event": "teardown_unverified", "lease_id": "lease-a",
                    "cid": "a" * 64, "owner": "owner-a", "at_utc": 1.0}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.journal(root, ACTIVE, teardown)
            self.assertEqual(set(retention._leases(root)), {"lease-a"})


if __name__ == "__main__":
    unittest.main()
