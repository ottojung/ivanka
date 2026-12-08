import hashlib
import unittest
from pathlib import Path
import tempfile
from unittest.mock import Mock, patch

from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
from benchmarks.work_exact_coverage import longest_uncovered, same_sequence_coverage, recover, archive_pub


class CoverageReuse(unittest.TestCase):
    def test_exact_sequence_not_just_equal_length(self):
        seq = "ACGTA"
        profile = {"selected_sequence_sha256": hashlib.sha256(seq.encode()).hexdigest(),
                   "selected_length": len(seq), "implementation_sha256": SOURCE_SHA256,
                   "coverage_csv_sha256": "1" * 64}
        metrics = {"exact_coverage_zero_count": 2}
        self.assertEqual(same_sequence_coverage(profile, metrics, seq, seq)["value"], "3/5")
        self.assertEqual(same_sequence_coverage(profile, metrics, seq, "ACGTT")["status"],
                         "different_uncovered_sequence")
        self.assertEqual(same_sequence_coverage(profile, metrics, seq, None)["status"],
                         "no_eligible_uncovered_sequence")
        with self.assertRaises(ValueError):
            same_sequence_coverage(profile, metrics, "ACGTT", seq)

    def test_longest_whole_seed_excludes_unknown_and_regional_and_preserves_ties(self):
        raw = (b"seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
               b"unknown-1,,15,MAX,0,AAAAAAA\n"
               b"seed1,region1,15,MAX,0,CCCCCCCC\n"
               b"seed1,,15,MAX,0,ACGT\n"
               b"seed2,,15,MAX,0,AGCT\n"
               b"seed3,,15,0.2,0,TTTTTTTTTT\n")
        pin = hashlib.sha256(raw).hexdigest()
        self.assertEqual(longest_uncovered(raw, pin), "ACGT")
        with self.assertRaises(ValueError):
            longest_uncovered(raw, "0" * 64)

    def test_empty_result_distinct_from_zero_coverage(self):
        raw = b"seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
        self.assertIsNone(longest_uncovered(raw, hashlib.sha256(raw).hexdigest()))

    def test_bound_readback_and_stage_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            covered = root / "conseq.csv"
            uncovered = root / "conseq_all.csv"
            covered.write_bytes(b"region,consensus-percent-cutoff,sequence\nseed1,MAX,ACGT\n")
            raw = (b"seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,sequence\n"
                   b"seed1,,15,MAX,0,ACGT\n")
            uncovered.write_bytes(raw)
            pin = hashlib.sha256(raw).hexdigest()
            source = {"covered_sha256": hashlib.sha256(covered.read_bytes()).hexdigest()}
            evidence = {"kind": "fixture"}
            base = {"source": source, "archive": evidence, "stages": {"uncovered": {
                "status": "measured", "source_sha256": {"conseq_all.csv": pin},
                "provenance": "execution_pinned"}}}
            profile = {"selected_sequence_sha256": hashlib.sha256(b"ACGT").hexdigest(),
                       "selected_length": 4, "implementation_sha256": SOURCE_SHA256,
                       "coverage_csv_sha256": "1" * 64}
            row = {"alias": "R001", archive_pub.KEY: {"iva": base},
                   "exact_profiles": {"iva": profile},
                   "diagnostics": {"iva": {"exact_coverage_zero_count": 1}}}
            sources = Mock()
            ar = sources.archive_for.return_value
            ar.sources.return_value = (source, evidence, [], covered, uncovered, pin,
                                       "execution_pinned")
            with patch("benchmarks.work_exact_coverage.archive_pub.validate_row"), \
                    patch("benchmarks.work_exact_coverage.validate_exact_profiles"), \
                    patch("benchmarks.work_exact_coverage.archive_pub.verify_sources") as verify:
                self.assertEqual(recover({"tools": ["iva"]}, row, "iva", sources)["value"], "3/4")
                self.assertEqual(verify.call_count, 2)
                uncovered.write_bytes(raw.replace(b"ACGT", b"AGCT"))
                with self.assertRaisesRegex(ValueError, "uncovered stage digest"):
                    recover({"tools": ["iva"]}, row, "iva", sources)
                base["stages"]["uncovered"]["status"] = "unavailable"
                self.assertEqual(recover({"tools": ["iva"]}, row, "iva", sources)["status"],
                                 "uncovered_stage_not_verified")


if __name__ == "__main__":
    unittest.main()
