"""Declaration, metric and decision tests for the v5 dense-jackpot follow-up."""
import random
import unittest

from benchmarks.expanded import pcr_jackpot_umi_cap_regression as regression


def random_dna(length, seed=7):
    rng = random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(length))


def h2_inputs():
    deltas = {16: -9000.0, 32: -4000.0, 64: -1798.47,
              96: -1798.47, 128: -1798.47, 1024: -1798.47}
    digests = {cap: "same" for cap in (64, 96, 128, 1024)}
    rearrangement = {"rearrangement_like": True}
    return ([], deltas, digests, 57, rearrangement, 0.18, 0.0, 0)


def h1_inputs():
    deltas = {16: -9000.0, 32: -4000.0, 64: -1798.47,
              96: -10.0, 128: -5.0, 1024: 0.0}
    digests = {cap: f"digest-{cap}" for cap in (64, 96, 128, 1024)}
    rearrangement = {"rearrangement_like": False}
    return ([], deltas, digests, 80, rearrangement, 0.02, 0.0, 2)


class DeclarationTests(unittest.TestCase):
    def test_arm_count_is_bounded_and_unique(self):
        planned = regression.planned_arms()
        self.assertEqual(len(planned), 45)
        self.assertEqual(len({(arm, name) for arm, name, _ in planned}), 45)

    def test_fresh_seeds_are_disjoint_from_every_earlier_panel(self):
        used = set(range(900, 1104))
        self.assertFalse(used & set(regression.FRESH_SEEDS))

    def test_dense_case_name_mirrors_the_generator(self):
        self.assertEqual(regression.dense_case_name(1082),
                         "pcr_jackpot-jackpot-m520-s1082")

    def test_order_permutation_is_a_deterministic_permutation(self):
        first = regression.order_permutation(20)
        second = regression.order_permutation(20)
        self.assertEqual(first, second)
        self.assertEqual(sorted(first), list(range(20)))
        self.assertNotEqual(first, list(range(20)))

    def test_order_control_fastq_round_trips_line_endings(self):
        import tempfile
        from pathlib import Path
        records = [["@r1/1", "ACGT", "+", "IIII"],
                   ["@r1/2", "TGCA", "+", "IIII"]]
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(directory))
        path = directory / "R1.fastq.gz"
        regression._write_gzip(
            path, [line + "\n" for record in records for line in record])
        self.assertEqual(regression._read_fastq_pairs(path), records)


class RearrangementTests(unittest.TestCase):
    def test_rotation_is_two_blocks_with_full_content(self):
        off = random_dna(6000)
        on = off[1000:] + off[:1000]
        result = regression.rearrangement_blocks(on, off)
        self.assertEqual(result["block_count"], 2)
        self.assertAlmostEqual(result["block_coverage"], 1.0)
        self.assertGreaterEqual(result["content_coverage"], 0.99)

    def test_identical_contig_is_one_block_not_rearrangement(self):
        off = random_dna(6000)
        result = regression.rearrangement_blocks(off, off)
        self.assertEqual(result["block_count"], 1)
        self.assertFalse(regression.rearrangement(
            self._write(off), self._write(off))["rearrangement_like"])

    def test_reverse_complement_is_recognized(self):
        off = random_dna(6000)
        on = regression.reverse_complement(off)
        result = regression.rearrangement(self._write(on), self._write(off))
        self.assertEqual(result["orientation"], "reverse-complement")
        self.assertEqual(result["block_count"], 1)
        self.assertFalse(result["rearrangement_like"])

    def test_rotation_is_rearrangement_like(self):
        off = random_dna(6000)
        on = off[1200:] + off[:1200]
        result = regression.rearrangement(self._write(on), self._write(off))
        self.assertTrue(result["rearrangement_like"])

    def _write(self, sequence):
        import tempfile
        from pathlib import Path
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".fasta", delete=False)
        handle.write(">contig\n" + sequence + "\n")
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return handle.name


class DecisionTests(unittest.TestCase):
    def test_h2_case_specific_artifact_is_confirmed(self):
        decision, reasons = regression.decide(*h2_inputs())
        self.assertEqual(decision, "GO-H2")
        self.assertEqual(reasons,
                         ["case-specific-rearrangement-artifact-confirmed"])

    def test_h1_amplification_collapse_is_confirmed(self):
        decision, reasons = regression.decide(*h1_inputs())
        self.assertEqual(decision, "GO-H1")
        self.assertEqual(reasons, ["amplification-collapse-confirmed"])

    def test_control_failure_short_circuits(self):
        decision, reasons = regression.decide(
            ["C1-identity"], *h2_inputs()[1:])
        self.assertEqual(decision, "NO-GO")
        self.assertEqual(reasons, ["control-failed:C1-identity"])

    def test_cap_dependence_without_over_cap_copies_is_unresolved(self):
        inputs = list(h1_inputs())
        inputs[3] = 57
        decision, reasons = regression.decide(*inputs)
        self.assertEqual(decision, "NO-GO")
        self.assertIn("mechanism-unresolved", reasons)
        self.assertIn("H1-A2-no-over-cap-placement", reasons)

    def test_recurrence_breaks_the_artifact_claim(self):
        inputs = list(h2_inputs())
        inputs[7] = 2
        decision, reasons = regression.decide(*inputs)
        self.assertEqual(decision, "NO-GO")
        self.assertIn("H2-B3-fresh-seed-recurrence", reasons)

    def test_no_recurrence_breaks_the_amplification_claim(self):
        inputs = list(h1_inputs())
        inputs[7] = 0
        decision, reasons = regression.decide(*inputs)
        self.assertEqual(decision, "NO-GO")
        self.assertIn("H1-A3-no-fresh-seed-recurrence", reasons)


if __name__ == "__main__":
    unittest.main()
