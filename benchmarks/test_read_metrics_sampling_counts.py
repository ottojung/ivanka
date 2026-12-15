"""Shared sampling provenance on the additive support-count surface.

The sampled pair count is the denominator every sampled-pair fraction
already uses; the original pair count is published only from an explicit
bottom-k sampling record. Missing stays distinct from zero, and a record
that disagrees with the bounded sample is refused at the snapshot
boundary. Synthetic fixtures only; no patient reads.
"""
import copy
import random
import unittest

from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.read_metrics_oracle import Config, evaluate, rc


def make_case(seed=20261215, length=80):
    rng = random.Random(seed)
    genome = "".join(rng.choice("ACGT") for _ in range(length))
    cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                 insert_max=16, max_pairs=200)
    pairs = [((genome[i:i + 10], "I" * 10),
              (rc(genome[i + 6:i + 16]), "I" * 10))
             for i in range(len(genome) - 15)]
    return genome, cfg, pairs


class SamplingCountTests(unittest.TestCase):
    def setUp(self):
        self.genome, self.cfg, self.pairs = make_case()
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.kmer = kmer.evaluate([self.genome], self.pairs, self.cfg)
        kmer.validate(self.kmer)

    def record(self, v1=None, kmer_report=None):
        return {
            "status": "measured",
            "report": self.v1 if v1 is None else v1,
            "v2": self.kmer if kmer_report is None else kmer_report,
        }

    def counts(self, record, **kwargs):
        return stage.support_count_snapshot_values(
            {"covered": record, "uncovered": record},
            include_sampling=True, **kwargs)

    def test_default_mapping_does_not_add_sampling_keys(self):
        plain = stage.support_count_snapshot_values(
            {"covered": self.record(), "uncovered": self.record()},
            include_v2=True)
        self.assertNotIn("covered_sampled_pairs", plain)
        self.assertNotIn("covered_original_pairs", plain)

    def test_sampled_pairs_is_the_shared_denominator(self):
        values = self.counts(self.record())
        self.assertEqual(values["covered_sampled_pairs"], len(self.pairs))
        self.assertEqual(values["uncovered_sampled_pairs"], len(self.pairs))
        # No sampling record is bound: missing, never zero.
        self.assertIsNone(values["covered_original_pairs"])
        self.assertIsNone(values["uncovered_original_pairs"])

    def truncated(self, original=None, max_pairs=25):
        cfg = Config(**{**self.cfg.__dict__, "max_pairs": max_pairs})
        report = evaluate([self.genome], self.pairs[:max_pairs], cfg)
        self.assertEqual(report["counts"]["pairs"], max_pairs)
        report["sampling"] = {
            "method": "bottom-k",
            "original_pair_count": (len(self.pairs) if original is None
                                    else original)}
        return report

    def test_sampling_record_publishes_the_full_library(self):
        report = self.truncated()
        values = self.counts(self.record(v1=report))
        self.assertEqual(values["covered_sampled_pairs"], 25)
        self.assertEqual(values["covered_original_pairs"], len(self.pairs))

    def test_non_bottomk_or_inconsistent_sampling_is_refused(self):
        prefix = copy.deepcopy(self.v1)
        prefix["sampling"] = {"method": "prefix",
                              "original_pair_count": len(self.pairs)}
        with self.assertRaisesRegex(ValueError, "bottom-k"):
            self.counts(self.record(v1=prefix))
        short = copy.deepcopy(self.v1)
        short["sampling"] = {"method": "bottom-k",
                             "original_pair_count": len(self.pairs) - 1}
        with self.assertRaisesRegex(ValueError, "bounded sample"):
            self.counts(self.record(v1=short))
        negative = copy.deepcopy(self.v1)
        negative["sampling"] = {"method": "bottom-k",
                                "original_pair_count": -1}
        with self.assertRaisesRegex(ValueError, "original pair count"):
            self.counts(self.record(v1=negative))

    def test_contradictory_sampled_pairs_subfield_is_refused(self):
        for recorded in (64, "65", None, 999, True):
            report = copy.deepcopy(self.v1)
            report["sampling"] = {"method": "bottom-k",
                                  "sampled_pairs": recorded,
                                  "original_pair_count": len(self.pairs)}
            with self.assertRaisesRegex(
                    ValueError, "sampled_pairs differs"):
                self.counts(self.record(v1=report))
        consistent = copy.deepcopy(self.v1)
        consistent["sampling"] = {"method": "bottom-k",
                                  "sampled_pairs": len(self.pairs),
                                  "original_pair_count": len(self.pairs)}
        values = self.counts(self.record(v1=consistent))
        self.assertEqual(values["covered_original_pairs"], len(self.pairs))

    def test_mistyped_config_values_are_refused(self):
        for mistyped in (1000.0, True):
            report = copy.deepcopy(self.v1)
            report["config"] = {**self.v1["config"],
                                "max_pairs": mistyped}
            report["sampling"] = {"method": "bottom-k",
                                  "original_pair_count": len(self.pairs)}
            with self.assertRaisesRegex(
                    ValueError, "configuration is not canonical"):
                self.counts(self.record(v1=report))

    def test_stages_must_agree_on_the_original_library(self):
        covered = self.truncated()
        uncovered = self.truncated(original=len(self.pairs) + 1)
        with self.assertRaisesRegex(ValueError, "differ across stages"):
            stage.support_count_snapshot_values(
                {"covered": {"status": "measured", "report": covered},
                 "uncovered": {"status": "measured", "report": uncovered}},
                include_sampling=True)

    def test_family_sampling_record_must_agree_with_the_v1_sample(self):
        report = self.truncated()
        cfg = Config(**{**self.cfg.__dict__, "max_pairs": 25})
        family = kmer.evaluate([self.genome], self.pairs[:25], cfg)
        family["sampling"] = {"method": "bottom-k",
                              "original_pair_count": len(self.pairs) + 1}
        kmer.validate(family)
        with self.assertRaisesRegex(ValueError, "differs across evidence"):
            self.counts(self.record(v1=report, kmer_report=family),
                        include_v2=True)

    def test_no_reads_is_a_measured_zero_sample(self):
        empty = evaluate([self.genome], [], self.cfg)
        empty["sampling"] = {"method": "bottom-k", "original_pair_count": 0}
        values = self.counts(self.record(v1=empty))
        self.assertEqual(values["covered_sampled_pairs"], 0)
        self.assertEqual(values["covered_original_pairs"], 0)

    def test_unavailable_stage_maps_sampling_to_missing(self):
        values = self.counts({"status": "unavailable", "report": None})
        for key in ("sampled_pairs", "original_pairs"):
            self.assertIsNone(values["covered_" + key])
            self.assertIsNone(values["uncovered_" + key])

    def test_native_sampling_counts_keep_the_same_contract(self):
        record = self.record()
        values = stage.native_support_count_values(record,
                                                   include_sampling=True)
        self.assertEqual(values["native_sampled_pairs"], len(self.pairs))
        self.assertIsNone(values["native_original_pairs"])
        record["report"] = copy.deepcopy(self.v1)
        record["report"]["sampling"] = {
            "method": "bottom-k", "original_pair_count": len(self.pairs)}
        values = stage.native_support_count_values(record,
                                                   include_sampling=True)
        self.assertEqual(values["native_original_pairs"], len(self.pairs))
        absent = stage.native_support_count_values(
            {"status": "unavailable", "report": None},
            include_sampling=True)
        self.assertIsNone(absent["native_sampled_pairs"])
        self.assertIsNone(absent["native_original_pairs"])


if __name__ == "__main__":
    unittest.main()
