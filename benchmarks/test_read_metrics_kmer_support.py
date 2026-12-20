"""Deterministic fixtures for the experimental k-mer support diagnostics."""
import random
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks import read_metrics_oracle
from benchmarks.read_metrics_kmer_support import (
    COUNTS, COUNTS_V2, SCHEMA, VALUES, evaluate, validate,
)
from benchmarks.read_metrics_oracle import ADAPTERS, Config, bounded_fasta, rc

QUAL = "I"


class KmerSupportTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(4096)
        self.genome = "".join(rng.choice("ACGT") for _ in range(80))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=200)
        self.pairs = self.make_pairs(self.genome)

    def make_pairs(self, genome):
        return [((genome[i:i + 10], QUAL * 10),
                 (rc(genome[i + 6:i + 16]), QUAL * 10))
                for i in range(len(genome) - 15)]

    def score(self, contigs, pairs=None, cfg=None):
        report = evaluate(contigs, self.pairs if pairs is None else pairs,
                          cfg or self.cfg)
        validate(report)
        return report

    def test_perfect_sequence(self):
        report = self.score([self.genome])
        self.assertEqual(report["schema"], SCHEMA)
        self.assertEqual(report["status"], "measured")
        self.assertEqual(set(report["counts"]), set(COUNTS))
        self.assertEqual(set(report["values"]), set(VALUES))
        values = report["values"]
        self.assertEqual(values["molecule_kmer_recall"], 1)
        self.assertEqual(values["molecule_kmer_precision"], 1)
        self.assertEqual(values["assembly_kmer_observed_fraction"], 1)
        self.assertEqual(values["read_kmer_reliable_fraction"], 1)
        counts = report["counts"]
        self.assertEqual(counts["assembly_kmers_absent"], 0)
        self.assertEqual(counts["assembly_kmers_low_depth"], 0)
        self.assertEqual(counts["assembly_kmers_reliable"], counts["assembly_kmers"])

    def test_near_duplicates_are_not_collapsed(self):
        cfg = replace(self.cfg, min_pairs=2)
        left, right = self.pairs[0]
        near = ((left[0], "I" * 5 + "5" * 5), right)
        one = self.score([self.genome], [(left, right)], cfg)
        two = self.score([self.genome], [(left, right), near], cfg)
        self.assertEqual(one["counts"]["distinct_molecules"], 1)
        self.assertEqual(two["counts"]["distinct_molecules"], 2)
        self.assertEqual(two["counts"]["duplicate_pairs"], 0)
        self.assertGreater(two["counts"]["reliable_read_kmers"],
                           one["counts"]["reliable_read_kmers"])

    def test_exact_duplicate_pairs_are_one_molecule(self):
        cfg = replace(self.cfg, min_pairs=2)
        single = self.score([self.genome], [self.pairs[0]], cfg)
        duplicated = self.score([self.genome], [self.pairs[0]] * 5, cfg)
        self.assertEqual(single["counts"]["distinct_molecules"], 1)
        self.assertEqual(single["counts"]["duplicate_pairs"], 0)
        self.assertEqual(duplicated["counts"]["distinct_molecules"], 1)
        self.assertEqual(duplicated["counts"]["duplicate_pairs"], 4)
        # Duplicates never manufacture reliability.
        self.assertEqual(duplicated["counts"]["reliable_read_kmers"],
                         single["counts"]["reliable_read_kmers"])
        self.assertEqual(duplicated["counts"]["observed_read_kmers"],
                         single["counts"]["observed_read_kmers"])
        self.assertIsNone(duplicated["values"]["molecule_kmer_recall"])
        self.assertEqual(duplicated["values"]["read_kmer_reliable_fraction"], 0)
        two = self.score([self.genome], [self.pairs[0], self.pairs[1]], cfg)
        self.assertEqual(two["counts"]["distinct_molecules"], 2)
        self.assertGreater(two["counts"]["reliable_read_kmers"], 0)

    def test_substitutions_in_reads_reduce_recall(self):
        rng = random.Random(7)
        damaged = []
        for left, right in self.pairs:
            seq, qual = left
            pos = rng.randrange(len(seq))
            changed = list(seq)
            changed[pos] = rng.choice(sorted(set("ACGT") - {seq[pos]}))
            damaged.append((("".join(changed), qual), right))
        perfect = self.score([self.genome])
        observed = self.score([self.genome], damaged)
        self.assertEqual(perfect["values"]["molecule_kmer_recall"], 1)
        self.assertLess(observed["values"]["molecule_kmer_recall"], 1)
        self.assertGreater(observed["counts"]["observed_read_kmers"],
                           perfect["counts"]["observed_read_kmers"])

    def test_deletion_in_assembly_reduces_recall(self):
        deleted = self.genome[:30] + self.genome[40:]
        perfect = self.score([self.genome])
        report = self.score([deleted])
        self.assertEqual(perfect["values"]["molecule_kmer_recall"], 1)
        self.assertLess(report["values"]["molecule_kmer_recall"], 1)
        self.assertLess(report["values"]["molecule_kmer_precision"], 1)

    def test_false_join_is_absent_support_not_zero_precision(self):
        joined = self.genome[:30] + rc(self.genome[30:])
        report = self.score([joined])
        counts = report["counts"]
        self.assertGreater(counts["assembly_kmers_absent"], 0)
        self.assertLess(report["values"]["molecule_kmer_precision"], 1)
        self.assertGreater(report["values"]["assembly_kmer_observed_fraction"], 0)
        self.assertLess(report["values"]["assembly_kmer_observed_fraction"], 1)

    def test_fragments_and_gapped_union(self):
        full = self.score([self.genome])
        gapped = self.score([self.genome[:25], self.genome[45:]])
        overlapping = self.score([self.genome[:45], self.genome[35:]])
        self.assertLess(gapped["values"]["molecule_kmer_recall"],
                        full["values"]["molecule_kmer_recall"])
        self.assertEqual(overlapping["values"]["molecule_kmer_recall"],
                         full["values"]["molecule_kmer_recall"])

    def test_repeats_and_exact_duplicates_do_not_inflate(self):
        base = self.score([self.genome])
        self.assertEqual(self.score([self.genome, self.genome, rc(self.genome)]), base)
        tandem = self.score([self.genome + self.genome])
        self.assertEqual(tandem["counts"]["shared_kmers"], base["counts"]["shared_kmers"])
        self.assertLess(tandem["counts"]["assembly_kmers"],
                        2 * base["counts"]["assembly_kmers"])
        homopolymer = self.score(["A" * 70])
        self.assertEqual(homopolymer["counts"]["assembly_kmers"], 1)

    def test_two_variants(self):
        rng = random.Random(2024)
        second = "".join(rng.choice("ACGT") for _ in range(80))
        shared_reads = self.pairs + self.make_pairs(second)
        one = self.score([self.genome], shared_reads)
        both = self.score([self.genome, second], shared_reads)
        self.assertEqual(both["values"]["molecule_kmer_recall"], 1)
        self.assertGreater(both["values"]["molecule_kmer_recall"],
                           one["values"]["molecule_kmer_recall"])
        self.assertLessEqual(both["values"]["molecule_kmer_precision"],
                             one["values"]["molecule_kmer_precision"])

    def test_close_variants_sharing_backbone_kmers(self):
        # Two haplotypes differing by one substitution share most k-mers;
        # support for shared words sums across both read sets while each
        # distinguishing word needs its own variant's reads.
        variant = list(self.genome)
        variant[40] = "A" if self.genome[40] != "A" else "C"
        variant = "".join(variant)
        shared_reads = self.pairs + self.make_pairs(variant)
        one = self.score([self.genome], shared_reads)
        both = self.score([self.genome, variant], shared_reads)
        self.assertLess(one["values"]["molecule_kmer_recall"], 1)
        self.assertEqual(both["values"]["molecule_kmer_recall"], 1)
        self.assertEqual(both["values"]["molecule_kmer_precision"], 1)

    def test_low_depth_is_distinct_from_absent(self):
        cfg = replace(self.cfg, min_pairs=3)
        sparse = self.score([self.genome], [self.pairs[0], self.pairs[40]], cfg)
        counts = sparse["counts"]
        self.assertGreater(counts["assembly_kmers_low_depth"], 0)
        self.assertGreater(counts["assembly_kmers_absent"], 0)
        self.assertEqual(counts["assembly_kmers_reliable"], 0)
        self.assertIsNone(sparse["values"]["molecule_kmer_recall"])
        self.assertIsNone(sparse["values"]["molecule_kmer_precision"])
        self.assertAlmostEqual(sparse["values"]["assembly_kmer_observed_fraction"],
                               counts["assembly_kmers_low_depth"] / counts["assembly_kmers"])
        deeper = self.score([self.genome], self.pairs[:12], cfg)
        self.assertGreater(deeper["counts"]["assembly_kmers_reliable"], 0)
        self.assertIsNotNone(deeper["values"]["molecule_kmer_recall"])

    def test_reverse_complement_symmetry(self):
        forward = self.score([self.genome])
        mirrored = [((rc(right), right_qual[::-1]), (rc(left), left_qual[::-1]))
                    for (left, left_qual), (right, right_qual) in self.pairs]
        reverse = self.score([rc(self.genome)], mirrored)
        self.assertEqual(reverse["values"], forward["values"])
        self.assertEqual(reverse["counts"], forward["counts"])

    def test_unmapped_foreign_reads_use_full_denominators(self):
        foreign = "A" * 60
        foreign_pairs = [((foreign[i:i + 10], QUAL * 10),
                          (rc(foreign[i + 6:i + 16]), QUAL * 10))
                         for i in range(len(foreign) - 15)]
        base = self.score([self.genome])
        mixed = self.score([self.genome], self.pairs + foreign_pairs)
        self.assertEqual(mixed["values"]["molecule_kmer_precision"],
                         base["values"]["molecule_kmer_precision"])
        self.assertLess(mixed["values"]["molecule_kmer_recall"],
                        base["values"]["molecule_kmer_recall"])
        self.assertEqual(mixed["counts"]["pairs"],
                         len(self.pairs) + len(foreign_pairs))
        foreign_only = self.score([self.genome], foreign_pairs)
        self.assertEqual(foreign_only["values"]["molecule_kmer_recall"], 0)
        self.assertEqual(foreign_only["values"]["molecule_kmer_precision"], 0)
        self.assertEqual(foreign_only["values"]["assembly_kmer_observed_fraction"], 0)

    def test_ambiguous_bases_and_quality_are_counted_not_silent(self):
        broken = self.genome[:30] + "N" * 5 + self.genome[35:]
        report = self.score([broken])
        self.assertEqual(report["counts"]["assembly_ambiguous_windows"], 11)
        clean = self.score([self.genome])
        self.assertEqual(clean["counts"]["assembly_ambiguous_windows"], 0)
        left, right = self.pairs[0]
        low_quality = [((left[0], "!" * 10), (right[0], "!" * 10))]
        observed = self.score([self.genome], low_quality)
        self.assertEqual(observed["counts"]["observed_read_kmers"], 0)
        self.assertEqual(observed["counts"]["read_rejected_windows"], 8)
        # No usable read word is missing evidence, never "all words absent".
        self.assertIsNone(observed["values"]["assembly_kmer_observed_fraction"])
        ambiguous_read = [((left[0][:5] + "N" + left[0][6:], QUAL * 10), right)]
        observed = self.score([self.genome], ambiguous_read)
        self.assertEqual(observed["counts"]["read_rejected_windows"], 4)

    def test_no_usable_read_strata_unavailable_not_absent(self):
        # Sampled pairs exist but no read k-mer is usable: every value is
        # unavailable and the support strata are unavailable, never
        # all-absent.  The assembly itself is still counted.
        left, right = self.pairs[0]
        low_quality = [((left[0], "!" * 10), (right[0], "!" * 10))]
        report = self.score([self.genome], low_quality)
        self.assertEqual(report["status"], "measured")
        self.assertEqual(report["counts"]["pairs"], 1)
        self.assertEqual(report["counts"]["observed_read_kmers"], 0)
        for key in ("assembly_kmers_absent", "assembly_kmers_low_depth",
                    "assembly_kmers_reliable"):
            self.assertIsNone(report["counts"][key])
        self.assertGreater(report["counts"]["assembly_kmers"], 0)
        self.assertEqual(report["counts"]["assembly_contigs"], 1)
        self.assertEqual(report["counts"]["assembly_short_contigs"], 0)
        self.assertTrue(all(value is None for value in report["values"].values()))

    def test_short_contigs_visible_not_empty(self):
        # Contigs shorter than k yield no k-mer and no ambiguous window but
        # are counted, so a short-only assembly differs from an empty one.
        tiny = "ACG" if self.cfg.k > 3 else "AC"
        short_report = self.score([tiny])
        self.assertEqual(short_report["counts"]["assembly_kmers"], 0)
        self.assertEqual(short_report["counts"]["assembly_ambiguous_windows"], 0)
        self.assertEqual(short_report["counts"]["assembly_contigs"], 1)
        self.assertEqual(short_report["counts"]["assembly_short_contigs"], 1)
        self.assertEqual(short_report["values"]["molecule_kmer_recall"], 0)
        self.assertIsNone(short_report["values"]["molecule_kmer_precision"])
        self.assertIsNone(
            short_report["values"]["assembly_kmer_observed_fraction"])
        empty_report = self.score([])
        self.assertEqual(empty_report["counts"]["assembly_contigs"], 0)
        self.assertEqual(empty_report["counts"]["assembly_short_contigs"], 0)
        # Exact duplicate short contigs collapse like any other duplicate.
        duped = self.score([tiny, tiny])
        self.assertEqual(duped["counts"], short_report["counts"])
        self.assertEqual(duped["values"], short_report["values"])

    def test_retained_v2_all_absent_still_valid(self):
        # Retained v2 reports used all-absent strata when pairs existed but
        # no read word was usable; they remain valid under the v2 schema.
        from benchmarks.read_metrics_kmer_support import (
            COUNTS_V2, V2_POLICY, V2_SCHEMA,
        )
        import copy
        v3 = self.score([self.genome], [(("AAAAAAAAAA", "!" * 10),
                                        ("AAAAAAAAAA", "!" * 10))])
        self.assertIsNone(v3["counts"]["assembly_kmers_absent"])
        old_counts = {key: v3["counts"][key] for key in COUNTS_V2}
        old_counts["assembly_kmers_absent"] = old_counts["assembly_kmers"]
        old_counts["assembly_kmers_low_depth"] = 0
        old_counts["assembly_kmers_reliable"] = 0
        old = {"schema": V2_SCHEMA, "policy": V2_POLICY,
               "qualification_claim": False, "config": v3["config"],
               "status": v3["status"], "counts": old_counts,
               "values": v3["values"]}
        validate(old)
        # The v3 schema rejects the superseded all-absent encoding.
        bad = copy.deepcopy(v3)
        bad["counts"]["assembly_kmers_absent"] = bad["counts"]["assembly_kmers"]
        bad["counts"]["assembly_kmers_low_depth"] = 0
        bad["counts"]["assembly_kmers_reliable"] = 0
        with self.assertRaises(ValueError):
            validate(bad)

    def test_v3_adds_exactly_the_contig_counts(self):
        # The bounded-pilot claim names these additions; keep them exact
        # rather than inferred from key containment.
        self.assertEqual(set(COUNTS) - set(COUNTS_V2),
                         {"assembly_contigs", "assembly_short_contigs"})
        self.assertLessEqual(set(COUNTS_V2), set(COUNTS))
        self.assertEqual(set(VALUES),
                         {"molecule_kmer_recall", "molecule_kmer_precision",
                          "assembly_kmer_observed_fraction",
                          "read_kmer_reliable_fraction"})

    def test_production_thresholds_explicit(self):
        from benchmarks.read_metrics_oracle import Config as OracleConfig
        defaults = OracleConfig()
        self.assertEqual((defaults.k, defaults.min_q, defaults.min_pairs),
                         (31, 15, 3))

    def test_absent_artifact_empty_assembly_and_no_reads_differ(self):
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent.fasta"
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(missing, 100))
            empty = Path(tmp) / "empty.fasta"
            empty.write_text("")
            self.assertEqual(list(bounded_fasta(empty, 100)), [])
        empty_report = self.score([])
        self.assertEqual(empty_report["values"]["molecule_kmer_recall"], 0)
        self.assertIsNone(empty_report["values"]["molecule_kmer_precision"])
        self.assertIsNone(empty_report["values"]["assembly_kmer_observed_fraction"])
        no_reads = self.score([self.genome], [])
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertTrue(all(value is None for value in no_reads["values"].values()))
        for key in ("assembly_kmers_absent", "assembly_kmers_low_depth",
                    "assembly_kmers_reliable"):
            self.assertIsNone(no_reads["counts"][key])
        self.assertGreater(no_reads["counts"]["assembly_kmers"], 0)

    def test_validate_rejects_tampering(self):
        report = self.score([self.genome])
        for mutate in (
                lambda r: r["values"].__setitem__("molecule_kmer_recall", 0.5),
                lambda r: r["counts"].__setitem__("shared_kmers", 0),
                lambda r: r["counts"].__setitem__("pairs", 1),
                lambda r: r["counts"].update(assembly_kmers_low_depth=0,
                                             assembly_kmers_reliable=2),
                lambda r: r["config"].__setitem__("k", 0),
                lambda r: r.__setitem__("qualification_claim", True)):
            import copy
            broken = copy.deepcopy(report)
            mutate(broken)
            with self.subTest(mutate=mutate):
                with self.assertRaises(ValueError):
                    validate(broken)


