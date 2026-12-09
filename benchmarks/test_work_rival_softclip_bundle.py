"""Source binding and exact count readback of clipping evidence."""
import copy
import unittest
from fractions import Fraction
from unittest.mock import patch

from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_rival_softclip_bundle import current_arm, proposals
from benchmarks.work_uncovered_softclips import FLAGS, METHOD, REFERENCE_POLICY, SCHEMA


class ClippingBundleTests(unittest.TestCase):
    def fixture(self):
        source = {"image_sha256": "a"*64, "receipt_file_sha256": "b"*64,
                  "reads": {"R1": "c"*64, "R2": "d"*64}, "covered_sha256": "e"*64}
        stage = {"status": "measured", "source_sha256": {"conseq_all.csv": "f"*64},
                 "provenance": "execution_pinned"}
        base = {"source": source, "stages": {"uncovered": stage},
                "sampling": {"original_pair_count": 2}}
        row = {"alias": "R001", archive.KEY: {"iva": base}, "score": {"iva": 1}}
        obs = {"sample": "R001", "tool": "iva", "status": "measured", "source": source,
               "uncovered_sha256": stage["source_sha256"], "uncovered_provenance": stage["provenance"],
               "original_pair_count": 2, "value": "250",
               "counts": {"primary_mapped": 2, "primary_unmapped": 2, "read_bases": 20,
                          "soft_clipped_bases": 5, "soft_clip_events": 2,
                          "soft_clip_length_max": 3, "mapq_zero": 1, "mapq_unknown": 0},
               "denominators": {"all_primary_records": 4, "mapped_primary_records": 2,
                                "mapped_primary_read_bases": 20},
               "sam_sha256": "1"*64, "reference_fasta_sha256": "2"*64,
               "calculation_group": "3"*64,
               "distributions": {"soft_clip_event_length": {"2": 1, "3": 1},
                                 "primary_mapped_mapq": {"0": 1, "60": 1}}}
        return {"tools": list(RIVALS)}, row, obs

    def test_current_source_and_counts(self):
        run, row, obs = self.fixture()
        with patch("benchmarks.work_rival_softclip_bundle.archive.validate_row"):
            self.assertEqual(current_arm(run, row, "iva", obs), Fraction(250))
            for key, value in (("value", "0"), ("original_pair_count", 3),
                               ("uncovered_provenance", "other"), ("sam_sha256", "bad")):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    current_arm(run, row, "iva", {**obs, key: value})
            bad = copy.deepcopy(obs)
            bad["source"]["receipt_file_sha256"] = "9"*64
            # source is shared in fixture; the deep copy must not mutate row
            with self.assertRaisesRegex(ValueError, "stage differs"):
                current_arm(run, row, "iva", bad)

    def test_bad_denominator_or_histogram(self):
        run, row, obs = self.fixture()
        with patch("benchmarks.work_rival_softclip_bundle.archive.validate_row"):
            for key, val in (("primary_mapped", 3), ("primary_unmapped", 0),
                             ("read_bases", 0), ("soft_clipped_bases", 21),
                             ("mapq_zero", 0), ("soft_clip_length_max", 4)):
                bad = copy.deepcopy(obs)
                bad["counts"][key] = val
                with self.subTest(key=key), self.assertRaises(ValueError):
                    current_arm(run, row, "iva", bad)
            bad = copy.deepcopy(obs)
            bad["distributions"]["soft_clip_event_length"] = {"1": 1, "4": 1}
            with self.assertRaisesRegex(ValueError, "histogram totals"):
                current_arm(run, row, "iva", bad)

    def test_old_scalar_report_without_histograms(self):
        run, row, obs = self.fixture()
        del obs["distributions"], obs["calculation_group"]
        with patch("benchmarks.work_rival_softclip_bundle.archive.validate_row"):
            self.assertEqual(current_arm(run, row, "iva", obs), Fraction(250))

    def test_explicit_missing_and_duplicates(self):
        run, row, obs = self.fixture()
        run["samples"] = [row]
        failed = next(t for t in RIVALS if t != "iva")
        row["failures"] = [failed]
        missing = [{"sample": "R001", "tool": t, "status": "assembly_failed" if t == failed
                    else "no_measured_assembly", "value": None} for t in RIVALS if t != "iva"]
        report = {"schema": SCHEMA, "method": METHOD, "flags": FLAGS,
                  "reference_policy": REFERENCE_POLICY, "scope": "original_six_rivals",
                  "qualification_claim": False, "binary_sha256": "4"*64, "version": "test",
                  "observations": [obs, *missing],
                  "counts": {"measured": 1, "assembly_failed": 1, "no_measured_assembly": 4}}
        kw = {"aligner_sha": "4"*64, "aligner_version": "test"}
        with patch("benchmarks.work_rival_softclip_bundle.manifest", return_value={"real": run}), \
                patch("benchmarks.work_rival_softclip_bundle.archive.validate_row"):
            ok, refused, audit = proposals({}, [("report", report)], **kw)
            self.assertEqual(len(ok), 1)
            self.assertEqual(refused, [])
            self.assertEqual(audit["explicit_missing"], {"assembly_failed": 1, "no_measured_assembly": 4})
            self.assertEqual(audit["histograms_validated"], 1)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                proposals({}, [("report", report), ("report2", report)], **kw)
            with self.assertRaisesRegex(ValueError, "report policy"):
                proposals({}, [("report", report)], **(kw | {"aligner_version": "other"}))
            row["failures"] = []
            _, refused, _ = proposals({}, [("report", report)], **kw)
            self.assertEqual(len(refused), 1)


if __name__ == "__main__":
    unittest.main()
