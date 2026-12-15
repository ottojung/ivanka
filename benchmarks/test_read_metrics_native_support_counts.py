"""Native-stage diagnostics plus break/support-count publication.

Additive diagnostic-only surface: native contigs are reported separately on
the same shared original-pair sample with explicit unauthenticated
provenance, and already-computed break/support counts are published as
integer diagnostics. No signed snapshot, qualification, MiCall or resource
change. Synthetic fixtures only.
"""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_paired_consistency_v3 as paired_v3
from benchmarks import read_metrics_stage_policy as stage
from benchmarks.assembler_bench import metric_catalog_native as native_catalog
from benchmarks.assembler_bench import metric_catalog_support_counts as counts_catalog
from benchmarks.read_metrics_oracle import Config, evaluate, rc

QUAL = "I"
SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


def make_case(seed=20261209, length=80):
    rng = random.Random(seed)
    genome = "".join(rng.choice("ACGT") for _ in range(length))
    cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                 insert_max=16, max_pairs=200)
    pairs = [((genome[i:i + 10], QUAL * 10),
              (rc(genome[i + 6:i + 16]), QUAL * 10))
             for i in range(len(genome) - 15)]
    return genome, cfg, pairs


def mutate_base(base):
    alt = {"A": "C", "C": "A", "G": "T", "T": "G"}
    return alt[base]


