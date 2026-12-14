"""Bounded unit tests for the B2 dense-jackpot follow-up design."""
import random
import unittest

import b2_loss as design


def random_sequence(length=400, seed=1):
    rng = random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(length))


class KmerTests(unittest.TestCase):
    def test_canonical_collapses_reverse_complement(self):
        word = "ACGTACGTACGTACGTACGTACGTACGTACG"
        reverse = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
        self.assertEqual(design.canonical_kmers(word),
                         design.canonical_kmers(reverse))

    def test_truth_recovery_is_union_over_contigs(self):
        truth = random_sequence()
        first, second = truth[:200], truth[200:]
        self.assertAlmostEqual(design.truth_recovery(truth, [truth]), 1.0)
        union = design.truth_recovery(truth, [first, second])
        self.assertGreater(union, design.truth_recovery(truth, [first]))
        self.assertLess(union, 1.0)

    def test_empty_contigs_recover_nothing(self):
        self.assertEqual(design.truth_recovery("ACGT" * 40, []), 0.0)


class SupportTests(unittest.TestCase):
    def test_kept_support_undefined_without_on64_truth(self):
        self.assertIsNone(design.kept_support(set(), set()))

    def test_kept_support_fraction(self):
        self.assertEqual(design.kept_support({"a", "b"}, {"b", "c"}), 0.5)

    def test_longest_exact_common_block(self):
        self.assertEqual(design.longest_exact_common_block("xxABCyy", "zABCz"),
                         3)
        self.assertEqual(design.longest_exact_common_block("", "z"), 0)


class ClassifyTests(unittest.TestCase):
    def test_above_128_wins_first(self):
        self.assertEqual(design.classify("a", "b", 129, 5, 0.1, 0.5),
                         design.ABOVE_128)

    def test_neutral_requires_byte_identity(self):
        self.assertEqual(design.classify("a", "a", 64, 0, 0.1, 0.1),
                         design.NEUTRAL)

    def test_loss_recovered(self):
        self.assertEqual(design.classify("a", "b", 64, 3, 0.5, 0.8),
                         design.CAP_LOSS_RECOVERED)

    def test_loss_unrecovered(self):
        self.assertEqual(design.classify("a", "b", 64, 3, 0.5, 0.51),
                         design.CAP_LOSS_UNRECOVERED)

    def test_exchange_without_loss(self):
        self.assertEqual(design.classify("a", "b", 64, 0, 0.5, 0.5),
                         design.EXCHANGE)


class FlagTests(unittest.TestCase):
    def test_improvement_not_harm(self):
        flags = design.flags(0.0, 0.9, 0.9, 100.0, 100.0)
        self.assertTrue(flags["improvement"])
        self.assertFalse(flags["harm_truth"])

    def test_harm_truth_and_score(self):
        flags = design.flags(0.9, 0.9, 0.5, 100.0, 0.0)
        self.assertTrue(flags["harm_truth"])
        self.assertTrue(flags["harm_score"])


class PowerTests(unittest.TestCase):
    @staticmethod
    def row(maxcopies, over, cap):
        return {"copy": {"maxcopies": maxcopies, "over": over},
                "gates": {"cap": cap}}

    def test_power_requires_both_signals(self):
        rows = [self.row(80, 2, 1)] * 10 + [self.row(50, 0, 0)] * 2
        self.assertTrue(design.power_ok(rows))

    def test_power_fails_without_cap_rejections(self):
        rows = [self.row(80, 2, 0)] * 12
        self.assertFalse(design.power_ok(rows))

    def test_power_fails_on_too_few_bound(self):
        rows = [self.row(80, 2, 1)] * 9 + [self.row(50, 0, 0)] * 3
        self.assertFalse(design.power_ok(rows))


