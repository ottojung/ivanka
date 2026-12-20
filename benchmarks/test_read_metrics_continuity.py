"""Deterministic fixtures for the continuity-support v2/v3 evaluator."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks import read_metrics_continuity as c
from benchmarks.read_metrics_oracle import Config, bounded_fasta, canonical, rc

CFG = replace(Config(), k=5, min_q=15, min_pairs=3, adapter_trim_min=0,
              max_pairs=1000)


def molecule(seq, quality="I"):
    """One original pair whose mates both span ``seq`` on opposite strands."""
    return ((seq, quality * len(seq)), (rc(seq), quality * len(seq)))


def molecules(seq, count):
    """Distinct molecules with identical sequence evidence but distinct quality."""
    return [molecule(seq, quality) for quality in ("I", "J", "K", "L", "M")[:count]]


def evaluate(contigs, reads, cfg=CFG):
    report = c.evaluate(contigs, reads, cfg)
    c.validate(report)
    return report


class ContinuitySupportTests(unittest.TestCase):
    TRUTH = "CCGTAATGCCTTTCCCTAAC"

    def test_perfect_sequence_is_one_full_span(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        self.assertEqual(r["status"], "measured")
        self.assertEqual(r["counts"]["runs"], 1)
        self.assertEqual(r["counts"]["credited_segments"], 1)
        self.assertEqual(r["counts"]["variant_segments"], 0)
        self.assertEqual(r["values"]["nonredundant_supported_nt"], len(self.TRUTH))
        self.assertEqual(r["values"]["longest_supported_segment_nt"], len(self.TRUTH))
        self.assertEqual(r["values"]["assembly_supported_fraction"], 1)
        self.assertEqual(r["values"]["read_word_covered_fraction"], 1)

    def test_substitution_breaks_the_supported_span(self):
        variant = list(self.TRUTH)
        variant[10] = "A" if self.TRUTH[10] != "A" else "C"
        variant = "".join(variant)
        r = evaluate([variant], molecules(self.TRUTH, 3))
        self.assertEqual(r["counts"]["runs"], 2)
        self.assertLess(r["values"]["longest_supported_segment_nt"], len(self.TRUTH))
        # The variant k-mers themselves are unreliable, so this is an
        # unreliable-word break, not a reliable-k-mer/unsupported-link join.
        self.assertEqual(r["counts"]["unsupported_joins"], 0)
        self.assertLess(r["values"]["assembly_supported_fraction"], 1)

    def test_deletion_breaks_at_the_missing_junction(self):
        deleted = self.TRUTH[:9] + self.TRUTH[12:]
        r = evaluate([deleted], molecules(self.TRUTH, 3))
        self.assertEqual(r["counts"]["runs"], 2)
        self.assertLess(r["values"]["longest_supported_segment_nt"], len(self.TRUTH))

    def test_false_join_between_two_supported_blocks(self):
        # Both boundary k-mers are reliable from different reads, but the
        # junction (k+1)-mer never appears, so the join is unsupported.
        cfg = replace(CFG, k=3)
        reads = molecules("AACG", 3) + molecules("TACC", 3)
        r = evaluate(["AACC"], reads, cfg)
        self.assertEqual(r["counts"]["unsupported_joins"], 1)
        self.assertEqual(r["counts"]["runs"], 2)
        self.assertEqual(r["counts"]["credited_segments"], 2)
        self.assertEqual(r["values"]["longest_supported_segment_nt"], 3)
        # The two runs share k-1 bases at the false join; the union is the
        # 4-nt assembly, never the 6-nt sum of both spans.
        self.assertEqual(r["values"]["nonredundant_supported_nt"], 4)
        self.assertLessEqual(r["values"]["nonredundant_supported_nt"], 4)

    def test_fragments_are_distinct_segments(self):
        first, second = self.TRUTH[:10], self.TRUTH[10:]
        r = evaluate([first, second], molecules(self.TRUTH, 3))
        self.assertEqual(r["counts"]["runs"], 2)
        self.assertEqual(r["counts"]["credited_segments"], 2)
        self.assertEqual(r["values"]["nonredundant_supported_nt"], len(self.TRUTH))
        self.assertEqual(r["values"]["longest_supported_segment_nt"], len(second))

    def test_repeat_break_does_not_pad_length(self):
        repeat = "ACGTACGTACGT"
        r = evaluate([repeat], molecules(repeat, 3))
        self.assertGreaterEqual(r["counts"]["repeat_breaks"], 1)
        self.assertLess(r["values"]["longest_supported_segment_nt"], len(repeat))

    def test_duplicate_and_reverse_complement_contigs_collapse(self):
        one = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        many = evaluate([self.TRUTH, self.TRUTH, rc(self.TRUTH), self.TRUTH.lower()],
                        molecules(self.TRUTH, 3))
        self.assertEqual(one["counts"], many["counts"])
        self.assertEqual(one["values"], many["values"])

    def test_two_variants_credit_each_distinguishing_block(self):
        variant = list(self.TRUTH)
        variant[10] = "A" if self.TRUTH[10] != "A" else "C"
        variant = "".join(variant)
        both = evaluate([self.TRUTH, variant],
                        molecules(self.TRUTH, 3) + molecules(variant, 3))
        self.assertEqual(both["counts"]["credited_segments"], 2)
        self.assertEqual(both["counts"]["variant_segments"], 1)
        self.assertEqual(both["counts"]["credited_novel_blocks"], 2)
        # The shared backbone is credited once; the variant contributes only
        # its distinguishing k-mers, on its own distinct sequence.
        self.assertEqual(both["values"]["nonredundant_supported_nt"],
                         len(self.TRUTH) + 2 * CFG.k - 1)

    def test_low_depth_is_zero_support_not_missing(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 2))
        self.assertEqual(r["counts"]["reliable_read_kmers"], 0)
        self.assertEqual(r["counts"]["runs"], 0)
        self.assertEqual(r["values"]["nonredundant_supported_nt"], 0)
        self.assertEqual(r["values"]["assembly_supported_fraction"], 0)
        self.assertIsNone(r["values"]["read_word_covered_fraction"])

    def test_unmapped_reads_support_nothing(self):
        foreign = "TTTTGGGGCCCCAAAATTTT"
        r = evaluate([self.TRUTH], molecules(foreign, 3))
        self.assertEqual(r["counts"]["supported_assembly_kmers"], 0)
        self.assertEqual(r["counts"]["runs"], 0)
        self.assertEqual(r["values"]["nonredundant_supported_nt"], 0)
        self.assertEqual(r["values"]["assembly_supported_fraction"], 0)

    def test_ambiguous_assembly_and_read_windows_are_counted(self):
        assembly = self.TRUTH[:10] + "N" + self.TRUTH[11:]
        reads = molecules(self.TRUTH, 3) + [(("ACGTNACGT", "IIIIIIIII"),
                                             ("ACGTNACGT", "IIIIIIIII"))]
        r = evaluate([assembly], reads)
        self.assertGreaterEqual(r["counts"]["assembly_ambiguous_windows"], 1)
        self.assertGreaterEqual(r["counts"]["read_rejected_windows"], 1)
        self.assertGreaterEqual(r["counts"]["runs"], 2)

    def test_absent_artifact_is_not_an_empty_assembly(self):
        with tempfile.TemporaryDirectory() as directory:
            absent = Path(directory) / "absent.fasta"
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(absent, CFG.max_assembly_bases))
        empty = evaluate([], molecules(self.TRUTH, 3))
        self.assertEqual(empty["counts"]["assembly_kmers"], 0)
        self.assertEqual(empty["values"]["nonredundant_supported_nt"], 0)
        self.assertIsNone(empty["values"]["assembly_supported_fraction"])
        self.assertEqual(empty["values"]["read_word_covered_fraction"], 0)

    def test_no_reads_is_missing_not_zero(self):
        r = evaluate([self.TRUTH], [])
        self.assertEqual(r["status"], "no_reads")
        self.assertEqual(r["counts"]["pairs"], 0)
        self.assertTrue(all(value is None for value in r["values"].values()))

    def test_no_usable_read_window_is_missing(self):
        short = [(("AC", "II"), ("GT", "II"))]
        r = evaluate([self.TRUTH], short)
        self.assertEqual(r["status"], "no_usable_reads")
        self.assertEqual(r["counts"]["observed_read_kmers"], 0)
        self.assertTrue(all(value is None for value in r["values"].values()))

    def test_duplicate_read_pairs_are_one_molecule(self):
        pair = molecule(self.TRUTH, "I")
        r = evaluate([self.TRUTH], [pair, pair, pair])
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["counts"]["duplicate_pairs"], 2)
        self.assertEqual(r["counts"]["reliable_read_kmers"], 0)

    def test_mid_assembly_junction_is_off_by_one_correct(self):
        # Every k-mer is reliable and every link except the middle one is
        # supported; exactly one unsupported join is reported at that index.
        cfg = replace(CFG, k=3)
        reads = molecules("AAA", 3) + molecules("AAG", 3)
        r = evaluate(["AAAG"], reads, cfg)
        self.assertEqual(r["counts"]["unsupported_joins"], 1)
        self.assertEqual(r["counts"]["runs"], 2)

    def test_adapter_trim_happens_before_molecule_collapse(self):
        cfg = replace(CFG, adapter_trim_min=12)
        adapter = "AGATCGGAAGAG"
        raw = ((self.TRUTH[:10] + adapter, "I" * (10 + len(adapter))),
               (self.TRUTH[10:20] + adapter, "I" * (10 + len(adapter))))
        read = ((self.TRUTH[:10], "I" * 10), (self.TRUTH[10:20], "I" * 10))
        r = evaluate([self.TRUTH], [raw, read], cfg)
        self.assertEqual(r["counts"]["adapter_trimmed_mates"], 2)
        self.assertEqual(r["counts"]["distinct_molecules"], 1)
        self.assertEqual(r["counts"]["duplicate_pairs"], 1)

    def test_pair_budget_refuses_rather_than_truncating(self):
        cfg = replace(CFG, max_pairs=1)
        with self.assertRaisesRegex(ValueError, "pair budget exceeded"):
            evaluate([self.TRUTH], molecules(self.TRUTH, 3), cfg)

    def test_sampling_record_must_match_the_sample(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        r["sampling"] = {"method": "bottom-k", "original_pair_count": 4}
        with self.assertRaises(ValueError):
            c.validate(r)

    def test_report_is_privacy_safe(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        text = json.dumps(r, sort_keys=True)
        for secret in (self.TRUTH, "III", "/tmp", "fastq"):
            self.assertNotIn(secret, text)

    def test_sampling_record_and_report_validation(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        r["sampling"] = {"method": "bottom-k", "original_pair_count": 3}
        c.validate(r)
        for key, value in (("schema", "wrong"), ("policy", "wrong"),
                           ("qualification_claim", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate({**r, key: value})
        for change in ({"counts": {**r["counts"], "credited_supported_bases": 21}},
                       {"counts": {**r["counts"], "supported_assembly_kmers": 0}},
                       {"counts": {**r["counts"], "reliable_links": 0}},
                       {"values": {**r["values"], "nonredundant_supported_nt": 0}},
                       {"values": {**r["values"], "assembly_supported_fraction": 2}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate({**r, **change})
        no_reads = evaluate([self.TRUTH], [])
        forged = deepcopy(no_reads)
        forged["values"]["nonredundant_supported_nt"] = 0
        with self.assertRaises(ValueError):
            c.validate(forged)

    def test_recombinant_of_distant_variants_forms_supported_segment(self):
        # Variant sites further apart than a read link cannot be phased by
        # local (k+1)-mers: a recombinant carrying one allele from each
        # haplotype receives a full uninterrupted supported segment. This
        # pins the documented read-only phasing limitation.
        def variant_at(pos):
            seq = list(self.TRUTH)
            seq[pos] = "A" if self.TRUTH[pos] != "A" else "C"
            return "".join(seq)

        hap_a, hap_b = variant_at(4), variant_at(15)
        recombinant = hap_a[:10] + hap_b[10:]
        reads = molecules(hap_a, 3) + molecules(hap_b, 3)
        r = evaluate([recombinant], reads)
        self.assertEqual(r["counts"]["runs"], 1)
        self.assertEqual(r["counts"]["unsupported_joins"], 0)
        self.assertEqual(r["values"]["longest_supported_segment_nt"],
                         len(self.TRUTH))
        self.assertEqual(r["values"]["nonredundant_supported_nt"],
                         len(self.TRUTH))
        self.assertEqual(r["values"]["assembly_supported_fraction"], 1)

    def test_overlapping_fragments_credit_homologous_flanks_twice(self):
        # Bases are merged only within each distinct sequence, so the novel
        # block of the second fragment spans its full fragment length even
        # where it overlaps the first fragment's backbone. The total can
        # therefore exceed the underlying sequence length.
        r = evaluate([self.TRUTH[:12], self.TRUTH[8:]],
                     molecules(self.TRUTH, 3))
        self.assertEqual(r["counts"]["runs"], 2)
        self.assertEqual(r["values"]["longest_supported_segment_nt"], 12)
        self.assertEqual(r["values"]["nonredundant_supported_nt"], 24)
        self.assertGreater(r["values"]["nonredundant_supported_nt"],
                           len(self.TRUTH))

    def test_junction_fraction_is_one_for_a_perfect_sequence(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        self.assertEqual(r["counts"]["observed_junctions"],
                         len(self.TRUTH) - CFG.k)
        self.assertEqual(r["counts"]["supported_junctions"],
                         r["counts"]["observed_junctions"])
        self.assertEqual(r["values"]["junction_supported_fraction"], 1)

    def test_junction_fraction_sees_a_false_join_the_intersection_hides(self):
        # Both boundary k-mers are reliable, so every assembly k-mer lies in
        # some supported segment and the intersection fraction is 1. The
        # junction between them has no reliable link, so the junction
        # fraction is a measured zero: this is the distinction the
        # intersection fractions cannot express.
        cfg = replace(CFG, k=3)
        reads = molecules("AACG", 3) + molecules("TACC", 3)
        r = evaluate(["AACC"], reads, cfg)
        self.assertEqual(r["values"]["assembly_supported_fraction"], 1)
        self.assertEqual(r["counts"]["unsupported_joins"], 1)
        self.assertEqual(r["counts"]["observed_junctions"], 1)
        self.assertEqual(r["counts"]["supported_junctions"], 0)
        self.assertEqual(r["values"]["junction_supported_fraction"], 0)

    def test_junction_fraction_is_missing_without_an_observed_junction(self):
        # No reliable k-mer adjacency: the empty assembly, no reads, low
        # depth and unmapped reads all leave the denominator at zero, so the
        # fraction is unavailable rather than a vacuous one or a zero.
        foreign = "TTTTGGGGCCCCAAAATTTT"
        for contigs, reads in (([], molecules(self.TRUTH, 3)),
                               ([self.TRUTH], []),
                               ([self.TRUTH], molecules(self.TRUTH, 2)),
                               ([self.TRUTH], molecules(foreign, 3))):
            with self.subTest(contigs=contigs, pairs=len(reads)):
                r = evaluate(contigs, reads)
                self.assertEqual(r["counts"]["observed_junctions"], 0)
                self.assertEqual(r["counts"]["supported_junctions"], 0)
                self.assertIsNone(r["values"]["junction_supported_fraction"])

    def test_ambiguous_window_creates_no_junction(self):
        assembly = self.TRUTH[:10] + "N" + self.TRUTH[11:]
        r = evaluate([assembly], molecules(self.TRUTH, 3))
        # Every junction not crossing the ambiguous window is supported; the
        # two junctions that would cross it are absent from the denominator.
        self.assertEqual(r["counts"]["supported_junctions"],
                         r["counts"]["observed_junctions"])
        self.assertEqual(r["values"]["junction_supported_fraction"], 1)
        self.assertGreater(r["counts"]["assembly_ambiguous_windows"], 0)

    def test_repeated_junction_identity_counts_once(self):
        # A tandem repeat presents the same canonical junction many times;
        # it is one distinct identity, so a repeat cannot inflate the
        # denominator or the numerator.
        repeat = "ACGTACGTACGT"
        r = evaluate([repeat], molecules(repeat, 3))
        distinct = {canonical(repeat[i:i + CFG.k + 1])
                    for i in range(len(repeat) - CFG.k)}
        self.assertEqual(r["counts"]["observed_junctions"], len(distinct))
        self.assertLess(r["counts"]["observed_junctions"], len(repeat) - CFG.k)
        self.assertGreaterEqual(r["counts"]["repeat_breaks"], 1)

    def test_junction_fraction_is_strand_and_duplicate_invariant(self):
        one = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        many = evaluate([self.TRUTH, self.TRUTH, rc(self.TRUTH)],
                        molecules(self.TRUTH, 3))
        self.assertEqual(one["counts"]["observed_junctions"],
                         many["counts"]["observed_junctions"])
        self.assertEqual(one["values"]["junction_supported_fraction"],
                         many["values"]["junction_supported_fraction"])

    def test_retained_v2_report_still_validates_and_hybrids_do_not(self):
        r = evaluate([self.TRUTH], molecules(self.TRUTH, 3))
        v2 = {
            **r,
            "schema": c.V2_SCHEMA,
            "policy": c.V2_POLICY,
            "counts": {key: r["counts"][key] for key in c.V2_COUNTS},
            "values": {key: r["values"][key] for key in c.V2_VALUES},
        }
        c.validate(v2)
        # A v2 schema carrying v3 keys or labels, or a v3 schema carrying a
        # v2 payload, is a hybrid and fails closed.
        for change in ({"values": r["values"]},
                       {"counts": r["counts"]},
                       {"schema": c.SCHEMA, "policy": c.POLICY}):
            with self.subTest(change=sorted(change)), self.assertRaises(ValueError):
                c.validate({**v2, **change})
        with self.subTest(change="v3 labels on v2 payload"), \
                self.assertRaises(ValueError):
            c.validate({**v2, "schema": c.SCHEMA, "policy": c.POLICY})
        with self.subTest(change="v2 labels on v3 payload"), \
                self.assertRaises(ValueError):
            c.validate({**r, "schema": c.V2_SCHEMA, "policy": c.V2_POLICY})
        with self.assertRaises(ValueError):
            c.validate({**r, "values": {**r["values"],
                                        "junction_supported_fraction": None}})

    def test_v3_adds_exactly_the_junction_fields(self):
        # The bounded-pilot claim names these additions; keep them exact
        # rather than inferred from key containment.
        self.assertEqual(set(c.VALUES) - set(c.V2_VALUES),
                         {"junction_supported_fraction"})
        self.assertEqual(set(c.COUNTS) - set(c.V2_COUNTS),
                         {"observed_junctions", "supported_junctions"})
        self.assertLessEqual(set(c.V2_VALUES), set(c.VALUES))
        self.assertLessEqual(set(c.V2_COUNTS), set(c.COUNTS))


if __name__ == "__main__":
    unittest.main()
