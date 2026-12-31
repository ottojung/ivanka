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


def _arm(run, index, arm, outcome="measured", sequence=None, contig=None):
    arm_dir = Path(run) / f"{index:04d}" / arm
    (arm_dir / "grant-1").mkdir(parents=True)
    (arm_dir / "case.json").write_text(json.dumps(
        {"outcome": outcome, "score": 1.0, "counted_grant": 1, "grants": [{"grant": 1}]}))
    if sequence is not None:
        (arm_dir / "grant-1" / "conseq.csv").write_text(
            "region,consensus-percent-cutoff,sequence\nx,MAX,%s\n" % sequence)
    if contig is not None:
        (arm_dir / "grant-1" / "unstitched_contigs.csv").write_text(
            "sample,ref,match,group_ref,contig\nR1.fastq.gz,x,0.99,x,%s\n" % contig)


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


    def test_with_no_consensus_anywhere_the_arms_own_contigs_are_scored(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            (samples / "a-case").mkdir(parents=True)
            _case(cohort, "a-case")
            for arm in score_hidden.ARMS:
                _arm(run, 0, arm, contig=TRUTH if arm in ("ivanka", "spades") else None)
            (record,) = score_hidden.score(cohort, [(samples, run)])
        self.assertEqual(record["basis"], "contigs")
        self.assertTrue(record["counted"])
        self.assertEqual(record["rivals_reconstructing"], ["spades"])
        self.assertTrue(record["arms"]["ivanka"]["reconstructed"])

    def test_a_consensus_from_any_arm_means_consensus_is_scored_for_all(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            (samples / "a-case").mkdir(parents=True)
            _case(cohort, "a-case")
            for arm in score_hidden.ARMS:
                _arm(run, 0, arm, sequence=TRUTH if arm == "iva" else None, contig=TRUTH)
            (record,) = score_hidden.score(cohort, [(samples, run)])
        self.assertEqual(record["basis"], "consensus")
        self.assertFalse(record["arms"]["ivanka"]["reconstructed"])


    def test_a_consensus_too_short_for_every_arm_falls_back_to_own_contigs(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            (samples / "a-case").mkdir(parents=True)
            _case(cohort, "a-case")
            for arm in score_hidden.ARMS:
                _arm(run, 0, arm, sequence=TRUTH[:60], contig=TRUTH if arm == "megahit" else None)
            (record,) = score_hidden.score(cohort, [(samples, run)])
        self.assertEqual(record["basis"], "contigs")
        self.assertEqual(record["rivals_reconstructing"], ["megahit"])

    def test_no_consensus_and_no_contig_anywhere_is_not_measurable(self):
        with tempfile.TemporaryDirectory() as root:
            samples, run, cohort = (Path(root) / n for n in ("samples", "run", "cohort"))
            (samples / "a-case").mkdir(parents=True)
            _case(cohort, "a-case")
            for arm in score_hidden.ARMS:
                _arm(run, 0, arm, outcome="assembler_failure")
            (record,) = score_hidden.score(cohort, [(samples, run)])
        self.assertEqual(record["basis"], "not_measurable")
        self.assertFalse(record["counted"])


if __name__ == "__main__":
    unittest.main()
