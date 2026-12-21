"""Snapshot-only adoption uses generic temporary JSON, not live evidence."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from benchmarks import work_snapshot_adoption as adoption

OLD = "a" * 40
NEW = "b" * 40


class SnapshotAdoptionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "root"
        self.proposal = self.root.parent / "proposal"
        self.root.mkdir()
        self.proposal.mkdir()
        self.old = {"schema": adoption.SCHEMA, "snapshot": OLD,
                    "source": "c" * 40, "identity": "d" * 64,
                    "records": [{"kind": "fixture", "value": True}]}
        self.new = {**self.old, "snapshot": NEW}
        self.current = self.root / "current.json"
        self.current.write_text(json.dumps(self.old))
        self.current.chmod(0o640)
        self.raw = self.current.read_bytes()
        self.old_sha = adoption.digest(self.raw)
        self.prepare()

    def prepare(self, **readback_changes):
        raw = (json.dumps(self.new, indent=2) + "\n").encode()
        (self.proposal / "current.json").write_bytes(raw)
        self.new_sha = adoption.digest(raw)
        readback = {"old_snapshot": OLD, "snapshot": NEW,
                    "old_sha256": self.old_sha, "proposed_sha256": self.new_sha,
                    "record_count": len(self.new["records"]),
                    "qualification_claim": False, "omitted_candidate_records": [],
                    "superseded_records": {"metric_records": 0, "batch_members": 0,
                                           "resolution_records": 0}}
        (self.proposal / "readback.json").write_text(
            json.dumps({**readback, **readback_changes}))

    def invoke(self, adopt=False, live_snapshot=lambda: NEW):
        return adoption.adopt_snapshot(
            self.root, self.proposal, expected_old=self.old_sha,
            expected_new=self.new_sha, live_snapshot=live_snapshot, adopt=adopt)

    def test_dry_run_then_atomic_adoption(self):
        self.assertFalse(self.invoke()["adopted"])
        self.assertEqual(list(self.root.iterdir()), [self.current])
        result = self.invoke(adopt=True)
        self.assertTrue(result["adopted"])
        self.assertEqual(self.current.read_bytes(),
                         (self.proposal / "current.json").read_bytes())
        self.assertEqual(Path(result["backup"]).read_bytes(), self.raw)
        self.assertEqual(self.current.stat().st_mode & 0o777, 0o640)

    def test_competing_writers_do_not_lose_update(self):
        start = threading.Barrier(2)

        def worker():
            start.wait()
            try:
                return self.invoke(adopt=True)["adopted"]
            except ValueError as exc:
                self.assertIn("current bundle advanced", str(exc))
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(lambda _: worker(), range(2))),
                             [False, True])

    def test_reject_record_or_binding_changes_even_with_matching_digests(self):
        for change in ({"records": [{"kind": "fixture", "value": 1}]},
                       {"source": "e" * 40}, {"records": []}):
            with self.subTest(change=change):
                self.new = {**self.old, "snapshot": NEW, **change}
                self.prepare()
                with self.assertRaisesRegex(ValueError, "changes records"):
                    self.invoke(adopt=True)
        self.assertEqual(self.current.read_bytes(), self.raw)

    def test_reject_partial_refresh_or_wrong_digest(self):
        for change in ({"superseded_records": {"metric_records": 1, "batch_members": 0}},
                       {"superseded_records": {"metric_records": 0, "batch_members": 0,
                                               "resolution_records": 1}},
                       {"superseded_records": {"metric_records": 0, "batch_members": 0,
                                               "resolution_records": 0, "future": 0}},
                       {"superseded_records": {"metric_records": False, "batch_members": 0}},
                       {"omitted_candidate_records": ["fixture"]},
                       {"proposed_sha256": "f" * 64}):
            with self.subTest(change=change):
                self.prepare(**change)
                with self.assertRaises(ValueError):
                    self.invoke(adopt=True)
        self.assertEqual(self.current.read_bytes(), self.raw)

    def test_accept_legacy_two_counter_readback(self):
        self.prepare(superseded_records={"metric_records": 0, "batch_members": 0})
        self.assertTrue(self.invoke(adopt=True)["adopted"])

    def test_publication_advance_before_replace_refuses(self):
        snapshots = iter([NEW, "e" * 40])
        with self.assertRaisesRegex(ValueError, "publication advanced"):
            self.invoke(adopt=True, live_snapshot=lambda: next(snapshots))

    def test_snapshot_only_rebind_with_unchanged_fact_succeeds(self):
        fact = {"kind": "fact", "name": "authenticated_adapter_ready",
                "verified": True, "evidence": str(self.root / "evidence.json")}
        (self.root / "evidence.json").write_text("{}")
        self.old = {**self.old, "records": [fact]}
        self.new = {**self.old, "snapshot": NEW}
        self.current.write_text(json.dumps(self.old))
        self.raw = self.current.read_bytes()
        self.old_sha = adoption.digest(self.raw)
        self.prepare()
        result = self.invoke(adopt=True)
        self.assertTrue(result["adopted"])
        adopted = json.loads(self.current.read_bytes())
        self.assertEqual(adopted["records"], [fact])
        self.assertEqual(adopted["snapshot"], NEW)

    def test_replace_failure_preserves_current_and_cleans_temp(self):
        with patch.object(adoption.os, "replace", side_effect=OSError("fixture")):
            with self.assertRaises(OSError):
                self.invoke(adopt=True)
        self.assertEqual(self.current.read_bytes(), self.raw)
        self.assertEqual(list(self.root.glob(".current.json.*")), [])

    def test_backup_link_failure_leaves_no_partial_backup(self):
        with patch.object(adoption.os, "link", side_effect=OSError("fixture")):
            with self.assertRaises(OSError):
                self.invoke(adopt=True)
        self.assertEqual(self.current.read_bytes(), self.raw)
        self.assertEqual(list(self.root.glob("current.pre-*.json")), [])
        self.assertEqual(list(self.root.glob(".current.backup.*")), [])

    def test_reused_content_addressed_backup_is_verified(self):
        target = self.root / ("current.pre-" + self.old_sha + ".json")
        target.write_bytes(b"incorrect")
        with self.assertRaisesRegex(ValueError, "existing backup differs"):
            self.invoke(adopt=True)
        self.assertEqual(self.current.read_bytes(), self.raw)
        target.write_bytes(self.raw)
        self.assertTrue(self.invoke(adopt=True)["adopted"])

    def test_legacy_writer_advance_detected_before_replace(self):
        calls = 0
        def live():
            nonlocal calls
            calls += 1
            if calls == 2:
                self.current.write_text(json.dumps({**self.old, "extra": 123}))
            return NEW
        with self.assertRaisesRegex(ValueError, "current bundle advanced"):
            self.invoke(adopt=True, live_snapshot=live)
        self.assertEqual(json.loads(self.current.read_text())["extra"], 123)

    def test_reject_duplicate_keys_and_nonfinite_constants(self):
        for raw in (b'{"a": 1, "a": 2}', b'{"a": NaN}'):
            with self.assertRaises(ValueError):
                adoption.document(raw)
