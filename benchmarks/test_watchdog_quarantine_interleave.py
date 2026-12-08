"""Quarantined torn-interleave reader: fixtures replicate the three live shapes.

A crashed/racing append glues a truncated canonical prefix to a complete
canonical record on one journal line. The reader must quarantine the prefix
as an explicit fail-closed marker, keep the complete suffix as a valid
event, and still fail closed on any other damage. No shared journal is
touched; all fixtures are small and synthetic.
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fail_closed_guard import evidence_quarantine, lease, watchdog, watchdog_frontier
from fail_closed_guard.errors import GuardExceeded


def canonical(row):
    return json.dumps(row, sort_keys=True, default=str)


def valid_event(worker, at_utc, action="teardown", cid=None):
    return {
        "schema": watchdog.SCHEMA,
        "action": action,
        "at_utc": at_utc,
        "cid": cid,
        "cid_source": "journal" if cid else None,
        "durable_start": at_utc - 10.0,
        "enforcement": "userspace_observed",
        "kernel_enforcement": False,
        "lease_state": "bound" if cid else "absent",
        "observations": {},
        "process_group": None,
        "reason": "wall_limit",
        "result": "fail_closed",
        "rss_limit_bytes": 4000000000,
        "rss_upper_bound_bytes": 4294967296,
        "teardown": None,
        "teardown_error": None,
        "worker": worker,
    }


class QuarantineInterleaveTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)

    def write(self, lines):
        path = watchdog.evidence_path(self.root)
        with path.open("w") as stream:
            for line in lines:
                stream.write(line + "\n")
        return path

    def glued(self, prefix_cut, suffix_row):
        """One torn line: truncated canonical prefix + complete record."""
        prefix_full = canonical(valid_event("old-worker", 1000.0))
        return prefix_full[:prefix_cut] + canonical(suffix_row)

    def test_teardown_truncated_in_late_key_quarantines_prefix(self):
        suffix = valid_event("fresh-worker", 1010.0)
        # Cut inside a late key, mirroring live line 20903 (mid "enforcement").
        cut = canonical(valid_event("old-worker", 1000.0)).find('"enforcement"') + 5
        line = self.glued(cut, suffix)
        path = self.write([canonical(valid_event("first", 900.0)), line])
        before = path.read_bytes()
        table = watchdog.read_evidence(self.root)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(len(table), 3)
        marker = table[1]
        self.assertTrue(marker["recovered_from_partial_write"])
        self.assertTrue(marker["quarantined"])
        self.assertEqual(marker["result"], "fail_closed")
        self.assertEqual(marker["reason"], "interrupted_evidence_write")
        self.assertIsNone(marker["worker"])
        self.assertEqual(marker["action"], "teardown")
        self.assertEqual(marker["at_utc"], 1000.0)
        self.assertEqual(table[2], suffix)
        # Quarantined fragments are never successes.
        self.assertEqual(evidence_quarantine.valid_events(table),
                         [table[0], suffix])
        self.assertEqual(evidence_quarantine.quarantined_markers(table), [marker])
        report = evidence_quarantine.quarantine_report(self.root)
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]["line"], 2)
        self.assertEqual(report[0]["suffix_worker"], "fresh-worker")
        self.assertEqual(report[0]["raw_line_sha256"],
                         hashlib.sha256(line.encode()).hexdigest())

    def test_none_action_truncated_in_observations_keeps_suffix(self):
        prefix_full = canonical(valid_event(None, 2000.0, action="none"))
        cut = prefix_full.find('"observations"') + 3
        suffix = valid_event("other-worker", 2500.0)
        line = prefix_full[:cut] + canonical(suffix)
        self.write([line])
        table = watchdog.read_evidence(self.root)
        self.assertEqual(len(table), 2)
        marker, kept = table
        self.assertTrue(marker["quarantined"])
        self.assertEqual(marker["action"], "none")
        self.assertIsNone(marker["cid"])
        self.assertEqual(kept, suffix)

    def test_unknown_damage_still_fails_closed(self):
        for bad in ("incomplete",
                    '{"action": "teardown"',
                    canonical(valid_event("w", 1.0)) + "trailing",
                    '{"action": "x"} {"action": "y"}'):
            self.write([bad])
            with self.assertRaises(GuardExceeded):
                watchdog.read_evidence(self.root)
            with self.assertRaises(GuardExceeded):
                evidence_quarantine.quarantine_report(self.root)

    def test_double_glue_fails_closed(self):
        suffix = canonical(valid_event("w2", 1010.0))
        line = (canonical(valid_event("w0", 1000.0))[:50]
                + '{"action": "mid"} garbage ' + suffix)
        self.write([line])
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)

    def test_noncanonical_suffix_fails_closed(self):
        row = valid_event("w", 1010.0)
        suffix = json.dumps(row, sort_keys=False)
        self.assertNotEqual(
            json.dumps(row, sort_keys=True, default=str).encode(),
            suffix.encode())
        line = canonical(valid_event("old", 1000.0))[:400] + suffix
        self.write([line])
        with self.assertRaises(GuardExceeded):
            watchdog.read_evidence(self.root)

    def test_prefix_cid_with_live_lease_stays_unattributed(self):
        cid = "b" * 64
        lease.append(self.root, {"schema": lease.SCHEMA, "lease": "live",
                                 "owner": "live", "state": "active",
                                 "mode": "pilot", "cid": cid, "at_utc": 500.0})
        prefix_full = canonical(valid_event("old-worker", 1000.0, cid=cid))
        cut = prefix_full.find('"rss_limit_bytes"') + 5
        line = prefix_full[:cut] + canonical(valid_event("w2", 1010.0))
        self.write([line])
        table = watchdog.read_evidence(self.root)
        self.assertEqual(len(table), 2)
        marker, kept = table
        # A truncated fragment cannot prove whose observation it was: it is
        # quarantined as an explicit unattributed failure, never bound to
        # the lease that owns the CID and never a success for anyone.
        self.assertTrue(marker["quarantined"])
        self.assertIsNone(marker["worker"])
        self.assertEqual(marker["cid"], cid)
        self.assertEqual(marker["result"], "fail_closed")
        self.assertEqual(kept["worker"], "w2")

    def test_frontier_cursor_and_bound_read_skip_quarantine(self):
        suffix = valid_event("old-worker", 1010.0)
        cut = canonical(valid_event("old-worker", 1000.0)).find('"enforcement"') + 5
        line = self.glued(cut, suffix)
        self.write([canonical(valid_event("first", 900.0)), line])
        cursor = watchdog_frontier.cursor(self.root)
        self.assertTrue(cursor["bytes"] > 0)
        lease.append(self.root, {"schema": lease.SCHEMA, "lease": "fresh",
                                 "owner": "fresh", "state": "active",
                                 "mode": "copy_overlay", "cid": None,
                                 "at_utc": 2000.0,
                                 "watchdog_acquisition_frontier": cursor})
        table = watchdog.read_evidence_for_lease(self.root, "fresh")
        markers = evidence_quarantine.quarantined_markers(table)
        self.assertEqual(len(markers), 1)
        kept = evidence_quarantine.valid_events(table)
        self.assertIn(suffix, kept)
        self.assertNotIn("fresh", [e.get("worker") for e in kept])


if __name__ == "__main__":
    unittest.main()
