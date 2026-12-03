"""Regression tests for archived PX admission evidence binding."""
from pathlib import Path
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_admission_audit as audit


class LegacyAdmissionTests(unittest.TestCase):
    def test_legacy_arm_binds_both_actual_input_mates(self):
        px, data = Path("/px"), Path("/data")
        spec = {"id": "case", "sha256": {
            "reads/R1.fastq.gz": "a"*64, "reads/R2.fastq.gz": "b"*64}}
        reads = {"R1": "a"*64, "R2": "b"*64}
        source = {"image_sha256": "c"*64, "covered_sha256": "d"*64,
                  "receipt_file_sha256": "e"*64}
        item, case = {"id": "skesa"}, {"canonical_alias": "H192", "input_sha256": reads}
        receipt, folder, arm = px/"receipt", px/"output", {"read_sha256": reads}
        with patch.object(audit.legacy, "inspect", return_value=(source,folder,receipt,arm)), \
             patch.object(audit.legacy,"bind_reads",return_value=reads) as bind, \
             patch.object(audit.legacy,"verify_trimmed_input") as correction:
            self.assertEqual(audit.legacy_arm(px,data,spec,item,case),
                             ("skesa",folder,"c"*64,"d"*64,receipt,"e"*64))
            bind.assert_called_once_with(source,arm,[data/"case/reads/R1.fastq.gz",
                                                      data/"case/reads/R2.fastq.gz"],reads)
            correction.assert_not_called()
            with self.assertRaises(ValueError):
                audit.legacy_arm(px,data,spec,item,dict(case,input_sha256={"R1":"wrong"}))
            self.assertEqual(audit.legacy_arm(px,data,spec,{"id":"unicycler"},case)[0],
                             "unicycler")
            correction.assert_called_once_with(folder,
                [data/"case/reads/R1.fastq.gz",data/"case/reads/R2.fastq.gz"],source)

    def test_missing_source_is_reported_not_witnessed(self):
        entry = {audit.TRUTH:"a"*64,"reads/R1.fastq.gz":"b"*64,"reads/R2.fastq.gz":"c"*64}
        with patch.object(audit,"sha",return_value="a"*64), \
             patch.object(audit,"read_fasta",return_value=["ACGT"]):
            case, result = audit.score_case(("fixture",entry,Path("/truth"),[],
                                            {"skesa":"ValueError:missing receipt"}))
        self.assertEqual(case,"fixture")
        self.assertEqual(result["witnesses"],{})
        self.assertEqual(result["unavailable"],{"skesa":"ValueError:missing receipt"})