class NativeSupportCountTests(unittest.TestCase):
    def setUp(self):
        self.genome, self.cfg, self.pairs = make_case()
        self.v1 = evaluate([self.genome], self.pairs, self.cfg)
        self.kmer = kmer.evaluate([self.genome], self.pairs, self.cfg)
        self.cont = continuity.evaluate([self.genome], self.pairs, self.cfg)
        self.paired = paired.evaluate([self.genome], self.pairs, self.cfg)
        kmer.validate(self.kmer)
        continuity.validate(self.cont)
        paired.validate(self.paired)

    def record(self, contigs, v1=None):
        if v1 is None:
            v1 = evaluate(contigs, self.pairs, self.cfg)
        return {
            "status": "measured",
            "report": v1,
            "v2": kmer.evaluate(contigs, self.pairs, self.cfg),
            "v2_continuity": continuity.evaluate(contigs, self.pairs, self.cfg),
            "v2_paired_consistency": paired.evaluate(contigs, self.pairs, self.cfg),
        }

    def test_perfect_native_matches_final_values(self):
        rec = self.record([self.genome])
        native = stage.native_diagnostic_values(
            rec, reference_pairs=len(self.pairs),
            include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        self.assertEqual(native["native_molecule_kmer_recall"], 1)
        self.assertEqual(native["native_joint_placement_fraction"], 1)
        # support counts are integers, missing distinct from zero
        counts = stage.support_count_snapshot_values(
            {"covered": rec, "uncovered": rec},
            include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        self.assertEqual(counts["covered_unsupported_joins"], 0)
        self.assertIsInstance(counts["covered_repeat_breaks"], int)
        self.assertGreaterEqual(counts["covered_repeat_breaks"], 0)
        self.assertIsInstance(counts["covered_assembly_kmers_reliable"], int)
        # native counts agree with final counts on identical sequence
        native_counts = stage.native_support_count_values(
            rec, include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        self.assertEqual(native_counts["native_unsupported_joins"],
                         counts["covered_unsupported_joins"])
        self.assertEqual(native_counts["native_assembly_kmers_reliable"],
                         counts["covered_assembly_kmers_reliable"])

    def test_substitution_native_differs_but_shares_sample(self):
        sub = self.genome[:10] + mutate_base(self.genome[10]) + self.genome[11:]
        rec_final = self.record([self.genome])
        rec_native = self.record([sub])
        native = stage.native_diagnostic_values(
            rec_native, reference_pairs=len(self.pairs),
            include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        # native still measured (not missing) but precision below perfect
        self.assertLess(native["native_molecule_kmer_precision"], 1)
        self.assertIsNotNone(native["native_molecule_kmer_precision"])
        # denominator agreement enforced
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(rec_native, reference_pairs=len(self.pairs) + 1,
                                           include_v2=True)
        # final snapshot still rejects native stage names
        with self.assertRaises(ValueError):
            stage.snapshot_values({"covered": rec_final, "native": rec_native})

    def test_false_join_break_is_published_not_hidden(self):
        # Small k=3 fixture where both boundary k-mers are reliable from
        # different reads but the junction link never appears: the break is
        # an unsupported join, not a repeat, and it must be published.
        from dataclasses import replace
        cfg = replace(self.cfg, k=3, min_pairs=3, insert_min=16, insert_max=16)
        def molecule(seq, quality="I"):
            return ((seq, quality * len(seq)), (rc(seq), quality * len(seq)))
        def molecules(seq, count):
            return [molecule(seq, q) for q in ("I", "J", "K", "L", "M")[:count]]
        reads = molecules("AACG", 3) + molecules("TACC", 3)
        contigs = ["AACC"]
        rec = {
            "status": "measured",
            "report": evaluate(contigs, reads, cfg),
            "v2": kmer.evaluate(contigs, reads, cfg),
            "v2_continuity": continuity.evaluate(contigs, reads, cfg),
            "v2_paired_consistency": paired.evaluate(contigs, reads, cfg),
        }
        counts = stage.support_count_snapshot_values(
            {"covered": rec, "uncovered": rec},
            include_v2_continuity=True)
        self.assertEqual(counts["covered_unsupported_joins"], 1)
        self.assertEqual(counts["covered_repeat_breaks"], 0)
        native_counts = stage.native_support_count_values(
            rec, include_v2_continuity=True)
        self.assertEqual(native_counts["native_unsupported_joins"], 1)

    def test_fragments_repeats_duplicates_two_variants_revcomp(self):
        half = len(self.genome) // 2
        frags = [self.genome[:half], self.genome[half:]]
        rec_frag = self.record(frags)
        # fragments: distinct segments exist, no crash, counts are ints
        c = stage.support_count_snapshot_values(
            {"covered": rec_frag, "uncovered": rec_frag},
            include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        self.assertEqual(c["covered_distinct_segments"], 3)
        # repeats: duplicated contig collapses for values but counts stay consistent
        rec_rep = self.record([self.genome, self.genome])
        n_rep = stage.native_diagnostic_values(rec_rep, include_v2=True)
        self.assertIsNotNone(n_rep["native_molecule_kmer_precision"])
        # exact duplicates in reads collapse to one molecule
        dup_pairs = [self.pairs[0]] * 5 + self.pairs[1:]
        rec_dup = {
            "status": "measured",
            "report": evaluate([self.genome], dup_pairs, self.cfg),
            "v2": kmer.evaluate([self.genome], dup_pairs, self.cfg),
            "v2_continuity": continuity.evaluate([self.genome], dup_pairs, self.cfg),
            "v2_paired_consistency": paired.evaluate([self.genome], dup_pairs, self.cfg),
        }
        self.assertEqual(rec_dup["v2"]["counts"]["duplicate_pairs"], 4)
        dup_counts = stage.native_support_count_values(
            rec_dup, include_v2=True, include_v2_paired_consistency=True)
        self.assertEqual(dup_counts["native_duplicate_pairs"], 4)
        # two variants: second haplotype with one substitution
        var = self.genome[:40] + mutate_base(self.genome[40]) + self.genome[41:]
        rec_var = self.record([self.genome, var])
        vc = stage.support_count_snapshot_values(
            {"covered": rec_var, "uncovered": rec_var},
            include_v2_continuity=True)
        self.assertEqual(vc["covered_variant_segments"], 1)
        # reverse complement collapses to same values as forward
        rec_rc = self.record([rc(self.genome)])
        n_fwd = stage.native_diagnostic_values(self.record([self.genome]), include_v2=True)
        n_rc = stage.native_diagnostic_values(rec_rc, include_v2=True)
        self.assertEqual(n_fwd["native_molecule_kmer_recall"],
                         n_rc["native_molecule_kmer_recall"])

    def test_low_depth_unmapped_absent_and_empty(self):
        # low depth: single pair cannot reach reliability, recall missing not zero
        one_pair = [self.pairs[0]]
        # with min_pairs=1 a single pair is still measured; use stricter cfg for low-depth
        from dataclasses import replace
        strict = replace(self.cfg, min_pairs=3)
        low = kmer.evaluate([self.genome], one_pair, strict)
        self.assertIsNone(low["values"]["molecule_kmer_recall"])
        # unmapped reads: foreign sequence supports nothing but stays in denominator
        foreign = "G" * 10
        foreign_pairs = [((foreign, QUAL * 10), (rc(foreign), QUAL * 10))]
        # build full record on foreign sample
        rec_foreign = {
            "status": "measured",
            "report": evaluate([self.genome], foreign_pairs, self.cfg),
            "v2": kmer.evaluate([self.genome], foreign_pairs, self.cfg),
            "v2_continuity": continuity.evaluate([self.genome], foreign_pairs, self.cfg),
            "v2_paired_consistency": paired.evaluate([self.genome], foreign_pairs, self.cfg),
        }
        n_foreign = stage.native_diagnostic_values(rec_foreign, include_v2=True,
                                                   include_v2_paired_consistency=True)
        self.assertEqual(n_foreign["native_molecule_kmer_recall"], 0)
        # absent artifact is missing, never zero
        absent = {"status": "unavailable", "report": None,
                  "v2": None, "v2_continuity": None, "v2_paired_consistency": None}
        n_absent = stage.native_diagnostic_values(absent, include_v2=True,
                                                  include_v2_continuity=True,
                                                  include_v2_paired_consistency=True)
        self.assertIsNone(n_absent["native_molecule_kmer_recall"])
        c_absent = stage.support_count_snapshot_values(
            {"covered": absent, "uncovered": absent},
            include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True)
        self.assertIsNone(c_absent["covered_unsupported_joins"])
        self.assertIsNone(c_absent["covered_assembly_kmers_reliable"])
        # empty assembly is measured zero for recall, not missing
        rec_empty = self.record([])
        n_empty = stage.native_diagnostic_values(rec_empty, include_v2=True)
        self.assertEqual(n_empty["native_molecule_kmer_recall"], 0)

    def test_deletion_and_ambiguous_bases_are_counted(self):
        # deletion in assembly breaks placement but stays measured
        deleted = self.genome[:30] + self.genome[40:]
        rec_del = self.record([deleted])
        n_del = stage.native_diagnostic_values(rec_del, include_v2_paired_consistency=True)
        self.assertAlmostEqual(n_del["native_joint_placement_fraction"], 40 / 65)
        # ambiguous N windows are counted, not silently dropped
        n_asm = self.genome[:20] + "N" * 7 + self.genome[27:]
        rec_n = self.record([n_asm])
        self.assertGreater(rec_n["v2"]["counts"]["assembly_ambiguous_windows"], 0)
        c_n = stage.support_count_snapshot_values(
            {"covered": rec_n, "uncovered": rec_n}, include_v2=True)
        self.assertGreater(c_n["covered_assembly_ambiguous_windows"], 0)

    def test_policy_descriptions_and_catalogues_stay_diagnostic(self):
        native_policy = stage.describe_native_stage_policy()
        self.assertEqual(native_policy["stage"], "native")
        self.assertIn("unauthenticated", native_policy["provenance"])
        self.assertIn("native_v3_", native_policy["values"])
        self.assertFalse("qualification_claim" in native_policy or False)
        counts_policy = stage.describe_support_count_policy()
        self.assertIn("unsupported_joins", counts_policy["counts"])
        self.assertIn("assembly_kmers_absent", counts_policy["counts"])
        published = (set(stage.CONTINUITY_BREAK_COUNT_KEYS)
                     | set(stage.PAIRED_REASON_COUNT_KEYS)
                     | set(stage.KMER_STRATA_COUNT_KEYS)
                     | set(stage.SAMPLING_COUNT_KEYS))
        self.assertEqual(set(counts_policy["counts"]), published)
        # catalogues are standalone and never merged into the signed catalogue
        from benchmarks.assembler_bench import public_metrics
        signed = set(public_metrics.CATALOG)
        self.assertNotIn("native_molecule_kmer_recall", signed)
        self.assertNotIn("covered_unsupported_joins", signed)
        self.assertIn("native_molecule_kmer_recall", native_catalog.catalog())
        self.assertIn("covered_unsupported_joins", counts_catalog.catalog())
        self.assertTrue(set(native_catalog.catalog()).isdisjoint(signed))
        self.assertTrue(set(counts_catalog.catalog()).isdisjoint(signed))
        # website carries human-readable entries for the new keys
        from pathlib import Path
        site_text = (Path(__file__).resolve().parents[1] / "site" / "bench"
                     / "metric_descriptions.js").read_text()
        self.assertIn("covered_unsupported_joins", site_text)
        self.assertIn("native_molecule_kmer_recall", site_text)
        self.assertIn("native_unsupported_joins", site_text)

    def test_every_native_value_key_is_catalogued_and_documented(self):
        value_keys = (list(stage.SNAPSHOT_KEYS)
                      + list(stage.V2_SNAPSHOT_KEYS)
                      + list(stage.V2_CONTINUITY_SNAPSHOT_KEYS)
                      + list(stage.V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS)
                      + list(stage.V2_LIKELIHOOD_SNAPSHOT_KEYS)
                      + list(stage.V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS)
                      + list(stage.ABUNDANCE_COMPLEXITY_KEYS)
                      + list(stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS))
        catalog = native_catalog.catalog()
        self.assertEqual(set(catalog), {"native_" + key for key in value_keys})
        self.assertEqual(set(native_catalog.explanations()), set(catalog))
        # The v3 entries keep the final-stage v3 unit and direction exactly.
        from benchmarks.assembler_bench import metric_catalog_paired_v3
        final_v3 = {key: (unit, direction)
                    for key, _, unit, direction, *_ in
                    metric_catalog_paired_v3.METRICS}
        native = {key: (unit, direction)
                  for key, _, unit, direction in native_catalog.METRICS}
        for key, expected in final_v3.items():
            self.assertEqual(native["v3_" + key], expected)
        # Every native value and count key has both a reader explanation and a
        # technical entry; the module's get() throws when either is missing.
        count_keys = (set(stage.KMER_STRATA_COUNT_KEYS)
                      | set(stage.CONTINUITY_BREAK_COUNT_KEYS)
                      | set(stage.PAIRED_REASON_COUNT_KEYS)
                      | set(stage.SAMPLING_COUNT_KEYS))
        keys = sorted(set(catalog)
                      | {"native_" + key for key in count_keys})
        if shutil.which("node"):
            script = """
const copy = require(process.argv[1]);
for (const key of JSON.parse(process.argv[2])) {
  const pair = copy.get(key);
  if (!pair || !pair[0] || !pair[1] || !pair[2]) throw new Error("missing " + key);
}
"""
            result = subprocess.run(
                ["node", "-e", script, str(SITE / "metric_descriptions.js"),
                 json.dumps(keys)],
                capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_native_v3_readback_keeps_missing_distinct_from_zero(self):
        report = paired_v3.evaluate([self.genome], self.pairs, self.cfg)
        paired_v3.validate(report)
        rec = self.record([self.genome])
        rec["v3_paired_consistency"] = report
        native = stage.native_diagnostic_values(
            rec, include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        for key, value in report["values"].items():
            self.assertEqual(native["native_v3_" + key], value)
        self.assertEqual(native["native_v3_placement_representations"],
                         report["counts"]["placement_representations"])
        self.assertEqual(
            {key for key in native if key.startswith("native_v3_")},
            {"native_" + key
             for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS})
        # No reads: fractions are missing, the representation count is a
        # measured zero rather than missing.
        no_reads = paired_v3.evaluate([self.genome], [], self.cfg)
        rec_none = {
            "status": "measured",
            "report": evaluate([self.genome], [], self.cfg),
            "v2_paired_consistency": paired.evaluate([self.genome], [],
                                                     self.cfg),
            "v3_paired_consistency": no_reads,
        }
        native_none = stage.native_diagnostic_values(
            rec_none, include_v2_paired_consistency=True,
            include_v3_paired_consistency=True)
        for key in ("joint_placement_fraction", "unique_placement_fraction",
                    "ambiguous_placement_fraction",
                    "mate_concordant_fraction"):
            self.assertIsNone(native_none["native_v3_" + key])
        self.assertEqual(native_none["native_v3_placement_representations"], 0)
        # An absent native artifact maps every v3 key to missing, never zero,
        # and an unavailable record must not smuggle v3 evidence.
        absent = {"status": "unavailable", "report": None,
                  "v3_paired_consistency": None}
        native_absent = stage.native_diagnostic_values(
            absent, include_v3_paired_consistency=True)
        for key in stage.V3_PAIRED_CONSISTENCY_SNAPSHOT_KEYS:
            self.assertIsNone(native_absent["native_" + key])
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {"status": "unavailable", "report": None,
                 "v3_paired_consistency": report},
                include_v3_paired_consistency=True)
        # A v3 report that does not refine the v2 slot is refused.
        with self.assertRaises(ValueError):
            stage.native_diagnostic_values(
                {"status": "measured", "report": rec["report"],
                 "v2_paired_consistency": paired.evaluate(
                     [self.genome[:40]], self.pairs, self.cfg),
                 "v3_paired_consistency": report},
                include_v2_paired_consistency=True,
                include_v3_paired_consistency=True)

    def test_native_support_counts_fail_closed_on_mixed_denominators(self):
        rec = self.record([self.genome])
        # A duplicate pair changes the sampled-pair count (65 -> 66) but
        # not the distinct-molecule count, so only the pair denominator
        # distinguishes this mixed sample from the shared one.
        paired_dup = paired.evaluate(
            [self.genome], self.pairs + [self.pairs[0]], self.cfg)
        paired.validate(paired_dup)
        self.assertEqual(paired_dup["counts"]["distinct_molecules"],
                         rec["v2_paired_consistency"]["counts"]["distinct_molecules"])
        rec_mixed = dict(rec)
        rec_mixed["v2_paired_consistency"] = paired_dup
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                rec_mixed, include_v2=True,
                include_v2_paired_consistency=True)
        # v1 report on the duplicated sample vs k-mer evidence on the
        # shared sample is likewise a different sample.
        rec_mixed_v1 = dict(rec)
        rec_mixed_v1["report"] = evaluate(
            [self.genome], self.pairs + [self.pairs[0]], self.cfg)
        with self.assertRaises(ValueError):
            stage.native_support_count_values(rec_mixed_v1, include_v2=True)
        # A measured record without a v1 report is refused.
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                {"status": "measured", "v2": rec["v2"]}, include_v2=True)
        # Unavailable records must not smuggle a report or requested
        # family evidence; a clean unavailable record yields None.
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                {"status": "unavailable", "report": rec["report"],
                 "v2": None}, include_v2=True)
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                {"status": "unavailable", "report": None,
                 "v2": rec["v2"]}, include_v2=True)
        clean = {"status": "unavailable", "report": None, "v2": None,
                 "v2_continuity": None, "v2_paired_consistency": None}
        vals = stage.native_support_count_values(
            clean, include_v2=True, include_v2_continuity=True,
            include_v2_paired_consistency=True, reference_pairs=len(self.pairs))
        self.assertIsNone(vals["native_unsupported_joins"])
        self.assertIsNone(vals["native_distinct_molecules"])
        # reference_pairs must match the shared sample exactly.
        ok = stage.native_support_count_values(
            rec, include_v2=True, reference_pairs=len(self.pairs))
        self.assertEqual(ok["native_distinct_molecules"], len(self.pairs))
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                rec, include_v2=True, reference_pairs=len(self.pairs) + 1)
        with self.assertRaises(ValueError):
            stage.native_support_count_values(
                rec, include_v2=True, reference_pairs=True)


    def test_junction_counts_are_published_for_final_and_native(self):
        # The v3 junction fraction's numerator and denominator are already
        # computed and proof-bound; the support-count surface publishes them
        # as informational integer counts alongside the other break counts.
        rec = self.record([self.genome])
        cont = rec["v2_continuity"]
        counts = stage.support_count_snapshot_values(
            {"covered": rec, "uncovered": rec}, include_v2_continuity=True)
        for prefix in ("covered", "uncovered"):
            self.assertEqual(counts[f"{prefix}_observed_junctions"],
                             cont["counts"]["observed_junctions"])
            self.assertEqual(counts[f"{prefix}_supported_junctions"],
                             cont["counts"]["supported_junctions"])
        self.assertGreater(counts["covered_observed_junctions"], 0)
        self.assertEqual(counts["covered_supported_junctions"],
                         counts["covered_observed_junctions"])
        # The published counts are exactly the junction fraction's terms.
        self.assertAlmostEqual(
            cont["values"]["junction_supported_fraction"],
            counts["covered_supported_junctions"]
            / counts["covered_observed_junctions"])
        native_counts = stage.native_support_count_values(
            rec, include_v2_continuity=True)
        self.assertEqual(native_counts["native_observed_junctions"],
                         counts["covered_observed_junctions"])
        self.assertEqual(native_counts["native_supported_junctions"],
                         counts["covered_supported_junctions"])

    def test_junction_counts_false_join_is_measured_zero_not_missing(self):
        # One observed junction with no reliable link: supported is a
        # measured zero, distinct from a missing (None) count.
        from dataclasses import replace
        cfg = replace(self.cfg, k=3, min_pairs=3, insert_min=16, insert_max=16)
        def molecule(seq, quality="I"):
            return ((seq, quality * len(seq)), (rc(seq), quality * len(seq)))
        def molecules(seq, count):
            return [molecule(seq, q) for q in ("I", "J", "K", "L", "M")[:count]]
        reads = molecules("AACG", 3) + molecules("TACC", 3)
        contigs = ["AACC"]
        rec = {
            "status": "measured",
            "report": evaluate(contigs, reads, cfg),
            "v2": kmer.evaluate(contigs, reads, cfg),
            "v2_continuity": continuity.evaluate(contigs, reads, cfg),
            "v2_paired_consistency": paired.evaluate(contigs, reads, cfg),
        }
        counts = stage.support_count_snapshot_values(
            {"covered": rec, "uncovered": rec}, include_v2_continuity=True)
        self.assertEqual(counts["covered_observed_junctions"], 1)
        self.assertEqual(counts["covered_supported_junctions"], 0)
        native_counts = stage.native_support_count_values(
            rec, include_v2_continuity=True)
        self.assertEqual(native_counts["native_observed_junctions"], 1)
        self.assertEqual(native_counts["native_supported_junctions"], 0)

    def test_junction_counts_retained_v2_absent_and_no_reads(self):
        # Retained v2 continuity evidence predates the junction counts and
        # maps them to None (missing), never zero; an unavailable stage is
        # likewise None; a present no-read report keeps measured zero counts.
        from copy import deepcopy
        rec = self.record([self.genome])
        retained = deepcopy(rec["v2_continuity"])
        for key in ("observed_junctions", "supported_junctions"):
            del retained["counts"][key]
        del retained["values"]["junction_supported_fraction"]
        retained["schema"] = continuity.V2_SCHEMA
        retained["policy"] = continuity.V2_POLICY
        continuity.validate(retained)
        rec_v2 = dict(rec)
        rec_v2["v2_continuity"] = retained
        counts = stage.support_count_snapshot_values(
            {"covered": rec_v2, "uncovered": rec_v2},
            include_v2_continuity=True)
        self.assertIsNone(counts["covered_observed_junctions"])
        self.assertIsNone(counts["covered_supported_junctions"])
        self.assertIsInstance(counts["covered_unsupported_joins"], int)
        absent = {"status": "unavailable", "report": None,
                  "v2": None, "v2_continuity": None,
                  "v2_paired_consistency": None}
        c_absent = stage.support_count_snapshot_values(
            {"covered": absent, "uncovered": absent},
            include_v2_continuity=True)
        self.assertIsNone(c_absent["covered_observed_junctions"])
        self.assertIsNone(c_absent["covered_supported_junctions"])
        no_reads = continuity.evaluate([self.genome], [], self.cfg)
        continuity.validate(no_reads)
        rec_none = {
            "status": "measured",
            "report": evaluate([self.genome], [], self.cfg),
            "v2": kmer.evaluate([self.genome], [], self.cfg),
            "v2_continuity": no_reads,
            "v2_paired_consistency": paired.evaluate(
                [self.genome], [], self.cfg),
        }
        c_none = stage.support_count_snapshot_values(
            {"covered": rec_none, "uncovered": rec_none},
            include_v2_continuity=True)
        self.assertEqual(c_none["covered_observed_junctions"], 0)
        self.assertEqual(c_none["covered_supported_junctions"], 0)

    def test_junction_counts_fail_closed_on_tampered_reports(self):
        from copy import deepcopy
        rec = self.record([self.genome])
        tampered = deepcopy(rec["v2_continuity"])
        tampered["counts"]["supported_junctions"] = (
            tampered["counts"]["observed_junctions"] + 1)
        rec_bad = dict(rec)
        rec_bad["v2_continuity"] = tampered
        with self.assertRaises(ValueError):
            stage.support_count_snapshot_values(
                {"covered": rec_bad, "uncovered": rec_bad},
                include_v2_continuity=True)
        stripped = deepcopy(rec["v2_continuity"])
        for key in ("observed_junctions", "supported_junctions"):
            del stripped["counts"][key]
        rec_stripped = dict(rec)
        rec_stripped["v2_continuity"] = stripped
        with self.assertRaises(ValueError):
            stage.support_count_snapshot_values(
                {"covered": rec_stripped, "uncovered": rec_stripped},
                include_v2_continuity=True)

    def test_junction_count_catalogue_policy_and_website_agreement(self):
        counts_policy = stage.describe_support_count_policy()
        for key in ("observed_junctions", "supported_junctions"):
            self.assertEqual(counts_policy["counts"][key]["unit"], "count")
            self.assertEqual(counts_policy["counts"][key]["direction"],
                             "informational")
        from benchmarks.assembler_bench import public_metrics
        signed = set(public_metrics.CATALOG)
        catalog = counts_catalog.catalog()
        self.assertIn("covered_observed_junctions", catalog)
        self.assertIn("covered_supported_junctions", catalog)
        self.assertIn("uncovered_observed_junctions", catalog)
        self.assertIn("uncovered_supported_junctions", catalog)
        self.assertNotIn("covered_observed_junctions", signed)
        self.assertNotIn("covered_supported_junctions", signed)
        from pathlib import Path
        site_text = (Path(__file__).resolve().parents[1] / "site" / "bench"
                     / "metric_descriptions.js").read_text()
        for key in ("covered_observed_junctions", "uncovered_observed_junctions",
                    "covered_supported_junctions",
                    "uncovered_supported_junctions",
                    "native_observed_junctions", "native_supported_junctions"):
            self.assertIn(key, site_text)


if __name__ == "__main__":
    unittest.main()