class KmerSupportOracleCrossCheckTests(unittest.TestCase):
    """Anchor the molecule revision to the frozen v1 public k-mer oracle.

    Version 3 changes the unit of read support (one exact-duplicate collapsed
    molecule instead of one read record) and stratifies assembly words, but
    keeps the v1 k-mer windows, quality threshold, canonical strand handling
    and assembly set. With no exact duplicate pairs the two implementations
    must therefore agree exactly on every shared count and fraction. This
    pins those semantics to the independently frozen v1 implementation
    instead of re-deriving them from this module's helpers.
    """

    CONFIGS = (
        Config(k=5, min_q=15, min_pairs=1, max_pairs=64,
               max_assembly_bases=4096, adapter_trim_min=0),
        Config(k=7, min_q=10, min_pairs=2, max_pairs=64,
               max_assembly_bases=4096, adapter_trim_min=12),
    )

    def sample(self, seed, adapters, count=12):
        rng = random.Random(seed)
        truth = "".join(rng.choice("ACGT") for _ in range(90))
        pairs = []
        for _ in range(count):
            length = rng.randint(8, 30)
            start = rng.randint(0, len(truth) - length)
            fragment = list(truth[start:start + length])
            for index in range(len(fragment)):
                if rng.random() < 0.05:
                    fragment[index] = rng.choice("ACGTN")
            fragment = "".join(fragment)
            left, right = fragment[:length // 2], rc(fragment[length // 2:])

            def quality(seq):
                return "".join(chr(33 + rng.choice((2, 10, 15, 25, 40)))
                               for _ in seq)

            left, right = (left, quality(left)), (right, quality(right))
            if adapters and rng.random() < 0.5:
                adapter = rng.choice(ADAPTERS)
                left = (left[0] + adapter, left[1] + "I" * len(adapter))
            pairs.append((left, right))
        return truth, pairs

    def test_shared_counts_and_fractions_match_the_v1_oracle(self):
        for index, cfg in enumerate(self.CONFIGS):
            truth, pairs = self.sample(20261214 + index,
                                       adapters=bool(cfg.adapter_trim_min))
            for contigs in ([truth], [truth, truth[10:40]], [], ["N" * 30],
                            [truth[:4]]):
                with self.subTest(config=index, contigs=contigs):
                    v1 = read_metrics_oracle.evaluate(contigs, pairs, cfg)
                    v3 = evaluate(contigs, pairs, cfg)
                    validate(v3)
                    self.assertEqual(v3["counts"]["duplicate_pairs"], 0)
                    self.assertEqual(v3["values"]["molecule_kmer_recall"],
                                     v1["values"]["read_kmer_recall"])
                    self.assertEqual(v3["values"]["molecule_kmer_precision"],
                                     v1["values"]["read_kmer_precision"])
                    for old, new in (("reliable_kmers", "reliable_read_kmers"),
                                     ("assembly_kmers", "assembly_kmers"),
                                     ("shared_kmers", "shared_kmers"),
                                     ("pairs", "pairs"),
                                     ("adapter_trimmed_mates",
                                      "adapter_trimmed_mates")):
                        self.assertEqual(v1["counts"][old], v3["counts"][new])
                    if v3["counts"]["observed_read_kmers"]:
                        self.assertEqual(
                            v1["counts"]["assembly_kmers_observed_below_threshold"],
                            v3["counts"]["assembly_kmers_low_depth"])
                    else:
                        # v1 has no unavailable stratum; v3 refuses to call
                        # missing read evidence absent.
                        self.assertEqual(
                            v1["counts"]["assembly_kmers_observed_below_threshold"],
                            0)
                        self.assertIsNone(v3["counts"]["assembly_kmers_low_depth"])

    def test_duplicate_pairs_leave_the_molecule_report_unchanged(self):
        cfg = replace(self.CONFIGS[0], min_pairs=2)
        truth, pairs = self.sample(7, adapters=False, count=20)
        plain = evaluate([truth], pairs, cfg)
        duplicated = evaluate([truth], pairs + pairs, cfg)
        self.assertEqual(duplicated["counts"]["duplicate_pairs"], len(pairs))
        self.assertEqual(duplicated["counts"]["pairs"],
                         plain["counts"]["pairs"] + len(pairs))
        self.assertEqual(duplicated["counts"]["distinct_molecules"],
                         plain["counts"]["distinct_molecules"])
        self.assertEqual(duplicated["values"], plain["values"])
        for key in COUNTS:
            if key not in ("pairs", "duplicate_pairs"):
                self.assertEqual(duplicated["counts"][key],
                                 plain["counts"][key])
        # The frozen v1 oracle counts every read record, so the duplicated
        # observations widen its reliable set while the molecule report never
        # gains support from them: its precision is an upper bound.
        v1_plain = read_metrics_oracle.evaluate([truth], pairs, cfg)
        v1_duplicated = read_metrics_oracle.evaluate(
            [truth], pairs + pairs, cfg)
        self.assertGreater(v1_duplicated["counts"]["reliable_kmers"],
                           v1_plain["counts"]["reliable_kmers"])
        self.assertGreater(v1_duplicated["counts"]["reliable_kmers"],
                           duplicated["counts"]["reliable_read_kmers"])
        if duplicated["values"]["molecule_kmer_precision"] is None:
            self.assertIsNotNone(v1_duplicated["values"]["read_kmer_precision"])
        else:
            self.assertGreaterEqual(
                v1_duplicated["values"]["read_kmer_precision"],
                duplicated["values"]["molecule_kmer_precision"])
        self.assertEqual(v1_duplicated["counts"]["assembly_kmers"],
                         duplicated["counts"]["assembly_kmers"])


if __name__ == "__main__":
    unittest.main()
