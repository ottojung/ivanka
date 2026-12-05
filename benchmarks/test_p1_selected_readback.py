import unittest
from unittest.mock import patch
from benchmarks.expanded import p1_selected_readback as r


class SelectedReadbackTests(unittest.TestCase):
    def test_replacement_never_inherits_original_rivals(self):
        inv={"original_candidate_cases":["a"],"replacement_candidate_cases":[
            {"parent":"b","case":"b-replaced","input_sha256":"b"*64,"plan_sha256":"c"*64}]}
        frozen={"b":{"family":"mixed","truth_validation":{"parent_only":True}}}
        original={"a":{"id":"a","results":{"ivanka":{}}},"b":{"id":"b","results":{"iva":{}}}}
        arms={("b","ivanka"):{"result":{"status":"success"},"evidence":{}}}
        rows=r.build_rows(inv,original,arms,frozen)
        self.assertEqual(set(rows[1]["results"]),{"ivanka"})
        self.assertEqual(rows[1]["input_sha256"],"b"*64)
        self.assertFalse(rows[1]["provenance"]["parent_rival_reuse"])
        self.assertNotIn("truth_validation",rows[1])

    def test_pending_candidate_not_counted_as_measured_failure(self):
        inv={"original_candidate_cases":["a"],"replacement_candidate_cases":[{"parent":"b"}]}
        rows=[{"id":"b","results":{"iva":{"status":"failed"}}}]
        with patch.object(r.original,"sample_progress",return_value={}) as progress:
            out=r.progress(inv,rows)
        progress.assert_called_once_with([],None)
        self.assertEqual(out["candidate_observed"],0)
        self.assertEqual(out["arm_counts"]["iva"],{"observed":2,"pending":0})
        self.assertEqual(out["arm_counts"]["ivanka"],{"observed":0,"pending":2})

    def test_duplicate_measurement_refused(self):
        arms={}
        r.add(arms,("a","iva"),{"status":"failed"},{})
        with self.assertRaisesRegex(ValueError,"duplicate"):
            r.add(arms,("a","iva"),{"status":"success"},{})
