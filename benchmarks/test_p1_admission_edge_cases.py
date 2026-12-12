"""Edge-case fixtures for synthetic admission (Intent 024 reconstructable cohort).

These pin the exact arithmetic of ``p1_admission.meets``/``aligned_counts`` and
the witness semantics of ``best_witness``/``assess`` on cases that are easy to
get subtly wrong: inclusive floors, odd identity denominators, insertions vs
deletions, terminal overhang, unresolved bases, orientation, per-truth
consensus choice and digest binding.

They deliberately do not restate the thresholds already covered by
``benchmarks/test_p1_admission.py``; they pin the behaviour *around* them.
Open policy questions are marked OPEN in the docstring of the fixture.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.expanded import p1_admission as a
from benchmarks.expanded.score import reverse_complement

TRUTH = ("CAGAGCAGACAACTAAGTGCTATCAACTAGGCGAAAGCCGCCTGAGGTGCTACTACAGTGTCG"
         "GGCTTCGAGGTTCCGACAAATAACTACGTTTCCCTTA")  # 100 nt, not self reverse-complementary


def fasta(*sequences):
    return "".join(f">seq{i}\n{s}\n" for i, s in enumerate(sequences))


class ArithmeticEdgeCases(unittest.TestCase):
    def test_length_floor_is_inclusive_and_uses_truth_length(self):
        # 10*called >= 9*length, exact integer boundary for several lengths.
        self.assertTrue(a.meets(100, 90, 50, 100))
        self.assertFalse(a.meets(100, 89, 50, 100))
        self.assertTrue(a.meets(101, 91, 51, 101))
        self.assertFalse(a.meets(101, 90, 50, 101))
        self.assertTrue(a.meets(10, 9, 5, 10))
        self.assertFalse(a.meets(10, 8, 5, 10))

    def test_identity_floor_is_inclusive_on_odd_columns(self):
        # 2*matches >= columns, no rounding.
        self.assertTrue(a.meets(100, 100, 50, 100))
        self.assertFalse(a.meets(100, 100, 49, 100))
        self.assertTrue(a.meets(101, 101, 51, 101))
        self.assertFalse(a.meets(101, 101, 50, 101))
        self.assertTrue(a.meets(99, 99, 50, 99))
        self.assertFalse(a.meets(99, 99, 49, 99))

    def test_structural_bounds_and_exact_int_types(self):
        self.assertFalse(a.meets(0, 0, 0, 0))
        self.assertFalse(a.meets(100, 101, 50, 100))   # called > length
        self.assertFalse(a.meets(100, 100, 101, 100))  # matches > called
        self.assertFalse(a.meets(100, 100, 50, 99))    # columns < length
        # bool is not int for this predicate (type(x) is int), and neither are
        # floats or strings: no silent coercion.
        self.assertFalse(a.meets(100, True, 50, 100))
        self.assertFalse(a.meets(100.0, 90, 50, 100.0))
        self.assertFalse(a.meets("100", 90, 50, "100"))

    def test_insertions_and_deletions_both_consume_identity_columns(self):
        # deletion: a truth base is missing from the query
        self.assertEqual(a.aligned_counts("ACGT", "AC-GT", "ACG-T"),
                         {"length": 4, "called": 3, "matches": 3, "columns": 5})
        # insertion: the query has an extra base, the reference a gap
        self.assertEqual(a.aligned_counts("ACGT", "ACGGT", "AC-GT"),
                         {"length": 4, "called": 4, "matches": 4, "columns": 5})
        # the inserted base is never "called", but its column still dilutes
        # identity; a query full of insertions can fail identity while the
        # called-length floor passes.
        self.assertFalse(a.meets(4, 4, 4, 9))

    def test_terminal_overhang_trimmed_internal_gaps_kept(self):
        self.assertEqual(a.aligned_counts("ACGT", "TTACGTGG", "--ACGT--"),
                         {"length": 4, "called": 4, "matches": 4, "columns": 4})
        with self.assertRaises(ValueError):
            a.aligned_counts("ACGT", "AC--GT", "AC--GT")
        with self.assertRaises(ValueError):
            a.aligned_counts("ACGT", "ACGT", "ACGA")  # reference != truth
        with self.assertRaises(ValueError):
            a.aligned_counts("ACGT", "ACG", "ACGT")   # unequal lengths

    def test_unresolved_symbols_never_call_or_match(self):
        # aligned_counts works on the raw symbols: anything outside ACGT is
        # neither a call nor a match, including lowercase.
        self.assertEqual(a.aligned_counts("ACGT", "ACXT", "ACGT"),
                         {"length": 4, "called": 3, "matches": 3, "columns": 4})
        self.assertEqual(a.aligned_counts("ACGT", "acgt", "ACGT"),
                         {"length": 4, "called": 0, "matches": 0, "columns": 4})
        # best_witness normalizes every non-ACGT symbol to X before aligning.
        # OPEN: lowercase is treated as unresolved rather than upper-cased.
        self.assertIsNone(a.best_witness(TRUTH, [TRUTH.lower()]))
        self.assertIsNone(a.best_witness(TRUTH, ["X" * len(TRUTH)]))


class WitnessSelectionEdgeCases(unittest.TestCase):
    def test_reverse_complement_witness(self):
        w = a.best_witness(TRUTH, [reverse_complement(TRUTH)])
        self.assertIsNotNone(w)
        self.assertEqual(w["orientation"], "reverse")
        self.assertEqual((w["called"], w["matches"], w["columns"]),
                         (len(TRUTH), len(TRUTH), len(TRUTH)))

    def test_first_passing_consensus_not_best_score(self):
        # "best" is the first passing (sequence index, forward before reverse),
        # not a score maximum; this keeps the predicate deterministic.
        w = a.best_witness(TRUTH, [TRUTH[:50], TRUTH, TRUTH])
        self.assertEqual(w["consensus_index"], 1)
        self.assertEqual(w["orientation"], "forward")
        # a self reverse-complementary truth is reported forward first
        palindrome = "ACGT" * 25
        self.assertEqual(a.best_witness(palindrome, [palindrome])["orientation"],
                         "forward")

    def test_each_truth_independently_scans_all_consensuses(self):
        t0, t1 = "ACGT" * 25, "TGCA" * 25
        covered = {"sha256": "a" * 64, "sequences": [t1, t0]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            truth = root / "truth.fasta"
            truth.write_text(fasta(t0, t1))
            with patch.object(a, "read_final", return_value=covered):
                r = a.assess(root, truth, expected_output="a" * 64,
                            expected_truth=a.digest(truth.read_bytes()))
        self.assertTrue(r["pass"])
        self.assertEqual(r["truths"][0]["consensus_index"], 1)
        self.assertEqual(r["truths"][1]["consensus_index"], 0)

    def test_duplicate_truth_sequences_are_each_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            truth = root / "truth.fasta"
            truth.write_text(fasta(TRUTH, TRUTH))
            covered = {"sha256": "a" * 64, "sequences": [TRUTH]}
            with patch.object(a, "read_final", return_value=covered):
                r = a.assess(root, truth, expected_output="a" * 64,
                            expected_truth=a.digest(truth.read_bytes()))
        self.assertTrue(r["pass"])
        self.assertEqual(len(r["truth_panel"]), 2)
        self.assertTrue(all(w is not None for w in r["truths"]))


class AssessBindingEdgeCases(unittest.TestCase):
    def test_empty_and_ambiguous_truth_panels_are_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            covered = {"sha256": "a" * 64, "sequences": [TRUTH]}
            empty = root / "empty.fasta"
            empty.write_text("")
            ambiguous = root / "ambiguous.fasta"
            ambiguous.write_text(fasta(TRUTH[:50] + "N" + TRUTH[51:]))
            for path in (empty, ambiguous):
                with patch.object(a, "read_final", return_value=covered):
                    with self.assertRaises(ValueError):
                        a.assess(root, path, expected_output="a" * 64,
                                 expected_truth=a.digest(path.read_bytes()))

    def test_truth_must_be_regular_file_with_exact_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            truth = root / "truth.fasta"
            truth.write_text(fasta(TRUTH))
            link = root / "link.fasta"
            link.symlink_to(truth)
            covered = {"sha256": "a" * 64, "sequences": [TRUTH]}
            with patch.object(a, "read_final", return_value=covered):
                with self.assertRaises(ValueError):
                    a.assess(root, link, expected_output="a" * 64,
                             expected_truth=a.digest(truth.read_bytes()))
                with self.assertRaises(ValueError):
                    a.assess(root, truth, expected_output="a" * 64,
                             expected_truth="0" * 64)

    def test_covered_output_digest_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            truth = root / "truth.fasta"
            truth.write_text(fasta(TRUTH))
            covered = {"sha256": "a" * 64, "sequences": [TRUTH]}
            with patch.object(a, "read_final", return_value=covered):
                with self.assertRaises(ValueError):
                    a.assess(root, truth, expected_output="b" * 64,
                             expected_truth=a.digest(truth.read_bytes()))


class RegistryEdgeCases(unittest.TestCase):
    def _registry(self, witnesses):
        panel = [{"length": len(TRUTH),
                  "truth_sha256": a.digest(TRUTH.encode())}]
        entry = {"input_sha256": "e" * 64,
                 "truth_file_sha256": "f" * 64,
                 "truth_panel": panel,
                 "witnesses": witnesses}
        doc = {"schema": a.SCHEMA, "method": a.METHOD,
               "cohort_sha256": "1" * 64, "cases": {"sample": entry}}
        tmp = tempfile.TemporaryDirectory()
        path = Path(tmp.name) / "registry.json"
        path.write_bytes(json.dumps(doc).encode())
        return tmp, path

    def _witness(self, **overrides):
        w = {"image_sha256": "2" * 64, "output_sha256": "3" * 64,
             "receipt_sha256": "4" * 64,
             "truths": [{"length": len(TRUTH),
                         "truth_sha256": a.digest(TRUTH.encode()),
                         "called": len(TRUTH), "matches": len(TRUTH),
                         "columns": len(TRUTH),
                         "consensus_sha256": "5" * 64,
                         "trace_sha256": "6" * 64}]}
        w.update(overrides)
        return w

    def test_intent024_roster_and_sorted_witnesses(self):
        tmp, path = self._registry({"tadpole": self._witness(),
                                    "ivanka": self._witness(),
                                    "spades": self._witness()})
        with tmp:
            registry = a.AdmissionRegistry(path, a.digest(path.read_bytes()))
            row = {"id": "sample", "input_sha256": "e" * 64,
                   "truth_validation": {"cohort_sha256": "1" * 64}}
            self.assertEqual(registry.witness(row), ["spades", "tadpole"])

    def test_registry_rejects_malformed_witness(self):
        cases = [
            {"remap": self._witness()},                    # not in ROSTER
            {"spades": self._witness(image_sha256="x")},   # bad digest
            {"spades": self._witness(truths=[])},          # panel length
            {"spades": self._witness(truths=[dict(
                self._witness()["truths"][0], called=89)])},  # below floor
            {"spades": self._witness(truths=[dict(
                self._witness()["truths"][0], truth_sha256="0" * 64)])},
        ]
        for witnesses in cases:
            tmp, path = self._registry(witnesses)
            with tmp, self.assertRaises(ValueError):
                a.AdmissionRegistry(path, a.digest(path.read_bytes()))


if __name__ == "__main__":
    unittest.main()
