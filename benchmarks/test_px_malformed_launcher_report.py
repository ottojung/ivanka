"""An ENOSPC-truncated launcher report must not poison unrelated archives."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import px_attempt_retention as retention


class LauncherReportIsolationTests(unittest.TestCase):
    def test_malformed_report_bound_to_own_log_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            good = root / "run-good.json"
            bad = root / "run-truncated.json"
            good.with_suffix(".log").write_text("good")
            bad.with_suffix(".log").write_text("truncated")
            good_sha = retention._sha(good.with_suffix(".log"))
            bad_sha = retention._sha(bad.with_suffix(".log"))
            doc = {"log_sha256": good_sha}
            good.write_text(json.dumps(doc))
            bad.write_text("")
            result = retention._reports(root)
            self.assertEqual(result[good_sha], [(good, doc)])
            self.assertEqual(result[bad_sha], [(bad, None)])
            with self.assertRaisesRegex(ValueError,"matching launcher report is malformed"):
                retention._bound_report(root, {"runner_receipt_sha256": bad_sha},
                                        result, {})
            bad.with_suffix(".log").write_text("good")
            result = retention._reports(root)
            with self.assertRaisesRegex(ValueError,"ambiguous or missing"):
                retention._bound_report(root, {"runner_receipt_sha256": good_sha},
                                        result, {})

    def test_missing_malformed_sibling_log_refuses_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "run-truncated.json").write_text("")
            with self.assertRaises(OSError):
                retention._reports(root)

    def test_teardown_unverified_audit_cannot_close_a_lease(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            journal = root/".worker-lease.jsonl"
            active = {"schema":retention.LEASE_SCHEMA, "state":"active",
                      "lease":"lease", "cid":"a"*64, "owner":"owner"}
            audit = {"schema":retention.LEASE_SCHEMA, "event":"teardown_unverified",
                     "lease_id":"lease","cid":"a"*64,"owner":"owner","at_utc":1.0}
            def write(row):
                journal.write_text(json.dumps(active)+"\n"+json.dumps(row)+"\n")
            write(audit)
            rows = retention._leases(root)
            self.assertEqual(retention._latest_active(rows["lease"]),active)
            for change in ({"cid":"bad"},{"owner":None},{"extra":True},{"state":"released"}):
                write(dict(audit,**change))
                with self.assertRaisesRegex(ValueError,"unknown worker lease schema"):
                    retention._leases(root)

    def test_parallel_spawn_authorized_audit_cannot_close_a_lease(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            journal = root/".worker-lease.jsonl"
            active = {"schema":retention.LEASE_SCHEMA, "state":"active",
                      "lease":"lease", "cid":"a"*64, "owner":"owner"}
            audit = {"schema":retention.LEASE_SCHEMA,
                     "event":"parallel_spawn_authorized", "lease_id":"lease",
                     "owner":"owner", "claim_sha256":"b"*64,
                     "permit_sha256":"c"*64, "at_utc":2.0}
            def write(row):
                journal.write_text(json.dumps(active)+"\n"+json.dumps(row)+"\n")
            write(audit)
            rows = retention._leases(root)
            self.assertEqual(retention._latest_active(rows["lease"]),active)
            for change in ({"permit_sha256":"bad"},{"claim_sha256":123},
                           {"extra":True},{"state":"released"}):
                write(dict(audit,**change))
                with self.assertRaisesRegex(ValueError,"unknown worker lease schema"):
                    retention._leases(root)
