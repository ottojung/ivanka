import unittest
from benchmarks.expanded.reconstructable_calibration import addition_counts, neutral_records

class TestCalibration(unittest.TestCase):
    def test_depth_and_mixture(self):
        genomes = ["A"*9000, "C"*9600, "G"*600]
        fractions = [.65,.30,.05]
        counts = addition_counts(genomes, fractions, 180)
        for g, c in zip(genomes[:2], counts[:2]):
            self.assertGreaterEqual(300*c/len(g),179.9)
        for c,f in zip(counts,fractions):
            self.assertLess(abs(c/sum(counts)-f),1/sum(counts))
    def test_single(self):
        self.assertEqual(addition_counts(["A"*9000],[1],180),[5400])

    def test_neutral_paired_records(self):
        fragments = [("A","I","T","I")]*6 + [("C","I","G","I")]*6
        a,b = neutral_records(list(fragments),"case")
        self.assertEqual((a,b),neutral_records(list(fragments),"case"))
        self.assertNotEqual([x.splitlines()[1] for x in a],["A"]*6+["C"]*6)
        for i,(x,y) in enumerate(zip(a,b)):
            self.assertEqual(x.split()[0],f"@synthetic:calibration-v2:case:{i:08d}")
            self.assertEqual(y.split()[0],x.split()[0])
            self.assertIn((x.splitlines()[1],y.splitlines()[1]),[("A","T"),("C","G")])


    def test_selection_only_calibrates_outstanding(self):
        from pathlib import Path
        from unittest.mock import patch, Mock
        from benchmarks.expanded import reconstructable_calibration as c
        from benchmarks.expanded.p1_admission import METHOD
        from benchmarks.expanded.p1_admission_inventory import SCHEMA
        root = Path("/fixture")
        truth = "hidden-truth/haplotypes.fasta"
        hashes = {truth: "a"*64, c.MATES[0]: "b"*64, c.MATES[1]: "c"*64}
        cases = [{"id": f"clonal-s{i:03d}", "sha256": hashes} for i in range(464)]
        manifest = {"family": "clonal", "seed": 0, "sha256": hashes,
                    "hidden_truth_file": truth}
        registry = Mock()
        registry.cohort = c.PARENT
        panel = [{"length": 100, "truth_sha256": "d"*64}]
        registry.cases = {r["id"]: {"truth_panel": panel} for r in cases}
        registry.witness.side_effect = lambda row: ["iva"] if row["id"] == cases[0]["id"] else []
        rows = [{"parent": r["id"], "parent_sha256": hashes,
                 "original_witnesses": [], "status": "outstanding",
                 "replacement": None} for r in cases]
        rows[0].update(status="original_witness", original_witnesses=["iva"])
        from benchmarks.expanded.p1_full464_controller import input_fingerprint
        new_hashes = dict(hashes)
        new_hashes.update({c.MATES[0]: "6"*64, c.MATES[1]: "7"*64})
        rows[1].update(status="replacement_witness",
                       replacement={"sha256": new_hashes, "tool": "haploflow", "depth": 180,
                                    "case": cases[1]["id"]+"-bg180",
                                    "input_sha256": input_fingerprint(new_hashes),
                                    "truths": [dict(panel[0], called=95, matches=50, columns=100)]})
        doc = {"schema": SCHEMA, "method": METHOD, "parent_cohort_sha256": c.PARENT,
               "original_admission_sha256": "e"*64, "cohort_adopted": False,
               "p1_pass": False, "rows": rows}
        def fingerprint(path):
            return c.PARENT if path.name == "cohort.json" else next(
                h for f,h in hashes.items() if str(path).endswith(f))
        def read_json(path):
            return {"cases": cases} if path.name == "cohort.json" else manifest
        with patch.object(c, "fingerprint", side_effect=fingerprint), \
             patch.object(c, "read_json", side_effect=read_json), \
             patch("benchmarks.expanded.p1_admission.AdmissionRegistry", return_value=registry), \
             patch("benchmarks.expanded.p1_admission_inventory.read_pinned", return_value=doc):
            def audit():
                return c.audit(root, root/"registry.json", "e"*64,
                               selection=root/"selection.json", selection_sha="f"*64)
            result = audit()
            self.assertEqual([r["status"] for r in result["rows"][:3]],
                             ["witnessed", "replacement_witnessed", "calibrate"])
            self.assertEqual(sum(r["status"] == "calibrate" for r in result["rows"]), 462)
            self.assertEqual(result["selection_sha256"], "f"*64)
            rows[1]["replacement"]["tool"] = "ivanka"
            with self.assertRaisesRegex(ValueError, "invalid selection replacement"):
                audit()
            rows[1]["replacement"]["tool"] = "haploflow"
            rows[1]["replacement"]["truths"][0]["called"] = 89
            with self.assertRaisesRegex(ValueError, "invalid selection replacement"):
                audit()
