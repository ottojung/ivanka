import csv
import hashlib
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from benchmarks.work_uncovered_coverage_backfill import calculate_group, measure_case


class CoverageBackfill(unittest.TestCase):
    def calculator(self, a, b, stream, overlap):
        self.assertEqual((a, b, overlap), (Path("r1"), Path("r2"), 70))
        names = {r["ref"]: r["sequence"] for r in csv.DictReader(stream)}
        # Distinct sequences can have the same length but different coverage.
        full = {k: [int(base == "A") for base in seq] for k, seq in names.items()}
        inner = {k: [0] * len(seq) for k, seq in names.items()}
        return full, inner, names

    def test_group_deduplicates_equal_sequences_not_equal_lengths(self):
        calc = Mock(side_effect=self.calculator)
        paths = (Path("r1"), Path("r2"))
        results = calculate_group(calc, paths, ["ACGT", "AAAA", "ACGT"])
        calc.assert_called_once()
        self.assertEqual(set(results), {"ACGT", "AAAA"})
        self.assertEqual(results["ACGT"]["value"], "1/4")
        self.assertEqual(results["AAAA"]["value"], "1")
        self.assertEqual(results["ACGT"]["zero_bases"], 3)
        self.assertEqual(results["ACGT"]["selected_sequence_sha256"],
                         hashlib.sha256(b"ACGT").hexdigest())
        for seq, result in results.items():
            self.assertEqual(calculate_group(calc, paths, [seq])[seq], result)
        self.assertEqual(calculate_group(calc, paths, []), {})

    def test_refuse_changed_contig_or_bad_track(self):
        paths = (Path("r1"), Path("r2"))
        for bad in (
                ({"c0": [0]}, {"c0": [0]}, {"c0": "T"}),
                ({"c0": [-1]}, {"c0": [0]}, {"c0": "A"}),
                ({"c0": [1]}, {"c0": [2]}, {"c0": "A"}),
                ({"c0": [0.5]}, {"c0": [0]}, {"c0": "A"}),
                ({"c0": []}, {"c0": []}, {"c0": "A"})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                calculate_group(lambda *_, bad=bad: bad, paths, ["A"])

    def test_measure_case_preserves_sources_and_refusals(self):
        row = {"alias": "R001", "score": {"iva": 1, "abyss": 2,
                                         "haploflow": 3, "megahit": 4},
               "failures": ["spades"]}
        run = {"tools": list(row["score"]) + ["spades"]}
        ar = Mock()
        reads = {"R1": "a", "R2": "b"}
        base = {"source": {"reads": reads}}
        bound = (base, ar, (Path("r1"), Path("r2")), Path("covered"), "ACGT")
        prior = {"status": "recovered", "value": "1/4"}
        def bind(_run, _row, tool, _sources):
            if tool == "haploflow":
                return None, {"status": "uncovered_stage_not_verified"}
            if tool == "megahit":
                raise ValueError("inconsistent stage")
            return bound, {"source": {"tool": tool}, "uncovered_sha256": tool}
        with patch("benchmarks.work_uncovered_coverage_backfill.validate_exact_profiles"), \
                patch("benchmarks.work_uncovered_coverage_backfill.bind_arm", side_effect=bind), \
                patch("benchmarks.work_uncovered_coverage_backfill.reused_profile",
                      side_effect=lambda _row, tool, _bound: prior if tool == "iva" else None), \
                patch("benchmarks.work_uncovered_coverage_backfill.archive_pub.verify_sources") as verify:
            result = measure_case(run, row, None, self.calculator, compare_scalar=True)
        by_tool = {r["tool"]: r for r in result}
        self.assertEqual(set(by_tool), set(row["score"]))
        self.assertEqual(by_tool["iva"]["status"], "recovered")
        self.assertEqual(by_tool["abyss"]["status"], "calculated")
        self.assertEqual(by_tool["abyss"]["source"], {"tool": "abyss"})
        self.assertEqual(by_tool["haploflow"]["status"], "uncovered_stage_not_verified")
        self.assertEqual(by_tool["megahit"]["status"], "source_unavailable_or_inconsistent")
        self.assertEqual(verify.call_count, 2)

    def test_no_reuse_checks_grouped_scalar_equality(self):
        row = {"alias": "R001", "score": {"iva": 1, "abyss": 2}}
        run = {"tools": list(row["score"])}
        base = {"source": {"reads": {"R1": "a", "R2": "b"}}}
        bound = (base, Mock(), (Path("r1"), Path("r2")), Path("covered"), "ACGT")
        a = {"ACGT": {"value": "1/2"}}
        b = {"ACGT": {"value": "1/3"}}
        with patch("benchmarks.work_uncovered_coverage_backfill.validate_exact_profiles"), \
                patch("benchmarks.work_uncovered_coverage_backfill.bind_arm", return_value=(bound, {})), \
                patch("benchmarks.work_uncovered_coverage_backfill.reused_profile") as reuse, \
                patch("benchmarks.work_uncovered_coverage_backfill.calculate_group", side_effect=[a,b]):
            with self.assertRaisesRegex(ValueError, "scalar coverage disagree"):
                measure_case(run, row, None, None, compare_scalar=True, reuse=False)
            reuse.assert_not_called()

    def test_inconsistent_read_pairs_do_not_share_calculation(self):
        row = {"alias": "R001", "score": {"iva": 1, "abyss": 2}}
        run = {"tools": list(row["score"])}
        first = ({"source": {"reads": {"R1": "a", "R2": "b"}}}, Mock(),
                 (Path("r1"), Path("r2")), Path("covered"), "ACGT")
        second = ({"source": {"reads": {"R1": "c", "R2": "d"}}}, Mock(),
                  (Path("other"), Path("r2")), Path("covered"), "ACGT")
        with patch("benchmarks.work_uncovered_coverage_backfill.validate_exact_profiles"), \
                patch("benchmarks.work_uncovered_coverage_backfill.bind_arm",
                      side_effect=[(first, {}), (second, {})]), \
                patch("benchmarks.work_uncovered_coverage_backfill.archive_pub.verify_sources"):
            result = measure_case(run, row, None, self.calculator, reuse=False)
        self.assertEqual([r["status"] for r in result],
                         ["calculated", "source_unavailable_or_inconsistent"])


if __name__ == "__main__":
    unittest.main()
