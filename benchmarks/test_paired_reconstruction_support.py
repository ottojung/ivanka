"""Exact paired-read diagnostics retain ambiguity and refuse invalid provenance."""
import csv
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import paired_reconstruction_support as s


def read(seq, quality="I"):
    return seq, quality*len(seq)


class PairedReconstructionSupportTests(unittest.TestCase):
    def test_counts_each_pair_once_and_separates_mixed_support(self):
        left, right = ["AAAA"], ["CCCC"]
        pairs = [(read("AAAAAA"), read("TTTTTT")),
                 (read("CCCC"), read("NNNN")),
                 (read("AAAA"), read("GGGG")),
                 (read("AAAA", "!"), read("NNNN")),
                 (read("NNNN"), read("NNNN"))]
        r = s.compare(left, right, pairs, k=3)
        self.assertEqual(r["pair_categories"],
                         {"left_only": 1, "right_only": 1, "both": 1, "neither": 2})
        self.assertEqual(r["left"]["max_supporting_pairs"], 2)
        self.assertEqual(r["right"]["max_supporting_pairs"], 2)
        self.assertEqual(r["left"]["distinct_exclusive"], 1)

    def test_reverse_complements_and_repeat_multiplicity_are_not_novel(self):
        a, shared = s.exclusive_sets(["AAAAC"], ["GTTTT", "AAAAC"], 3)
        self.assertEqual(a, (set(), set()))
        self.assertGreater(shared, 0)
        self.assertEqual(s.exclusive_sets(["AAAA"], ["AAAAAAAA"], 3)[0],
                         (set(), set()))

    def test_undefined_exclusive_depth_and_quality(self):
        r = s.compare(["AAAA"], ["TTTT"], [(read("AAAA"), read("TTTT"))], k=3)
        self.assertIsNone(r["left"]["median_supporting_pairs"])
        self.assertEqual(r["pair_categories"]["neither"], 1)
        with self.assertRaises(ValueError):
            s.compare(["AAAA"], ["CCCC"], [], k=3)
        with self.assertRaises(ValueError):
            s.compare(["AAAA"], ["CCCC"], [(read("AAAA"), ("AAAA", "I"))], k=3)

    def test_pinned_complete_fastq_and_consensus_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = {k: root/(k+(".csv" if "consensus" in k else ".fq"))
                     for k in ("left_consensus","right_consensus","read1","read2")}
            for key, seq in (("left_consensus","AAAA"),("right_consensus","CCCC")):
                with paths[key].open("w",newline="") as f:
                    w=csv.writer(f);w.writerow(["consensus-percent-cutoff","sequence"])
                    w.writerow(["MAX",seq]);w.writerow(["0.1","GGGGGG"])
            paths["read1"].write_text("@pair/1\nAAAA\n+\nIIII\n")
            paths["read2"].write_text("@pair/2\nGGGG\n+\nIIII\n")
            pins={k:s.digest(p) for k,p in paths.items()}
            r=s.authenticated(paths,pins,k=3)
            self.assertEqual(r["input_sha256"],pins)
            self.assertEqual(r["pair_categories"]["both"],1)
            self.assertEqual(r["consensus_scope"],"all_MAX")
            paths["read2"].write_text("@other/2\nGGGG\n+\nIIII\n")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                s.authenticated(paths,pins,k=3)
            pins["read2"]=s.digest(paths["read2"])
            with self.assertRaisesRegex(ValueError,"mismatched FASTQ"):
                s.authenticated(paths,pins,k=3)

    def test_wrong_mate_and_unequal_counts_refused(self):
        with tempfile.TemporaryDirectory() as td:
            a,b=Path(td)/"a.fq",Path(td)/"b.fq"
            a.write_text("@p/1\nAAAA\n+\nIIII\n")
            b.write_text("@p/1\nCCCC\n+\nIIII\n")
            with self.assertRaisesRegex(ValueError,"Wrong FASTQ mate"):
                list(s.paired_fastq(a,b))
            b.write_text("")
            with self.assertRaisesRegex(ValueError,"mismatched FASTQ"):
                list(s.paired_fastq(a,b))
