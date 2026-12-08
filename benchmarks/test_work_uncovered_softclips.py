"""Data-independent controls for the proposed common remapping diagnostic."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks.assembler_bench.sam_metrics import summarize_sam
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_uncovered_softclips import fasta, measure_case, summarize


class UncoveredSoftclipsTests(unittest.TestCase):
    def test_canonical_fasta(self):
        self.assertEqual(fasta(["tCgA", "TCGA", "ACGTN", "NACGT", "acgtr"]),
                         fasta(["NACGT", "TCGA"]))
        self.assertEqual(fasta(["", ""]), b"")

    def sam(self, records):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sam"
            path.write_text("".join(records))
            return summarize_sam(path)

    def test_primary_clips_and_unmapped(self):
        result = self.sam([
            "a\t0\tc0\t1\t60\t2S4M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "b\t0\tc0\t1\t60\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "c\t4\t*\t0\t0\t*\t*\t0\t0\tAACCGG\tIIIIII\n",
            "d\t4\t*\t0\t0\t*\t*\t0\t0\tAACCGG\tIIIIII\n",
            "a\t256\tc0\t1\t0\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
            "a\t2048\tc0\t1\t0\t6M\t*\t0\t0\tAACCGG\tIIIIII\n",
        ])
        r = summarize(result, 2)
        self.assertEqual(r["value"], "500/3")
        self.assertEqual(r["counts"]["primary_mapped_fraction"], 0.5)
        self.assertEqual(r["counts"]["read_bases"], 12)
        with self.assertRaisesRegex(ValueError, "original paired read count"):
            summarize(result, 3)

    def test_histograms_indels_duplicates_and_hard_clips(self):
        result = self.sam([
            "a\t1024\tc0\t1\t0\t2H3S4M2I1D2M1S3H\t*\t0\t0\tACGTACGTACGT\tIIIIIIIIIIII\n",
            "b\t0\tc0\t1\t255\t2M3S\t*\t0\t0\tAACCG\tIIIII\n",
            "a\t256\tc1\t1\t1\t12M\t*\t0\t0\tACGTACGTACGT\tIIIIIIIIIIII\n",
            "a\t2048\tc1\t1\t1\t12M\t*\t0\t0\tACGTACGTACGT\tIIIIIIIIIIII\n",
        ])
        r = summarize(result, 1)
        v = r["counts"]
        self.assertEqual(v["duplicates"], 1)
        self.assertEqual(v["inserted_bases"], 2)
        self.assertEqual(v["deleted_reference_bases"], 1)
        self.assertEqual(v["left_clip_events"], 1)
        self.assertEqual(v["right_clip_events"], 2)
        self.assertEqual(v["soft_clipped_bases"], 7)
        self.assertEqual(v["soft_clip_length_max"], 3)
        self.assertEqual(r["distributions"]["soft_clip_event_length"], {"1": 1, "3": 2})
        self.assertEqual(r["distributions"]["primary_mapped_mapq"], {"0": 1, "255": 1})
        self.assertEqual(r["value"], "7000/17")

    def test_missing_sam(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = summarize_sam(Path(tmp) / "absent.sam")
        self.assertEqual(result["status"], "unavailable")
        with self.assertRaisesRegex(ValueError, "invalid diagnostic SAM"):
            summarize(result, 1)

    def test_explicit_missing_arms_and_calculation_groups(self):
        a, b, c, d, e, f = RIVALS
        base = {"source": {"reads": {"R1": "x", "R2": "y"}},
                "sampling": {"original_pair_count": 2},
                "stages": {"uncovered": {"status": "measured",
                                         "source_sha256": {"conseq_all.csv": "hash"},
                                         "provenance": "test"}}}
        row = {"alias": "R001", "failures": [c], "score": {a: 1, b: 2, d: 3},
               "archived_read_metrics_evidence": {a: base, b: base}}
        sources = Mock()
        sources.bind.return_value = (("r1", "r2"), {"uncovered": ["ACGT"]})
        with patch("benchmarks.work_uncovered_softclips.archive_pub.validate_row"), \
             patch("benchmarks.work_uncovered_softclips.measure",
                   return_value={"status": "measured", "value": "0"}) as measure:
            records = measure_case({}, row, sources, None, None)
        self.assertEqual(len(records), len(RIVALS))
        r = {v["tool"]: v for v in records}
        self.assertEqual(r[c]["status"], "assembly_failed")
        self.assertEqual(r[d]["status"], "unavailable")
        self.assertEqual(r[e]["status"], "no_measured_assembly")
        self.assertEqual(r[f]["status"], "no_measured_assembly")
        self.assertIsNone(r[c]["value"])
        self.assertEqual(r[a]["calculation_group"], r[b]["calculation_group"])
        measure.assert_called_once()

    def test_zero_denominator_is_not_zero_clipping(self):
        result = self.sam(["a\t4\t*\t0\t0\t*\t*\t0\t0\tA\tI\n"] * 2)
        self.assertIsNone(summarize(result, 1)["value"])
        self.assertEqual(summarize(result, 1)["status"], "no_primary_mapped_bases")

    def test_invalid_cigar(self):
        result = self.sam(["a\t0\tc0\t1\t60\t3M2S1M\t*\t0\t0\tAACCGG\tIIIIII\n"])
        with self.assertRaisesRegex(ValueError, "invalid diagnostic SAM"):
            summarize(result, 1)


if __name__ == "__main__":
    unittest.main()
