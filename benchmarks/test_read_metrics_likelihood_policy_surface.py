"""Deterministic policy-surface fixtures for probabilistic likelihood diagnostics.

Pins documented units/denominator/missing-vs-zero semantics for the exact
fixed-prior pair marginal and the abundance-fitted mixture diagnostic.
These are independent diagnostics, never qualification gates or a composite.
Synthetic fixtures only; no patient reads, no cohort run.
"""
import math
import random
import unittest

from benchmarks import read_metrics_abundance_mle as abundance
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks.read_metrics_oracle import Config, fragment_count, rc
from benchmarks.assembler_bench import metric_catalog_abundance as abundance_catalog
from benchmarks.assembler_bench import metric_catalog_likelihood as exact_catalog

QUAL = "I"


def _logadd(a, b):
    """log(exp(a)+exp(b)) without overflow: max + log1p(exp(min-max)).

    The exponent is nonpositive, so only the smaller term can underflow,
    where it is negligible.
    """
    hi, lo = max(a, b), min(a, b)
    return hi + math.log1p(math.exp(lo - hi))


def _pairs(genome, cfg, step=1, offset=6):
    out = []
    for i in range(0, len(genome) - (offset + 10), step):
        out.append(((genome[i:i + 10], QUAL * 10),
                    (rc(genome[i + offset:i + offset + 10]), QUAL * 10)))
    return out


class LikelihoodPolicySurfaceTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(20261209)
        self.genome = "".join(rng.choice("ACGT") for _ in range(90))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = _pairs(self.genome, self.cfg)

    def _exact(self, contigs, pairs=None, cfg=None):
        cfg = self.cfg if cfg is None else cfg
        pairs = self.pairs if pairs is None else pairs
        result = exact.evaluate(contigs, pairs, cfg)
        self.assertIs(result["qualification_claim"], False)
        return result

    def test_catalog_units_direction_and_denominator(self):
        ex = exact_catalog.catalog()
        ab = abundance_catalog.catalog()
        for stage in ("covered", "uncovered"):
            self.assertEqual(ex[stage + "_exact_mean_pair_nll"][1], "nats / pair")
            self.assertEqual(ab[stage + "_abundance_fitted_mean_pair_nll"][1], "nats / pair")
            self.assertEqual(ab[stage + "_abundance_cross_fitted_mean_pair_nll"][1], "nats / pair")
            self.assertEqual(ab[stage + "_abundance_uniform_mean_pair_nll"][1], "nats / pair")
        ex_exp = exact_catalog.explanations()
        ab_exp = abundance_catalog.explanations()
        self.assertEqual(ex_exp["covered_exact_mean_pair_nll"][3], "lower")
        self.assertEqual(ab_exp["covered_abundance_fitted_mean_pair_nll"][3], "lower")
        self.assertEqual(ab_exp["covered_abundance_cross_fitted_mean_pair_nll"][3], "lower")
        self.assertEqual(ab_exp["covered_abundance_uniform_mean_pair_nll"][3], "lower")
        self.assertEqual(ab_exp["uncovered_abundance_uniform_mean_pair_nll"][3], "lower")
        # Uniform weights are fixed: an uncertified fit still publishes it,
        # unlike the fitted values; missing stays distinct from zero.
        uni = ab_exp["covered_abundance_uniform_mean_pair_nll"]
        self.assertIn("equal weight", uni[0].lower())
        self.assertIn("uncertified", uni[1].lower())
        self.assertIn("sum of", uni[1].lower())
        self.assertIn("unavailable", ex_exp["covered_exact_mean_pair_nll"][1].lower())
        self.assertIn("sum of", ex_exp["covered_exact_mean_pair_nll"][1].lower())
        # abundance labels state not exact-real arithmetic / not held-out assembly
        self.assertIn("not exact-real arithmetic", ab_exp["covered_abundance_fitted_mean_pair_nll"][0].lower())
        self.assertIn("not a held-out assembly test", ab_exp["covered_abundance_cross_fitted_mean_pair_nll"][0].lower())

    def test_perfect_sequence_measured_finite_nonnegative(self):
        ex = self._exact([self.genome])
        self.assertEqual(ex["exact_status"], "measured")
        self.assertIsInstance(ex["exact_mean_pair_nll"], float)
        self.assertGreaterEqual(ex["exact_mean_pair_nll"], 0.0)
        self.assertTrue(math.isfinite(ex["exact_mean_pair_nll"]))
        self.assertEqual(ex["pairs"], len(self.pairs))

    def test_substitution_deletion_false_join_make_fit_worse(self):
        good = self._exact([self.genome])["exact_mean_pair_nll"]
        sub_seq = list(self.genome)
        sub_seq[30] = "T" if sub_seq[30] != "T" else "A"
        sub = self._exact(["".join(sub_seq)])["exact_mean_pair_nll"]
        deletion = self._exact([self.genome[:40] + self.genome[50:]])["exact_mean_pair_nll"]
        false_join = self._exact([self.genome[:40] + "ACGTACGTACGT" + self.genome[40:]])["exact_mean_pair_nll"]
        self.assertLess(good, sub)
        self.assertLess(good, deletion)
        self.assertLess(good, false_join)

    def test_fragment_lower_bound_is_longer_mate(self):
        # A fragment cannot be shorter than either trimmed mate, even when
        # the configured insert minimum is smaller. It also cannot exceed
        # the contig.
        cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16, insert_max=30,
                     max_pairs=200)
        rng = random.Random(7)
        contig = "".join(rng.choice("ACGT") for _ in range(20))
        pairs = [((contig[:20], QUAL * 20), (rc(contig[10:20]), QUAL * 10))]
        # Only the 20 nt fragment at start zero is feasible: the lower bound
        # is the 20 nt mate, not insert_min=16, and the upper bound is the
        # 20 nt contig, not insert_max=30.
        self.assertEqual(fragment_count(contig, 20, 10, cfg), 1)
        measured = exact.evaluate([contig], pairs, cfg)
        self.assertEqual(measured["exact_status"], "measured")
        # The single feasible fragment is span 20 at start zero, so the
        # measured value is a closed form from the documented model: one
        # emission sum per strand, the 2-strand normalizer, and the 1% noise
        # mixture with a 4^-30 noise component.
        e = 10 ** (-40 / 10)
        complement = str.maketrans("ACGT", "TGCA")
        reverse = contig.translate(complement)[::-1]
        matches = sum(x == y for x, y in zip(contig, reverse))
        matches += sum(x == y for x, y in zip(contig[10:], reverse[10:]))
        total = _logadd(30 * math.log1p(-e),
                        matches * math.log1p(-e)
                        + (30 - matches) * math.log(e / 3)) - math.log(2)
        expected = max(0.0, -_logadd(
            math.log1p(-0.01) + total, math.log(0.01) - 30 * math.log(4)))
        self.assertAlmostEqual(measured["exact_mean_pair_nll"], expected, places=12)
        # A contig shorter than the longer mate has no feasible fragment and
        # falls back to pure noise over (20+10) called bases.
        short = exact.evaluate([contig[:19]], pairs, cfg)
        self.assertEqual(short["exact_status"], "measured")
        self.assertAlmostEqual(short["exact_mean_pair_nll"],
                               30 * math.log(4), places=10)
        self.assertLess(measured["exact_mean_pair_nll"],
                        short["exact_mean_pair_nll"])

    def test_empty_assembly_and_no_reads_are_distinct_missingness(self):
        # empty/nonviable assembly with reads falls back to pure noise but remains measured
        empty = self._exact([])
        self.assertEqual(empty["exact_status"], "measured")
        self.assertIsNotNone(empty["exact_mean_pair_nll"])
        self.assertEqual(empty["pairs"], len(self.pairs))
        # no reads: explicit missingness, not zero
        no_reads = self._exact([self.genome], pairs=[])
        self.assertEqual(no_reads["exact_status"], "no_reads")
        self.assertIsNone(no_reads["exact_mean_pair_nll"])
        self.assertEqual(no_reads["pairs"], 0)

    def test_reverse_complement_duplicate_not_rewarded(self):
        one = self._exact([self.genome])["exact_mean_pair_nll"]
        dup = self._exact([self.genome, rc(self.genome)])["exact_mean_pair_nll"]
        self.assertAlmostEqual(one, dup, places=6)

    def test_unmapped_and_foreign_reads_are_not_zero(self):
        foreign = [("A" * 10, QUAL * 10), ("C" * 10, QUAL * 10)]
        res = self._exact([self.genome], pairs=[foreign for _ in range(5)])
        self.assertEqual(res["exact_status"], "measured")
        self.assertGreater(res["exact_mean_pair_nll"], 0.0)

    def test_repeats_and_fragmented_contigs_are_scored_not_crashed(self):
        # repeated motif: valid assembly; scoring remains finite (repeat handling is model-defined)
        motif = "ACGTGCTA" * 12
        pairs = _pairs(motif, self.cfg)
        whole = self._exact([motif], pairs=pairs)
        self.assertEqual(whole["exact_status"], "measured")
        self.assertTrue(math.isfinite(whole["exact_mean_pair_nll"]))
        # fragmented contigs (coverage gap) score worse than whole when reads span the gap
        frag = self._exact([motif[:35], motif[55:]], pairs=pairs)
        self.assertEqual(frag["exact_status"], "measured")
        self.assertGreater(frag["exact_mean_pair_nll"], whole["exact_mean_pair_nll"])

    def test_abundance_perfect_and_no_reads_semantics(self):
        ab = abundance.evaluate([self.genome], self.pairs, self.cfg)
        self.assertEqual(ab["fitted"]["status"], "fitted")
        self.assertTrue(math.isfinite(ab["fitted"]["mean_log_likelihood"]))
        self.assertIsNotNone(ab["cross_fitted"]["mean_held_out_log_likelihood"])
        # no reads is missing, not zero
        no_reads = abundance.evaluate([self.genome], [], self.cfg)
        self.assertEqual(no_reads["fitted"]["status"], "no_reads")
        self.assertEqual(no_reads["pairs"], 0)
        self.assertIsNone(no_reads["cross_fitted"])

    def _ab_nll(self, contigs, pairs=None):
        pairs = self.pairs if pairs is None else pairs
        result = abundance.evaluate(contigs, pairs, self.cfg)
        self.assertEqual(result["fitted"]["status"], "fitted")
        self.assertIsNotNone(result["uniform_same_model_mean_log_likelihood"])
        self.assertIsNotNone(result["cross_fitted"])
        return (-result["fitted"]["mean_log_likelihood"],
                -result["uniform_same_model_mean_log_likelihood"],
                -result["cross_fitted"]["mean_held_out_log_likelihood"])

    def test_abundance_deletion_false_join_and_fragmentation_worsen(self):
        perfect = self._ab_nll([self.genome])
        for contigs in ([self.genome[:40] + self.genome[50:]],
                        [self.genome[:40] + "ACGTACGTACGT" + self.genome[40:]],
                        [self.genome[:35], self.genome[55:]],
                        [self.genome[:45], self.genome[45:]]):
            for got, base in zip(self._ab_nll(contigs), perfect):
                self.assertGreater(got, base)

    def test_abundance_extra_contig_ignored_by_fit_but_dilutes_uniform(self):
        # The fitted mixture may assign an extraneous contig zero weight, so
        # it does not penalise extra sequence; the fixed uniform weights do.
        perfect = self._ab_nll([self.genome])
        extra = self._ab_nll([self.genome, self.genome[:30] * 2])
        self.assertAlmostEqual(extra[0], perfect[0], places=6)
        self.assertGreater(extra[1], perfect[1])

    def test_abundance_reverse_complement_only_matches_forward(self):
        perfect = self._ab_nll([self.genome])
        for got, base in zip(self._ab_nll([rc(self.genome)]), perfect):
            self.assertAlmostEqual(got, base, places=6)

    def test_abundance_two_variants_and_duplicate_mass(self):
        alt = list(self.genome)
        alt[20] = "T" if alt[20] != "T" else "A"
        alt[60] = "G" if alt[60] != "G" else "C"
        alt = "".join(alt)
        pairs = _pairs(self.genome, self.cfg) + _pairs(alt, self.cfg)
        one = abundance.evaluate([self.genome], pairs, self.cfg)
        both = abundance.evaluate([self.genome, alt], pairs, self.cfg)
        if one["fitted"]["status"] == "fitted" and both["fitted"]["status"] == "fitted":
            # reads from both variants are explained strictly better when
            # both reconstructions are present (fitted, uniform and exact)
            self.assertLess(-both["fitted"]["mean_log_likelihood"],
                            -one["fitted"]["mean_log_likelihood"])
        self.assertLess(-both["uniform_same_model_mean_log_likelihood"],
                        -one["uniform_same_model_mean_log_likelihood"])
        self.assertLess(self._exact([self.genome, alt], pairs=pairs)["exact_mean_pair_nll"],
                        self._exact([self.genome], pairs=pairs)["exact_mean_pair_nll"])
        # duplicate contigs should not gain an advantage over canonical one
        dup = abundance.evaluate([self.genome, self.genome], _pairs(self.genome, self.cfg), self.cfg)
        single = abundance.evaluate([self.genome], _pairs(self.genome, self.cfg), self.cfg)
        if dup["fitted"]["status"] == "fitted" and single["fitted"]["status"] == "fitted":
            self.assertAlmostEqual(dup["fitted"]["mean_log_likelihood"],
                                   single["fitted"]["mean_log_likelihood"], places=6)

    def test_budget_refusal_is_explicit_not_zero(self):
        result = exact.evaluate([self.genome], self.pairs, self.cfg, cell_budget=0)
        self.assertEqual(result["exact_status"], "budget_exceeded")
        self.assertIsNone(result["exact_mean_pair_nll"])
        self.assertEqual(result["pairs"], len(self.pairs))

    def test_low_depth_ambiguous_and_reverse_complement_are_handled(self):
        low = self._exact([self.genome], pairs=self.pairs[:1])
        self.assertIn(low["exact_status"], ("measured", "no_reads"))
        if low["exact_status"] == "measured":
            self.assertGreaterEqual(low["exact_mean_pair_nll"], 0.0)
        amb = "N" * len(self.genome)
        res = self._exact([amb])
        self.assertIn(res["exact_status"], ("measured", "no_reads"))
        rc_only = self._exact([rc(self.genome)])
        fwd = self._exact([self.genome])
        self.assertEqual(rc_only["exact_status"], "measured")
        self.assertEqual(fwd["exact_status"], "measured")
        self.assertAlmostEqual(rc_only["exact_mean_pair_nll"], fwd["exact_mean_pair_nll"], places=6)


if __name__ == "__main__":
    unittest.main()
