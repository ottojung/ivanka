import copy
from dataclasses import replace
import itertools
import math
import random
import unittest

import numpy as np

from benchmarks import read_metrics_insert_crossfit as ins
from benchmarks import read_metrics_crossfit as base
from benchmarks.read_metrics_oracle import (
    Config, fragment_count, pair_nll, rc,
)


class InsertCrossfitTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(53)
        self.seq = "".join(rng.choices("ACGT", k=160))
        self.cfg = Config(k=5, insert_min=16, insert_max=39, max_pairs=100,
                          adapter_trim_min=0, seed_blocks=4,
                          seeded_candidate_budget=1000000)
        self.pairs = []
        for _ in range(80):
            start = rng.randrange(121)
            frag = self.seq[start:start + 36]
            self.pairs.append(((frag[:12], "I" * 12), (rc(frag[-12:]), "I" * 12)))

    def score(self, contigs, pairs=None):
        report = ins.evaluate(contigs, self.pairs if pairs is None else pairs,
                              self.cfg)
        ins.validate(report)
        return report

    def value(self, contigs, name="joint_heldout_nll_upper_bound", pairs=None):
        return self.score(contigs, pairs)["values"][name]

    def damaged(self):
        return "".join(c if i % 20 else {"A": "C", "C": "G", "G": "T", "T": "A"}[c]
                       for i, c in enumerate(self.seq))

    def test_bins_partition_range_and_fragment_counts(self):
        for lo, hi in ((1, 1), (10, 14), (16, 39), (100, 800)):
            cfg = Config(insert_min=lo, insert_max=hi)
            bins = ins.insert_bins(cfg)
            self.assertEqual([x for a, b in bins for x in range(a, b + 1)],
                             list(range(lo, hi + 1)))
            self.assertEqual(sum(fragment_count(self.seq, 12, 12,
                                                Config(insert_min=a, insert_max=b))
                                 for a, b in bins),
                             fragment_count(self.seq, 12, 12, cfg))

    def test_matches_separate_seeded_bin_components(self):
        bins = ins.insert_bins(self.cfg)
        left, right = self.pairs[0]
        actual = ins.component_bins(self.seq, left, right, self.cfg, bins,
                                   [1000000])
        expected = [base.component_log_probability(
            self.seq, left, right,
            replace(self.cfg, insert_min=a, insert_max=b),
            [1000000]) for a, b in bins]
        np.testing.assert_allclose(actual, expected, atol=1e-12)
        for (a, b), loss in zip(bins, actual):
            cfg = replace(self.cfg, insert_min=a, insert_max=b)
            n = fragment_count(self.seq, len(left[0]), len(right[0]), cfg)
            exact = pair_nll([self.seq], left, right, cfg, [n])
            mixed = (math.exp(loss) * (1 - cfg.noise)
                     + math.exp(base.noise_log_probability(left, right)) * cfg.noise)
            self.assertGreaterEqual(-math.log(mixed) + 1e-10, exact)

    def test_subnormalized_each_bin(self):
        cfg = Config(insert_min=2, insert_max=3, seed_blocks=1)
        bins = ins.insert_bins(cfg)
        sums = np.zeros(len(bins))
        for a, b in itertools.product("ACGT", repeat=2):
            sums += np.exp(ins.component_bins("ACGT", (a, "I"), (b, "I"),
                                             cfg, bins, [1000]))
        self.assertTrue(np.all(sums <= 1 + 1e-12))
        self.assertTrue(np.all(sums > .99))

    def test_perfect_sequence_is_measured_and_folds_are_complete(self):
        report = self.score([self.seq])
        self.assertEqual(report["status"], "measured")
        self.assertEqual(report["counts"], {"pairs": 80, "components": 1,
                                            "bins": 6, "folds": 2})
        self.assertLess(report["values"]["joint_heldout_nll_upper_bound"],
                        report["values"]["abundance_only_heldout_nll_upper_bound"])
        self.assertEqual(
            report["values"]["abundance_only_heldout_nll_upper_bound"],
            report["values"]["uniform_nll_upper_bound"])
        self.assertEqual(sum(f["heldout_pairs"] for f in report["folds"]), 80)

    def test_substitutions_are_penalized(self):
        perfect = self.value([self.seq])
        damaged = self.value([self.damaged()])
        self.assertGreater(damaged, perfect)
        self.assertGreater(self.value([self.damaged()], "uniform_nll_upper_bound"),
                           self.value([self.seq], "uniform_nll_upper_bound"))

    def test_deletion_is_penalized(self):
        deleted = self.seq[:70] + self.seq[90:]
        self.assertGreater(self.value([deleted]), self.value([self.seq]))

    def test_false_join_is_worse_than_genuine_fragments(self):
        false_join = self.seq[:80] + self.seq[120:]
        fragments = [self.seq[:100], self.seq[60:]]
        false_value = self.value([false_join])
        fragment_value = self.value(fragments)
        self.assertGreater(false_value, fragment_value)
        self.assertEqual(self.score(fragments)["counts"]["components"], 2)

    def test_internal_repeat_is_scored_without_padding(self):
        repeated = self.seq[:60] + self.seq[20:80] + self.seq[60:]
        self.assertGreater(self.value([repeated]), self.value([self.seq]))
        self.assertEqual(self.score([repeated])["counts"]["components"], 1)

    def test_duplicate_and_reverse_complement_contigs_collapse(self):
        once = self.score([self.seq])
        self.assertEqual(once, self.score([self.seq, self.seq]))
        self.assertEqual(once, self.score([rc(self.seq)]))
        self.assertEqual(once["counts"]["components"], 1)

    def test_two_variants_are_both_retained_as_components(self):
        # Seed truncation can favour the contig with fewer exact seeds, so no
        # direction between the two fitted weights is asserted; both variants
        # stay in the simplex and dropping one changes the component count.
        variant = self.damaged()
        report = self.score([self.seq, variant])
        self.assertEqual(report["counts"]["components"], 2)
        self.assertEqual(self.score([self.seq])["counts"]["components"], 1)
        for fold in report["folds"]:
            for label in ("abundance_only", "joint"):
                weights = fold[label]["contig_weights"]
                self.assertEqual(len(weights), 2)
                self.assertTrue(all(weight > 0 for weight in weights))
                self.assertAlmostEqual(sum(weights), 1.)

    def test_one_pair_is_insufficient_not_a_measured_zero(self):
        report = self.score([self.seq], self.pairs[:1])
        self.assertEqual(report["status"], "insufficient_pairs")
        self.assertEqual(report["counts"]["pairs"], 1)
        self.assertEqual(report["counts"]["folds"], 0)
        self.assertTrue(all(value is None
                            for value in report["values"].values()))

    def test_absent_artifacts_are_missing_and_empty_assembly_is_pure_noise(self):
        absent = self.score([], [])
        self.assertEqual(absent["status"], "insufficient_pairs")
        self.assertEqual(absent["counts"], {"pairs": 0, "components": 0,
                                            "bins": 6, "folds": 0})
        self.assertTrue(all(value is None
                            for value in absent["values"].values()))
        empty = self.score([], self.pairs)
        self.assertEqual(empty["status"], "measured")
        self.assertEqual(empty["counts"]["components"], 0)
        self.assertEqual(empty["folds"], [])
        self.assertEqual(len(set(empty["values"].values())), 1)
        self.assertAlmostEqual(empty["values"]["joint_heldout_nll_upper_bound"],
                               24 * math.log(4))

    def test_unmapped_reads_stay_in_the_denominator(self):
        rng = random.Random(999)
        foreign = [(("".join(rng.choice("ACGT") for _ in range(12)), "I" * 12),
                    ("".join(rng.choice("ACGT") for _ in range(12)), "I" * 12))
                   for _ in range(80)]
        with_truth = self.score([self.seq], foreign)
        self.assertEqual(with_truth["counts"]["pairs"], len(foreign))
        self.assertEqual(with_truth["status"], "measured")
        empty = self.score([], foreign)
        self.assertEqual(empty["counts"]["pairs"], len(foreign))
        self.assertEqual(empty["counts"]["components"], 0)
        self.assertEqual(len(set(empty["values"].values())), 1)

    def test_duplicate_read_pairs_remain_in_the_denominator(self):
        repeated = self.pairs + self.pairs[:4]
        report = self.score([self.seq], repeated)
        self.assertEqual(report["counts"]["pairs"], len(repeated))
        self.assertEqual(sum(f["heldout_pairs"] for f in report["folds"]),
                         len(repeated))
        self.assertEqual(self.score([self.seq])["counts"]["pairs"], len(self.pairs))

    def test_budget_refusal_is_unavailable_with_counts(self):
        cfg = Config(k=5, insert_min=16, insert_max=39, max_pairs=100,
                     adapter_trim_min=0, seed_blocks=4,
                     seeded_candidate_budget=0)
        report = ins.evaluate([self.seq], self.pairs, cfg)
        ins.validate(report)
        self.assertEqual(report["status"], "budget_exceeded")
        self.assertEqual(report["counts"], {"pairs": 80, "components": 1,
                                            "bins": 6, "folds": 0})
        self.assertTrue(all(value is None
                            for value in report["values"].values()))
        too_many = ["A" * 40 + "".join("ACGT"[(i >> (2 * j)) & 3] for j in range(4))
                    for i in range(ins.MAX_CONTIGS + 1)]
        self.assertEqual(ins.evaluate(too_many, self.pairs, self.cfg)["status"],
                         "budget_exceeded")

    def test_fit_excludes_heldout_fold(self):
        # Training and held-out distributions are deliberately opposite.
        matrix = np.array([[[-2., -30.]], [[-30., -2.]]] * 10)
        report = ins.crossfit(matrix, np.full(20, -60.), .01)
        self.assertGreater(report["joint_heldout_nll_upper_bound"],
                           report["uniform_nll_upper_bound"])
        self.assertTrue(all(f["train_pairs"] == f["heldout_pairs"] == 10
                            for f in report["folds"]))

    def test_validation_rejects_tampered_reports(self):
        good = self.score([self.seq])
        for mutate in (
            lambda r: r.__setitem__("schema", "other"),
            lambda r: r.__setitem__("policy", "other"),
            lambda r: r.__setitem__("qualification_claim", True),
            lambda r: r["config"].__setitem__("k", 0),
            lambda r: r["config"].__setitem__("k", True),
            lambda r: r["insert_bins"].reverse(),
            lambda r: r["counts"].__setitem__("pairs", True),
            lambda r: r["counts"].__setitem__("pairs", -1),
            lambda r: r["counts"].__setitem__("components", ins.MAX_CONTIGS + 1),
            lambda r: r["counts"].__setitem__("pairs", self.cfg.max_pairs + 1),
            lambda r: r["counts"].__setitem__("folds", 1),
            lambda r: r["values"].pop("uniform_nll_upper_bound"),
            lambda r: r["values"].__setitem__("uniform_nll_upper_bound", None),
            lambda r: r["values"].__setitem__("uniform_nll_upper_bound", -1.),
            lambda r: r["values"].__setitem__("uniform_nll_upper_bound", float("nan")),
            lambda r: r["values"].__setitem__("uniform_nll_upper_bound", "0"),
            lambda r: r["values"].__setitem__("uniform_nll_upper_bound", 10 ** 400),
            lambda r: r["folds"].__setitem__(0, ["abundance_only"]),
            lambda r: r["folds"][0].__setitem__("joint", ["x"]),
            lambda r: r["folds"][0]["joint"]["bin_weights"].__setitem__(0, 10 ** 400),
            lambda r: r.__setitem__("status", "other"),
            lambda r: r.__setitem__("folds", 1),
            lambda r: r["counts"].__setitem__("folds", 0),
            lambda r: r["folds"].pop(),
            lambda r: r["folds"][0].__setitem__("heldout_pairs", 39),
            lambda r: r["folds"][0].__setitem__("train_pairs", 39),
            lambda r: r["folds"][0]["joint"].__setitem__("iterations", 0),
            lambda r: r["folds"][0]["joint"].__setitem__("converged", 1),
            lambda r: r["folds"][0]["joint"].__setitem__("heldout_nll_upper_bound", -1.),
            lambda r: r["folds"][0]["joint"]["bin_weights"].__setitem__(0, 2.),
            lambda r: r["folds"][0]["abundance_only"]["bin_weights"].__setitem__(0, .5),
            lambda r: r["folds"][0]["joint"].__setitem__("contig_weights", [2.]),
        ):
            report = copy.deepcopy(good)
            mutate(report)
            with self.assertRaises(ValueError, msg=str(report)[:300]):
                ins.validate(report)

    def test_matrix_refusals(self):
        for matrix, noise in (
            (np.zeros((2, 1)), np.zeros(2)),
            (np.zeros((2, 1, 0)), np.zeros(2)),
            (np.full((2, 1, 1), np.nan), np.zeros(2)),
            (np.full((2, 1, 1), np.inf), np.zeros(2)),
            (np.zeros((2, 1, 1)), np.array([0., np.inf])),
            (np.zeros((3, 1, 1)), np.zeros(2)),
        ):
            with self.assertRaises(ValueError):
                ins.crossfit(matrix, noise, .01)
        for fraction in (0, 1, -0.1, True, "0.1"):
            with self.assertRaises(ValueError):
                ins.crossfit(np.zeros((2, 1, 1)), np.zeros(2), fraction)

    def test_describe_is_self_contained(self):
        described = ins.describe()
        self.assertEqual(described["schema"], ins.SCHEMA)
        self.assertEqual(described["policy"], ins.POLICY)
        self.assertEqual(set(described["values"]), set(ins.VALUES))
        self.assertEqual(set(described["counts"]), set(ins.COUNTS))
        self.assertEqual(set(described["status"]), set(ins.STATUSES))
        for name, entry in described["values"].items():
            self.assertEqual(entry["unit"], "nats per sampled original pair", name)
            self.assertEqual(entry["direction"], "lower", name)
            self.assertTrue(entry["denominator"], name)
            self.assertTrue(entry["definition"], name)
        self.assertTrue(described["limitations"])


if __name__ == "__main__":
    unittest.main()
