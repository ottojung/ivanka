"""Cross-family contract lock for the five reference-independent read metrics.

One deterministic synthetic case is scored by every family - k-mer support,
continuity support, paired consistency version 2 and version 3, exact
fixed-prior likelihood and abundance-fitted likelihood - so the shared
original-pair sample and the documented missing-versus-zero boundaries are
checked together instead of only family by family. Test-only: no evaluator,
schema, threshold, gate, ranking, default, composite, MiCall artifact or
qualification policy changes.
"""
from dataclasses import replace
import random
import unittest

from benchmarks import read_metrics_abundance_mle as abundance
from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_paired_consistency as paired_v2
from benchmarks import read_metrics_paired_consistency_v3 as paired_v3
from benchmarks import read_metrics_stage_policy as stage_policy
from benchmarks.read_metrics_oracle import Config, rc

CFG = replace(Config(), k=15, min_pairs=1, max_pairs=32,
              max_assembly_bases=2000, adapter_trim_min=0)
SUPPORT = (("kmer", kmer), ("continuity", continuity),
           ("paired_v2", paired_v2), ("paired_v3", paired_v3))
PAIRED = (("paired_v2", paired_v2), ("paired_v3", paired_v3))
QUAL = "I"


def _truth():
    rng = random.Random(20261212)
    return "".join(rng.choice("ACGT") for _ in range(400))


def _pairs(count=16):
    truth = _truth()
    rng = random.Random(424242)
    out = []
    for _ in range(count):
        length = rng.randint(150, 300)
        start = rng.randint(0, len(truth) - length)
        fragment = truth[start:start + length]
        left, right = fragment[:60], rc(fragment[-60:])
        out.append(((left, QUAL * len(left)), (right, QUAL * len(right))))
    return out


def _support_values(module, contigs, pairs):
    report = module.evaluate(contigs, pairs, CFG)
    module.validate(report)
    return report["status"], report["values"], report["counts"]["pairs"]


def _exact_values(contigs, pairs):
    report = exact.evaluate(contigs, pairs, CFG, compare_seeded=False)
    return (report["exact_status"],
            {"exact_mean_pair_nll": report["exact_mean_pair_nll"]},
            report["pairs"])


def _abundance_values(contigs, pairs):
    report = abundance.evaluate(contigs, pairs, CFG)
    fitted, held = report["fitted"], report["cross_fitted"]
    return (fitted["status"],
            {"fitted_mean_log_likelihood": fitted["mean_log_likelihood"],
             "uniform_mean_log_likelihood":
                 report["uniform_same_model_mean_log_likelihood"],
             "cross_fitted_mean_log_likelihood":
                 held["mean_held_out_log_likelihood"] if held else None},
            report["pairs"])


FAMILIES = tuple((name, lambda seqs, reads, module=module:
                  _support_values(module, seqs, reads))
                 for name, module in SUPPORT) + (
    ("exact", _exact_values), ("abundance", _abundance_values))


