"""Adopted records must still be supported by their own cited report."""
import copy
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.work_retained_rival_refresh import (
    historical_counter_records,
    revalidate_records,
)


class RetainedRivalRefresh(unittest.TestCase):
    def counter_fixture(self):
        source = {"receipt_file_sha256": "a"*64, "image_sha256": "b"*64}
        historical = {"kind": "frozen_original"}
        base = {"source": source, "archive": historical}
        row = {"alias": "R001", "score": {"iva": 1}, archive.KEY: {"iva": base}}
        run = {"samples": [row]}
        obs = {"sample": "R001", "tool": "iva", "source": source,
               "archive": historical, "terminal_receipt_sha256": "a"*64,
               "status": "historical_no_counter_capture", "counter_fields": []}
        record = {"kind": "resolution_batch", "metric": "retired_instructions",
                  "reason": "historical_unrecoverable", "evidence": "counter",
                  "members": [{"sample": "R001", "tool": "iva"}]}
        report = {"scope": "original_six_successful_frozen_rivals",
                  "qualification_claim": False, "resource_observer_counter_fields": 0,
                  "observations": [obs], "proposed_records": [record]}
        return run, report, record

    def test_counter_non_capture_is_source_bound(self):
        run, report, record = self.counter_fixture()
        with patch("benchmarks.work_retained_rival_refresh.manifest",return_value={"real": run}), \
                patch("benchmarks.work_retained_rival_refresh.archive.validate_row"):
            self.assertEqual(historical_counter_records({}, report, "counter"), [record])
            for field, value in (("terminal_receipt_sha256", "c"*64),
                                 ("counter_fields", ["instructions"]),
                                 ("status", "measured")):
                bad = copy.deepcopy(report)
                bad["observations"][0][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    historical_counter_records({}, bad, "counter")
            bad = copy.deepcopy(report)
            bad["proposed_records"][0]["members"].append({"sample": "R001","tool": "iva"})
            with self.assertRaises(ValueError):
                historical_counter_records({}, bad, "counter")
            run["samples"][0]["failures"] = ["iva"]
            with self.assertRaises(ValueError):
                historical_counter_records({}, report, "counter")

    def test_refresh_only_adopted_records(self):
        c = {"kind": "metric", "sample": "R001", "tool": "iva",
             "metric": "exact_coverage", "value": "3/4", "evidence": "coverage"}
        s = {**c, "metric": "soft_clip_count", "value": "10", "evidence": "clipping"}
        extra = {**s, "sample": "R002"}
        _, _, r = self.counter_fixture()
        kw = {"aligner_sha": "a"*64, "aligner_version": "test", "reader": lambda ref: {}}
        with patch("benchmarks.work_retained_rival_refresh.coverage_proposals",return_value=([c],[])), \
                patch("benchmarks.work_retained_rival_refresh.clipping_proposals",return_value=([s,extra],[],{})), \
                patch("benchmarks.work_retained_rival_refresh.historical_counter_records",return_value=[r]):
            self.assertEqual(revalidate_records({}, [c,r,s], **kw),
                             {"exact_coverage":1, "retired_instructions":1,"soft_clip_count":1})
            with self.assertRaisesRegex(ValueError, "source/value differs"):
                revalidate_records({}, [{**s,"value":"11"}], **kw)
            with self.assertRaisesRegex(ValueError, "separate reconciliation"):
                revalidate_records({}, [{"kind":"fact","name":"other"}], **kw)
            with self.assertRaisesRegex(ValueError, "resolution changed"):
                revalidate_records({}, [{**r,"members":[{"sample":"R002","tool":"iva"}]}], **kw)


if __name__ == "__main__":
    unittest.main()
