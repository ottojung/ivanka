"""Scoring a realistic-cohort run made with the blind runner."""
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.realistic import score_hidden

TRUTH = "ACGTTGCAAGGCTTACCGATCGGATCCATGCAATCGGTACCTTAGGCATCGATGCCAATGGCTA" * 3


def _case(cohort, name, truth=TRUTH):
    hidden = Path(cohort) / name / "hidden-truth"
    hidden.mkdir(parents=True)
    (hidden / "haplotypes.fasta").write_text(f">h1 frequency=1.0\n{truth}\n")


def _arm(run, index, arm, outcome="measured", sequence=None):
    arm_dir = Path(run) / f"{index:04d}" / arm
    (arm_dir / "grant-1").mkdir(parents=True)
    (arm_dir / "case.json").write_text(json.dumps(
        {"outcome": outcome, "score": 1.0, "counted_grant": 1, "grants": [{"grant": 1}]}))
    if sequence is not None:
        (arm_dir / "grant-1" / "conseq.csv").write_text(
            "region,consensus-percent-cutoff,sequence\nx,MAX,%s\n" % sequence)


class ScoreHiddenTest(unittest.TestCase):
    def test_indices_map_to_case_names_in_name_order(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            for name in ("b-case", "a-case"):
                (samples / name).mkdir(parents=True)
                _case(cohort, name)
            for arm in score_hidden.ARMS:
                _arm(run, 0, arm, sequence=TRUTH if arm == "iva" else None)
                _arm(run, 1, arm)
            records = {r["case"]: r for r in score_hidden.score(cohort, [(samples, run)])}
        self.assertTrue(records["a-case"]["arms"]["iva"]["reconstructed"])
        self.assertTrue(records["a-case"]["counted"])
        self.assertEqual(records["a-case"]["rivals_reconstructing"], ["iva"])
        self.assertFalse(records["a-case"]["arms"]["ivanka"]["reconstructed"])
        self.assertFalse(records["b-case"]["counted"])

    def test_a_case_not_finished_by_every_arm_is_left_out(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            (samples / "a-case").mkdir(parents=True)
            _case(cohort, "a-case")
            _arm(run, 0, "ivanka", sequence=TRUTH)
            self.assertEqual(list(score_hidden.score(cohort, [(samples, run)])), [])


if __name__ == "__main__":
    unittest.main()