class DecideTests(unittest.TestCase):
    def row(self, panel="deep", klass=design.EXCHANGE, delta=0.0,
            delta128=0.0, support=1.0, improvement=False, harm=False):
        return {"case": f"{panel}-{klass}-{delta}", "panel": panel,
                "class": klass, "delta": delta, "delta128": delta128,
                "support": support,
                "copy": {"maxcopies": 80, "over": 2},
                "gates": {"cap": 1},
                "flags": {"improvement": improvement, "harm_truth": harm}}

    def deep(self):
        return [self.row(panel="deep") for _ in range(12)]

    def test_clean_go(self):
        go, reasons, vacuous = design.decide(True, self.deep(), self.deep())
        self.assertTrue(go)
        self.assertEqual(reasons, [])
        self.assertEqual(vacuous, ["G7"])

    def test_integrity(self):
        go, reasons, _ = design.decide(False, self.deep(), self.deep())
        self.assertFalse(go)
        self.assertIn("G1-integrity-failed", reasons)

    def test_unrecovered_loss(self):
        rows = self.deep() + [self.row(klass=design.CAP_LOSS_UNRECOVERED)]
        go, reasons, _ = design.decide(True, self.deep(), rows)
        self.assertFalse(go)
        self.assertIn("G3-unrecovered-cap-loss", reasons)

    def test_exchange_with_evidence_loss(self):
        rows = self.deep() + [self.row(support=0.5)]
        go, reasons, _ = design.decide(True, self.deep(), rows)
        self.assertFalse(go)
        self.assertIn("G4-exchange-with-evidence-loss", reasons)

    def test_exchange_improvement_is_exempt_from_support(self):
        rows = self.deep() + [self.row(support=0.0, improvement=True)]
        go, reasons, _ = design.decide(True, self.deep(), rows)
        self.assertTrue(go, reasons)

    def test_cap128_loses_truth(self):
        rows = self.deep() + [self.row(harm=True)]
        go, reasons, _ = design.decide(True, self.deep(), rows)
        self.assertFalse(go)
        self.assertIn("G5-cap128-loses-truth", reasons)

    def test_dense_mean_regression(self):
        rows = [self.row(panel="dense", delta=-100.0) for _ in range(3)]
        go, reasons, _ = design.decide(True, self.deep(), self.deep() + rows)
        self.assertFalse(go)
        self.assertIn("G6-dense-mean-regression", reasons)

    def test_dense_regression_without_evidence_loss_is_attributed(self):
        rows = [self.row(panel="dense", delta=-100.0,
                         klass=design.EXCHANGE) for _ in range(2)]
        rows += [self.row(panel="dense", delta=0.0) for _ in range(2)]
        go, reasons, vacuous = design.decide(True, self.deep(),
                                            self.deep() + rows)
        self.assertTrue(go, reasons)
        self.assertEqual(vacuous, [])

    def test_dense_regression_with_unrecovered_loss(self):
        rows = [self.row(panel="dense", delta=-100.0,
                         klass=design.CAP_LOSS_UNRECOVERED)]
        go, reasons, _ = design.decide(True, self.deep(), self.deep() + rows)
        self.assertFalse(go)
        self.assertIn("G7-dense-regression-with-evidence-loss", reasons)

    def test_cap128_mean_worse(self):
        rows = [self.row(delta128=-100.0) for _ in range(12)]
        go, reasons, _ = design.decide(True, self.deep(), rows)
        self.assertFalse(go)
        self.assertIn("G8-cap128-mean-worse", reasons)


class FreshnessTests(unittest.TestCase):
    def test_seed_blocks_are_disjoint(self):
        seeds = [seed for _p, seed, _n in design.all_cases()]
        seeds += list(design.IDENTITY_SEEDS)
        self.assertEqual(len(seeds), len(set(seeds)))

    def test_two_panels_have_twelve_each(self):
        self.assertEqual(len(design.panel_cases("dense")), 12)
        self.assertEqual(len(design.panel_cases("deep")), 12)

    def test_case_names_carry_molecule_count_and_seed(self):
        self.assertEqual(design.case_name(19000),
                         "pcr_jackpot-jackpot-m520-s19000")


if __name__ == "__main__":
    unittest.main()
