"""Distinguish observed registry readiness from exact signed receipt inclusion."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import version_publication as v
from benchmarks.assembler_bench import version_publication_reconciliation as r


def version(evidence="3"*64, *, preferred=False):
    row=v.case("H001","clonal","synthetic","2"*64,
               {"status":"success","score":9000},evidence)
    return {**v.version("ivanka","a"*40,"1"*64,preferred=preferred),"cases":[row]}


class ReconciliationTests(unittest.TestCase):
    def test_additional_attempt_and_metadata_normalization(self):
        first,second=version(),version("4"*64)
        public=v.merge([first],[second])
        counts=r.reconcile_ready(public,[second])
        self.assertEqual(counts["ready_receipts"],1)
        self.assertEqual(counts["signed_receipts"],1)
        self.assertEqual(counts["pending_receipts"],0)
        self.assertEqual(r.reconcile_ready([first],[second])["pending_receipts"],1)
        self.assertEqual(r.reconcile_ready([first],[version(preferred=True)])
                         ["pending_preferred_flags"],1)
        altered=deepcopy(first)
        altered["cases"][0]["runtime_seconds"]=1
        with self.assertRaisesRegex(ValueError,"immutable"):
            r.reconcile_ready([first],[altered])

    def test_source_archive_and_ready_are_readonly_and_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            source=root/"source.json"
            source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1"}))
            pin=v.register("selected",source,v.digest(source.read_bytes()),registry=root)
            ready=root/"ready"/(pin+".json")
            self.assertEqual(r.summarize([],root)["request_statuses"],{"awaiting_collection":1})
            ready.write_bytes(b"[]")
            self.assertEqual(r.summarize([],root)["request_statuses"],{"no_verified_ready_receipts":1})
            ready.write_bytes(v.encode([version()]))
            source.unlink()
            before={str(p):p.read_bytes() for p in root.rglob("*.json")}
            summary=r.summarize([version()],root)
            self.assertEqual(summary["request_statuses"],{"ready_receipts_signed":1})
            self.assertEqual(summary["requests"][0]["source_origin"],"archive_only")
            self.assertEqual(before,{str(p):p.read_bytes() for p in root.rglob("*.json")})
            archive=root/"source-specs"/next(iter((root/"source-specs").iterdir())).name
            archive.write_text("{}")
            summary=r.summarize([version()],root)
            self.assertEqual(summary["requests_with_source_errors"],1)
            self.assertEqual(summary["requests"][0]["signed_receipts"],1)
            orphan=root/"ready"/("f"*64+".json")
            orphan.write_bytes(b"[]")
            self.assertEqual(r.summarize([version()],root)["orphaned_ready_request_sha256"],["f"*64])

    def test_malformed_or_changed_ready_conflict_not_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            source=root/"source.json"
            source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1"}))
            pin=v.register("selected",source,v.digest(source.read_bytes()),registry=root)
            ready=root/"ready"/(pin+".json")
            bad=version()
            bad["cases"][0]["runtime_seconds"]=1
            ready.write_bytes(v.encode([bad]))
            self.assertEqual(r.summarize([version()],root)["request_statuses"],
                             {"unavailable_or_conflict":1})
            ready.unlink()
            ready.symlink_to(source)
            self.assertEqual(r.summarize([version()],root)["request_statuses"],
                             {"unavailable_or_conflict":1})

    def test_conflicting_unpublished_ready_rows_follow_publisher_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            pins=[]
            for i in range(3):
                source=root/("source-%s.json"%i)
                source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","index":i}))
                pins.append(v.register("selected",source,v.digest(source.read_bytes()),registry=root))
            first,second,third=sorted(pins)
            good=version()
            bad=deepcopy(good)
            bad["cases"][0]["runtime_seconds"]=1
            for pin,rows in ((first,[good]),(second,[bad]),(third,[version("4"*64)])):
                (root/"ready"/(pin+".json")).write_bytes(v.encode(rows))
            report=r.summarize([],root)
            self.assertEqual([row["status"] for row in report["requests"]],
                             ["awaiting_signed_publication","ready_registry_merge_conflict",
                              "awaiting_signed_publication"])
            self.assertEqual(report["requests"][1]["pending_receipts"],1)

    def test_calibration_observed_deferral_is_not_verified_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            plan=root/"plan.json"
            plan.write_text("{}")
            campaign=root/"campaign.json"
            case="hcv_hiv_15pct-s007-bg180"
            campaign.write_bytes(v.encode({"calibration_rival":"haploflow",
                "candidate_source_commit":"a"*40,"candidate_image":"b"*64,
                "receipt_sha256":"c"*64,"explicit_case_list":[case]}))
            (root/"controller-summary.json").write_bytes(v.encode({"controllers":[
                {"case":case,"status":"pregrant_capacity_deferred"}]}))
            spec={"campaign_path":str(campaign),"campaign_sha256":v.digest(campaign.read_bytes()),
                  "plan_path":str(plan),"plan_sha256":v.digest(plan.read_bytes())}
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=[case]):
                summary=r.calibration_summary(spec)
            self.assertEqual(summary["observed_controller_statuses"],{"pregrant_capacity_deferred":1})
            self.assertEqual(summary["observed_armed_requests"],0)
            self.assertEqual(summary["observed_seal_files"],0)
            self.assertNotIn("terminal_count",summary)
