import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_execution as cal
from benchmarks.expanded import fresh_seed_experiment as fresh
from benchmarks.expanded.synthetic import generate_case, fingerprint


class FreshSeedTests(unittest.TestCase):
    def test_fixed_seed_block(self):
        self.assertEqual(fresh.candidate_id("clonal-s000"), "clonal-s016")
        self.assertEqual(fresh.candidate_id("low_depth-s015"), "low_depth-s031")
        for name in ("clonal-s016", "clonal-s900", "../clonal-s000", "bogus-s000"):
            with self.assertRaises(ValueError):
                fresh.candidate_id(name)

    def test_bound_independent_truth_and_no_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            parent = root / "original"
            old = generate_case(parent, "clonal", 0, 20)
            name = "clonal-s000"
            parents = {name: old["sha256"]}
            sel = root / "selection.json"
            row = {"parent": name, "parent_sha256": old["sha256"],
                   "status": "outstanding", "original_witnesses": [], "replacement": None}
            doc = {"schema": "ivanka.p1.admission-selection.v1",
                   "parent_cohort_sha256": cal.PARENT, "cohort_adopted": False,
                   "p1_pass": False, "rows": [row]}
            sel.write_text(json.dumps(doc))
            with patch.object(cal, "parent_rows", return_value=parents):
                plan = fresh.create(parent, root/"experiment", sel, fingerprint(sel), [name])
                self.assertNotEqual(plan["cases"][0]["candidate_sha256"][cal.TRUTH],
                                    old["sha256"][cal.TRUTH])
                p = root/"plan.json"
                p.write_text(json.dumps(plan))
                bound = cal.load_plan(p, fingerprint(p), parent, ["clonal-s016"])
                self.assertTrue(bound["experiment_only"])
                self.assertEqual(list(bound["cases"]), ["clonal-s016"])
                with self.assertRaisesRegex(ValueError, "digest"):
                    cal.load_plan(p, "0"*64, parent)
                with self.assertRaisesRegex(ValueError, "unknown"):
                    cal.load_plan(p, fingerprint(p), parent, [name])
                row["status"] = "original_witness"
                sel.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError, "selection digest"):
                    cal.load_plan(p, fingerprint(p), parent)
                with self.assertRaisesRegex(ValueError, "already witnessed"):
                    fresh.create(parent, root/"other", sel, fingerprint(sel), [name])
