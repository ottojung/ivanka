import copy
from fractions import Fraction
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
from benchmarks.work_rival_coverage_bundle import current_arm, combine, prepare
from benchmarks.assembler_bench import read_metrics_archive_publication as archive


class RivalCoverageBundle(unittest.TestCase):
    def fixture(self):
        source = {"image_sha256": "a"*64, "receipt_file_sha256": "b"*64,
                  "reads": {"R1": "c"*64, "R2": "d"*64}, "covered_sha256": "e"*64}
        base = {"source": source, "stages": {"uncovered": {"status": "measured",
                "source_sha256": {"conseq_all.csv": "f"*64}, "provenance": "execution_pinned"}}}
        row = {"alias": "R001", archive.KEY: {"iva": base}, "diagnostics": {
            "iva": {"exact_coverage_zero_count": 1}}}
        run = {"tools": ["iva"]}
        obs = {"sample":"R001", "tool":"iva", "source": source,
               "uncovered_sha256": "f"*64, "uncovered_provenance": "execution_pinned",
               "status": "calculated", "length": 4, "zero_bases": 1, "covered_bases": 3,
               "value": "3/4", "implementation_sha256": SOURCE_SHA256,
               "selected_sequence_sha256": "1"*64, "overlap_size": 70,
               "track_sha256": {"exact_coverage": "2"*64, "exact_coverage_overlapped": "3"*64},
               "tracks": {"exact_coverage": {"length": 4, "zero_count": 1, "breadth_ge_1": .75},
                          "exact_coverage_overlapped": {"length": 4, "zero_count": 4}}}
        return run,row,obs

    def test_valid_recalculation_rebinds_exact_source(self):
        run,row,obs=self.fixture()
        with patch("benchmarks.work_rival_coverage_bundle.archive.validate_row"):
            self.assertEqual(current_arm(run,row,"iva",obs),Fraction(3,4))
            for field,value in (("uncovered_sha256","2"*64),("uncovered_provenance","wrong"),
                                ("value","1/2"),("zero_bases",2),("overlap_size",50)):
                bad={**obs,field:value}
                with self.subTest(field=field),self.assertRaises(ValueError):
                    current_arm(run,row,"iva",bad)
            for key in obs["source"]:
                bad=copy.deepcopy(obs);bad["source"][key]="other"
                with self.subTest(key=key),self.assertRaisesRegex(ValueError,"arm or uncovered"):
                    current_arm(run,row,"iva",bad)
            row["failures"]=["iva"]
            with self.assertRaisesRegex(ValueError,"no current successful"):
                current_arm(run,row,"iva",obs)

    def test_reuse_requires_current_original_profile(self):
        run,row,obs=self.fixture()
        obs.update(status="recovered",coverage_csv_sha256="4"*64)
        row["exact_profiles"]={"iva":{"implementation_sha256":SOURCE_SHA256,
            "selected_sequence_sha256":"1"*64,"selected_length":4,"coverage_csv_sha256":"4"*64}}
        with patch("benchmarks.work_rival_coverage_bundle.archive.validate_row"), \
                patch("benchmarks.work_rival_coverage_bundle.validate_exact_profiles"):
            self.assertEqual(current_arm(run,row,"iva",obs),Fraction(3,4))
            row["exact_profiles"]["iva"]["coverage_csv_sha256"]="5"*64
            with self.assertRaisesRegex(ValueError,"profile differs"):
                current_arm(run,row,"iva",obs)

    def test_combine_keeps_unrelated_facts_and_refuses_contradictions(self):
        r={"kind":"metric","sample":"R001","tool":"iva","metric":"exact_coverage",
           "value":"3/4","evidence":"report"}
        fact={"kind":"fact","name":"synthetic_admitted","evidence":"check","verified":True}
        self.assertEqual(combine([fact],[r]),[fact,r])
        self.assertEqual(combine([fact,r],[{**r,"value":"0.75","evidence":"other"}]),[fact,r])
        with self.assertRaisesRegex(ValueError,"conflicting existing"):
            combine([r],[{**r,"value":"1/2"}])
        for prior in (
            {"kind":"resolution","sample":"R001","tool":"iva","metric":"exact_coverage"},
            {"kind":"resolution_batch","metric":"exact_coverage","members":[{"sample":"R001","tool":"iva"}]}):
            with self.assertRaisesRegex(ValueError,"conflicts with existing resolution"):
                combine([prior],[r])

    def test_stale_existing_bundle_is_never_discarded(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"new"
            with self.assertRaisesRegex(ValueError,"existing bundle is stale"):
                prepare({}, {}, {"source_commit":"a"*40,"identity":"b"*64}, {},
                        snapshot="c"*40,reference="report",out=out,existing={"snapshot":"d"*40})
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