class FiveMetricContractTests(unittest.TestCase):
    def test_one_original_pair_sample_reaches_every_family(self):
        # Every family sees exactly the same sampled original pairs. Support
        # fractions divide by distinct molecules, the likelihoods average
        # over all sampled pairs, so the raw pair count is the shared fact.
        reads = _pairs()
        for name, measure in FAMILIES:
            with self.subTest(family=name):
                self.assertEqual(measure([_truth()], reads)[2], len(reads))

    def test_reverse_complement_assembly_is_invariant_in_every_family(self):
        # An assembly and its reverse complement are the same physical
        # contig; no family may prefer one strand.
        truth, reads = _truth(), _pairs()
        for name, measure in FAMILIES:
            with self.subTest(family=name):
                forward = measure([truth], reads)
                reverse = measure([rc(truth)], reads)
                self.assertEqual(forward[0], reverse[0])
                self.assertEqual(forward[1], reverse[1])

    def test_exact_duplicate_reverse_complement_contig_adds_no_evidence(self):
        # Appending the reverse-complement copy of a contig is not new
        # evidence in any family: every evaluator collapses the duplicate
        # before scoring, which the values alone cannot distinguish from
        # symmetric redundancy, so the support counts and the abundance
        # component count are checked as well.
        truth, reads = _truth(), _pairs()
        for name, module in SUPPORT:
            with self.subTest(family=name):
                once = module.evaluate([truth], reads, CFG)
                twice = module.evaluate([truth, rc(truth)], reads, CFG)
                self.assertEqual(once["counts"], twice["counts"])
                self.assertEqual(once["values"], twice["values"])
        once = abundance.evaluate([truth], reads, CFG)
        twice = abundance.evaluate([truth, rc(truth)], reads, CFG)
        self.assertEqual(once["components"], twice["components"])
        self.assertEqual(once["fitted"]["mean_log_likelihood"],
                         twice["fitted"]["mean_log_likelihood"])
        once = _exact_values([truth], reads)
        twice = _exact_values([truth, rc(truth)], reads)
        self.assertEqual((once[0], once[1]), (twice[0], twice[1]))

    def test_duplicate_read_pairs_count_once_for_support_not_for_means(self):
        # Support fractions divide by distinct molecules, so four repeated
        # pairs leave them unchanged. Likelihood means are per pair and each
        # duplicate contributes the identical score, so they are unchanged
        # too, while the raw sampled pair count grows.
        reads = _pairs()
        repeated = reads + reads[:4]
        for name, module in SUPPORT:
            with self.subTest(family=name):
                report = module.evaluate([_truth()], repeated, CFG)
                self.assertEqual(report["counts"]["pairs"], len(repeated))
                self.assertEqual(report["counts"]["distinct_molecules"],
                                 len(reads))
                self.assertEqual(report["counts"]["duplicate_pairs"], 4)
                once = module.evaluate([_truth()], reads, CFG)
                for key, value in once["values"].items():
                    self.assertEqual(report["values"][key], value)
        once = _exact_values([_truth()], reads)
        repeated_values = _exact_values([_truth()], repeated)
        self.assertEqual(repeated_values[2], len(repeated))
        self.assertAlmostEqual(repeated_values[1]["exact_mean_pair_nll"],
                               once[1]["exact_mean_pair_nll"], places=12)
        # Cross-fitted folds are assigned by pair order, so the held-out mean
        # is not invariant to appending pairs in general; only the fitted and
        # uniform means are pinned here.
        once = _abundance_values([_truth()], reads)
        repeated_values = _abundance_values([_truth()], repeated)
        self.assertEqual(repeated_values[2], len(repeated))
        for key in ("fitted_mean_log_likelihood",
                    "uniform_mean_log_likelihood"):
            self.assertAlmostEqual(repeated_values[1][key], once[1][key],
                                   places=12)

    def test_no_reads_is_missing_at_every_publication_boundary(self):
        # No sampled pairs is unavailable everywhere, never a measured zero.
        # Likelihood evidence is checked after its publication adapter, which
        # is the boundary that maps a zero-pair calculation to missing.
        truth = _truth()
        for name, module in SUPPORT:
            with self.subTest(family=name):
                status, values, pairs = _support_values(module, [truth], [])
                self.assertEqual(status, "no_reads")
                self.assertEqual(pairs, 0)
                self.assertTrue(all(value is None
                                    for value in values.values()))
        exact_report = stage_policy._v2_likelihood_report(
            exact.evaluate([truth], [], CFG, compare_seeded=False))
        self.assertEqual(exact_report["status"], "no_reads")
        self.assertEqual(exact_report["counts"]["pairs"], 0)
        self.assertTrue(all(value is None
                            for value in exact_report["values"].values()))
        abundance_report = stage_policy._v2_abundance_likelihood_report(
            abundance.evaluate([truth], [], CFG))
        self.assertEqual(abundance_report["status"], "no_reads")
        self.assertEqual(abundance_report["counts"]["pairs"], 0)
        self.assertTrue(all(value is None
                            for value in abundance_report["values"].values()))

    def test_foreign_reads_stay_in_the_denominator_as_measured_zeros(self):
        # Unmapped or foreign reads are never dropped from the sample: the
        # denominator is unchanged and the support values are measured zero
        # (a missing junction fraction stays None because no junction exists).
        truth = _truth()
        rng = random.Random(999)
        foreign = [(("".join(rng.choice("ACGT") for _ in range(60)), QUAL * 60),
                    ("".join(rng.choice("ACGT") for _ in range(60)), QUAL * 60))
                   for _ in range(16)]
        for name, measure in FAMILIES:
            with self.subTest(family=name):
                self.assertEqual(measure([truth], foreign)[2], len(foreign))
        self.assertEqual(
            _support_values(kmer, [truth], foreign)[1]["molecule_kmer_recall"],
            0.0)
        continuity_values = _support_values(continuity, [truth], foreign)[1]
        self.assertEqual(continuity_values["nonredundant_supported_nt"], 0)
        self.assertIsNone(continuity_values["junction_supported_fraction"])
        for name, module in PAIRED:
            with self.subTest(family=name):
                values = _support_values(module, [truth], foreign)[1]
                self.assertEqual(values["joint_placement_fraction"], 0.0)
                self.assertEqual(values["mate_concordant_fraction"], 0.0)
        exact_nll = _exact_values([truth], foreign)[1]["exact_mean_pair_nll"]
        self.assertGreater(exact_nll, 0)

    def test_empty_assembly_with_reads_is_measured_where_documented(self):
        # An empty assembly is a real assembly with no sequence: support and
        # paired values are measured zeros (undefined denominators stay
        # None), the exact likelihood is the pure-noise value, and the
        # abundance fit has zero components whose raw uniform value is
        # undefined; the publication adapter maps that uniform value to the
        # same pure-noise value. This is distinct from no reads.
        reads = _pairs()
        status, values, pairs = _support_values(kmer, [], reads)
        self.assertEqual((status, pairs), ("measured", len(reads)))
        self.assertEqual(values["molecule_kmer_recall"], 0.0)
        self.assertIsNone(values["molecule_kmer_precision"])
        self.assertIsNone(values["assembly_kmer_observed_fraction"])
        self.assertEqual(values["read_kmer_reliable_fraction"], 1.0)
        status, values, _ = _support_values(continuity, [], reads)
        self.assertEqual(status, "measured")
        self.assertEqual(values["nonredundant_supported_nt"], 0)
        self.assertEqual(values["longest_supported_segment_nt"], 0)
        self.assertIsNone(values["assembly_supported_fraction"])
        self.assertEqual(values["read_word_covered_fraction"], 0.0)
        self.assertIsNone(values["junction_supported_fraction"])
        for name, module in PAIRED:
            with self.subTest(family=name):
                status, values, _ = _support_values(module, [], reads)
                self.assertEqual(status, "measured")
                self.assertTrue(all(value == 0.0
                                    for value in values.values()))
        exact_status, exact_values, exact_pairs = _exact_values([], reads)
        self.assertEqual((exact_status, exact_pairs), ("measured", len(reads)))
        exact_nll = exact_values["exact_mean_pair_nll"]
        self.assertGreater(exact_nll, 0)
        abundance_report = abundance.evaluate([], reads, CFG)
        self.assertEqual(abundance_report["components"], 0)
        self.assertEqual(abundance_report["pairs"], len(reads))
        self.assertIsNone(
            abundance_report["uniform_same_model_mean_log_likelihood"])
        self.assertLess(abundance_report["fitted"]["mean_log_likelihood"], 0)
        # Both likelihoods reduce to the same pure-noise model here, so the
        # exact NLL and the negative fitted mean log likelihood agree, and
        # the adapter publishes the uniform value as that same pure noise.
        self.assertAlmostEqual(
            exact_nll, -abundance_report["fitted"]["mean_log_likelihood"],
            places=12)
        adapted = stage_policy._v2_abundance_likelihood_report(abundance_report)
        self.assertEqual(adapted["status"], "measured")
        self.assertAlmostEqual(
            adapted["values"]["abundance_uniform_mean_pair_nll"],
            exact_nll, places=12)


if __name__ == "__main__":
    unittest.main()
