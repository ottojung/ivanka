import json
from pathlib import Path
import tempfile
import unittest

from scripts import p1_selected_lane_repin as r


class RepinTests(unittest.TestCase):
    def fixture(self, p):
        old = p / "old-runner"; old.write_text("old")
        new = p / "new-runner"; new.write_text("new")
        receipt = p / "receipt"; receipt.write_text("receipt")
        inv = {"schema": r.q.selected.SCHEMA, "all_witnessed": True,
               "cohort_adopted": False, "original_candidate_cases": ["a", "b"],
               "replacement_candidate_cases": [], "replacement_rival_pending_groups": []}
        ip = p / "inventory.json"; ip.write_text(json.dumps(inv))
        base = {"tool": "ivanka", "kind": "original", "source": "a"*40,
                "image": "b"*64, "runner_path": str(old),
                "runner_sha256": r.q.core.sha(old), "receipt_path": str(receipt),
                "receipt_sha256": r.q.core.sha(receipt)}
        doc = {"schema": r.q.SCHEMA, "qualification_claim": False, "owner": "old",
               "slots": 1, "inventory_path": str(ip), "inventory_sha256": r.q.core.sha(ip),
               "batches": [{**base, "cases": ["a"]}, {**base, "cases": ["b"]}]}
        plan = p / "plan.json"; plan.write_text(json.dumps(doc))
        root = p / "old-queue"; root.mkdir()
        (root / "DRAIN").write_text("request")
        (p / "old-service-terminal").write_text("2")
        lane = {"plan_path": str(plan), "plan_sha256": r.q.core.sha(plan), "out": str(root)}
        (root / "lane.json").write_text(json.dumps(
            {"schema": r.q.SCHEMA, "plan_sha256": lane["plan_sha256"],
             "owner": "old", "qualification_claim": False}))
        prior = {"schema": r.rb.SCHEMA, "qualification_claim": False,
                 "inventory_path": str(ip), "inventory_sha256": r.q.core.sha(ip),
                 "candidate_source": "a"*40, "candidate_image": "b"*64,
                 "original_batches": [], "calibration_readbacks": [], "lanes": [lane]}
        return prior, inv, lane, root, new, doc

    def repin(self, p, f, **kwargs):
        prior, inv, lane, root, new, _ = f
        return r.prepare(prior, "c"*64, inv, lane, new, r.q.core.sha(new),
                         "new", root=p, active=lambda *_: None, **kwargs)

    def test_clean_boundary_keeps_old_lane_and_exact_roster(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); f = self.fixture(p)
            prior, _, lane, _, new, old = f
            next_doc, count = self.repin(p, f)
            self.assertEqual(count, 2)
            self.assertEqual(next_doc["batches"], [
                {**b, "runner_path": str(new), "runner_sha256": r.q.core.sha(new)}
                for b in old["batches"]])
            out = p / "next"
            pin = r.write(out, prior, next_doc)
            spec = r.q.pinned(out / "selected-readback-spec.json", pin)
            self.assertEqual(spec["lanes"][0], lane)
            self.assertEqual(len(prior["lanes"]), 1)
            self.assertEqual(len(spec["lanes"]), 2)
            self.assertEqual(spec["candidate_image"], prior["candidate_image"])

    def test_started_batch_or_missing_drain_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); f = self.fixture(p); root = f[3]
            (root / "DRAIN").unlink()
            with self.assertRaisesRegex(ValueError, "cleanly drained"):
                self.repin(p, f)
            (root / "DRAIN").touch()
            (root / "batch-0000").mkdir()
            with self.assertRaises(FileNotFoundError):
                self.repin(p, f)

    def test_terminal_marker_and_mutated_suffix_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); f = self.fixture(p)
            (p / "old-service-terminal").write_text("1")
            with self.assertRaisesRegex(ValueError, "cleanly drained"):
                self.repin(p, f)
            (p / "old-service-terminal").write_text("2")
            def corrupt(*args):
                doc, prefix = r.recovery.prepare(*args)
                doc["batches"][0] = {**doc["batches"][0], "image": "f"*64}
                return doc, prefix
            with self.assertRaisesRegex(ValueError, "suffix identity differs"):
                self.repin(p, f, suffix=corrupt)
