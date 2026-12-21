import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_execution as cal
from benchmarks.expanded import rival_ram_remeasure as remeasure
from benchmarks.expanded.reconstructable_calibration import fingerprint

CASE = "equal_strains-s011"
PIN = "a" * 64


def write_case(root):
    folder = root / CASE
    (folder / "reads").mkdir(parents=True)
    (folder / "hidden-truth").mkdir()
    (folder / cal.TRUTH).write_bytes(b"truth")
    for mate in cal.MATES:
        (folder / mate).write_bytes(b"reads" + mate.encode())
    hashes = {name: fingerprint(folder / name) for name in (cal.TRUTH, *cal.MATES)}
    (folder / "manifest.json").write_text(json.dumps({"sha256": hashes}))
    return hashes


def plan(root, hashes):
    digest = fingerprint(root / CASE / "manifest.json")
    return {"schema": remeasure.SCHEMA, "decision": remeasure.DECISION,
            "parent_cohort_sha256": cal.PARENT, "candidate_root": str(root),
            "cases": [{"case_id": CASE, "parent_id": CASE,
                       "tools": list(remeasure.ALLOWED[CASE]),
                       "decision": remeasure.DECISION, "background_target_x": 0,
                       "parent_sha256": hashes, "candidate_sha256": hashes,
                       "parent_manifest_sha256": digest,
                       "candidate_manifest_sha256": digest}]}


class RivalRamRemeasureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.hashes = write_case(self.root)
        self.parents = {CASE: self.hashes}
        self.doc = plan(self.root, self.hashes)
        self.patch = patch.object(remeasure.cal, "parent_rows", return_value=self.parents)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def load(self, doc=None, requested=None):
        return remeasure.load(doc or self.doc, PIN, self.root, requested)

    def test_authorized_plan_rebinds_actual_parent_bytes(self):
        result = self.load()
        self.assertEqual(result, {"plan_sha256": PIN, "candidate_root": str(self.root),
                                  "cases": {CASE: self.doc["cases"][0]}})
        self.assertEqual(self.load(requested=[CASE]), result)
        for requested in ([], ["unknown-s001"], [CASE, CASE]):
            with self.subTest(requested=requested), self.assertRaises(ValueError):
                self.load(requested=requested)

    def test_rejects_plan_origin_mismatch(self):
        for key, value in [("schema", "ivanka.synthetic.calibration-execution.v1"),
                           ("decision", "other-decision"),
                           ("parent_cohort_sha256", "b" * 64),
                           ("candidate_root", str(self.root / "elsewhere")),
                           ("candidate_root", "relative/path")]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "origin"):
                self.load({**self.doc, key: value})

    def test_rejects_empty_or_duplicate_roster(self):
        for cases in ([], [self.doc["cases"][0], self.doc["cases"][0]], ["not-a-row"]):
            with self.subTest(cases=cases), self.assertRaisesRegex(ValueError, "duplicate or empty"):
                self.load({**self.doc, "cases": cases})

    def test_rejects_unauthorized_case_or_tool_roster(self):
        row = self.doc["cases"][0]
        for change in ({"case_id": "clonal-s001"}, {"parent_id": "clonal-s001"},
                       {"tools": ["megahit", "haploflow", "spades"]},
                       {"tools": ["haploflow", "megahit"]},
                       {"decision": "other-decision"},
                       {"background_target_x": 180}):
            doc = {**self.doc, "cases": [{**row, **change}]}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "authorized"):
                self.load(doc)

    def test_rejects_input_identity_drift(self):
        row = self.doc["cases"][0]
        for change in ({"candidate_sha256": {"reads/R1.fastq.gz": "b" * 64}},
                       {"parent_sha256": {"reads/R1.fastq.gz": "b" * 64}},
                       {"parent_manifest_sha256": "b" * 64},
                       {"candidate_manifest_sha256": "b" * 64}):
            doc = {**self.doc, "cases": [{**row, **change}]}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "identity"):
                self.load(doc)

    def test_rejects_mutated_or_incomplete_parent_bytes(self):
        (self.root / CASE / "reads/R1.fastq.gz").write_bytes(b"mutated")
        with self.assertRaisesRegex(ValueError, "bytes"):
            self.load()
        (self.root / CASE / "reads/R1.fastq.gz").write_bytes(b"reads" + b"reads/R1.fastq.gz")
        manifest = json.loads((self.root / CASE / "manifest.json").read_text())
        del manifest["sha256"]["reads/R2.fastq.gz"]
        (self.root / CASE / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "identity"):
            self.load()

    def test_calibration_execution_dispatches_the_schema(self):
        path = self.root / "plan.json"
        path.write_text(json.dumps(self.doc))
        pin = fingerprint(path)
        result = cal.load_plan(path, pin, self.root, [CASE])
        self.assertEqual(result["plan_sha256"], pin)
        self.assertEqual(list(result["cases"]), [CASE])
        with self.assertRaisesRegex(ValueError, "digest"):
            cal.load_plan(path, "b" * 64, self.root, [CASE])


if __name__ == "__main__":
    unittest.main()
