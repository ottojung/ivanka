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

    def test_contained_ready_validates_receipts_without_full_inventory_merge(self):
        first, second = version(), version("4"*64)
        public = v.merge([first], [second])
        with patch.object(v,"merge", wraps=v.merge) as merge:
            self.assertEqual(r.reconcile_ready(public,[])["ready_receipts"],0)
            self.assertEqual(r.reconcile_ready(public,[second])["signed_receipts"],1)
            merge.assert_not_called()
            self.assertEqual(r.reconcile_ready(public,[version(preferred=True)])
                             ["pending_preferred_flags"],1)
            merge.assert_called_once()
            changed=deepcopy(second)
            changed["cases"][0]["runtime_seconds"]=1
            with self.assertRaisesRegex(ValueError,"immutable"):
                r.reconcile_ready(public,[changed])
            self.assertEqual(merge.call_count,2)

    def test_fast_path_does_not_hide_prior_pending_projection_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            pins=[]
            for i in range(4):
                source=root/(f"source-{i}.json")
                source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","index":i}))
                pins.append(v.register("selected",source,v.digest(source.read_bytes()),registry=root))
            first,second,third,fourth=sorted(pins)
            public=[version()]
            pending=version("4"*64, preferred=True)
            conflicting=deepcopy(pending)
            conflicting["cases"][0]["runtime_seconds"]=1
            for pin,rows in ((first,[pending]),(second,public),(third,[]),(fourth,[conflicting])):
                (root/"ready"/(pin+".json")).write_bytes(v.encode(rows))
            report=r.summarize(public,root)
            self.assertEqual([x["status"] for x in report["requests"]],
                ["awaiting_signed_publication","ready_receipts_signed",
                 "no_verified_ready_receipts","ready_registry_merge_conflict"])
            self.assertEqual(report["requests"][3]["pending_receipts"],1)

    def test_projected_backlog_deduplicates_and_excludes_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"ready").mkdir()
            pins=[]
            for i in range(5):
                source=root/(f"source-{i}.json")
                source.write_bytes(v.encode({"schema":"ivanka.p1.selected-readback.v1","index":i}))
                pins.append(v.register("selected",source,v.digest(source.read_bytes()),registry=root))
            first,second,third,fourth,fifth=sorted(pins)
            public=[version()]
            pending=version("4"*64,preferred=True)
            incompatible=deepcopy(pending)
            incompatible["cases"][0]["runtime_seconds"]=1
            additional={**v.version("ivanka","a"*40,"6"*64),
                        "cases":version("5"*64)["cases"]}
            for pin,rows in ((first,[pending]),(second,[pending]),
                             (third,[incompatible]),(fourth,[additional]),(fifth,public)):
                (root/"ready"/(pin+".json")).write_bytes(v.encode(rows))
            report=r.summarize(public,root)
            self.assertEqual(report["projected_publication_backlog"],{
                "unique_receipts":2,"outcomes":{"success":2},
                "unique_versions":1,"unique_preferred_flags":1})
            self.assertEqual(report["request_statuses"],{
                "awaiting_signed_publication":3,"ready_registry_merge_conflict":1,
                "ready_receipts_signed":1})
            self.assertEqual(sum(row.get("pending_receipts",0) for row in report["requests"]),4)

    def test_overlay_alternate_source_reconciles_against_signed_row(self):
        a={**v.version("ivanka","a"*40,"1"*64,artifact="2"*64),
           "cases":version()["cases"]}
        b={**v.version("ivanka","b"*40,"1"*64,artifact="2"*64),
           "cases":version("4"*64)["cases"]}
        public=v.merge([a],[b])
        self.assertEqual(r.reconcile_ready([a],[b])["pending_receipts"],1)
        self.assertEqual(r.reconcile_ready(public,[b])["signed_receipts"],1)
        with self.assertRaisesRegex(ValueError,"immutable"):
            r.reconcile_ready(public,[{**b,"source_commit":"c"*40}])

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

    def test_core_campaign_signed_and_observed_metadata_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            registry=root/"registry"
            (registry/"ready").mkdir(parents=True)
            campaign=root/"campaign.json"
            cases=["physical-canary-R008","minority_30pct-s000"]
            campaign.write_bytes(v.encode({"schema":"ivanka.core.parallel-campaign.v1",
                "armed":True,"candidate_source_commit":"a"*40,"candidate_image":"1"*64,
                "explicit_case_list":cases,"calibration_rival":None,
                "calibration_plan_sha256":None}))
            source=root/"version-source.json"
            source.write_bytes(v.encode({"schema":v.CORE_CAMPAIGN,
                "campaign_path":str(campaign),"campaign_sha256":v.digest(campaign.read_bytes())}))
            pin=v.register("core-campaign",source,v.digest(source.read_bytes()),registry=registry)
            ready=registry/"ready"/(pin+".json")
            ready.write_bytes(v.encode([version()]))
            folder=root/cases[0]/"result"/cases[0]
            folder.mkdir(parents=True)
            (root/cases[0]/"request.json").write_text("unverified")
            (folder/"terminal_evidence.json.sha256").write_text("unverified")
            (root/"controller-summary.json").write_bytes(v.encode({"controllers":[
                {"case":cases[0],"status":"controller_terminal"},
                {"case":cases[1],"status":"not_launched_after_local_drain"}]}))
            before={str(p):p.read_bytes() for p in root.rglob("*") if p.is_file()}
            report=r.summarize([version()],registry)
            self.assertEqual(report["request_statuses"],{"ready_receipts_signed":1})
            row=report["requests"][0]
            self.assertEqual(row["signed_receipts"],1)
            self.assertEqual(row["replay_dependencies"]["by_role"]["core_campaign"],{"verified":1})
            summary=row["core_campaign"]
            self.assertEqual(summary["requested_cases"],2)
            self.assertEqual(summary["observed_cases_with_same_attempt_request_and_seal"],1)
            self.assertEqual(summary["observed_controller_statuses"],{
                "controller_terminal":1,"not_launched_after_local_drain":1})
            self.assertFalse(summary["terminal_readback_verified"])
            self.assertEqual(before,{str(p):p.read_bytes() for p in root.rglob("*") if p.is_file()})
            campaign.unlink()
            report=r.summarize([version()],registry)
            self.assertEqual(report["request_statuses"],{"ready_receipts_signed":1})
            self.assertEqual(report["requests_with_source_errors"],1)
            self.assertEqual(report["requests_with_dependency_issues"],1)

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

    def observation_fixture(self, root):
        plan=root/"plan.json"
        plan.write_text("{}")
        campaign=root/"campaign.json"
        cases=["case-a","case-b","case-c"]
        campaign.write_bytes(v.encode({"calibration_rival":"haploflow",
            "candidate_source_commit":"a"*40,"candidate_image":"b"*64,
            "receipt_sha256":"c"*64,"explicit_case_list":cases}))
        spec={"campaign_path":str(campaign),"campaign_sha256":v.digest(campaign.read_bytes()),
              "plan_path":str(plan),"plan_sha256":v.digest(plan.read_bytes())}
        return spec,cases

    def test_missing_summary_distinguishes_observed_request_and_seal_presence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            spec,cases=self.observation_fixture(root)
            first=root/cases[0]
            first.mkdir()
            (first/"request.json").write_text("not authenticated")
            second=root/cases[1]
            folder=second/"retry-001"/"result"/cases[1]
            folder.mkdir(parents=True)
            (folder/"terminal_evidence.json.sha256").write_text("not authenticated")
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=cases):
                summary=r.calibration_summary(spec)
            self.assertEqual(summary["controller_summary_observation"],"missing")
            self.assertIsNone(summary["observed_controller_statuses"])
            self.assertEqual(summary["observed_armed_requests"],1)
            self.assertEqual(summary["observed_seal_files"],1)
            self.assertEqual(summary["observed_case_file_presence"],{
                "request_present_seal_missing":1,"seal_present_request_missing":1,
                "neither_present":1})
            self.assertEqual(summary["observed_attempt_file_presence"],{
                "request_present_seal_missing":1,"seal_present_request_missing":1,
                "neither_present":2})
            self.assertFalse(summary["terminal_readback_verified"])
            self.assertNotIn("terminal_count",summary)
            self.assertFalse((root/"controller-summary.json").exists())

    def test_observed_unsealed_status_is_not_other_or_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            spec,cases=self.observation_fixture(root)
            summary=root/"controller-summary.json"
            summary.write_bytes(v.encode({"controllers":[
                {"case":cases[0],"status":"controller_unsealed"},
                {"case":cases[1],"status":"controller_storage_error"},
                {"case":cases[2],"status":"unknown_future_status"}]}))
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=cases):
                result=r.calibration_summary(spec)
            self.assertEqual(result["controller_summary_observation"],"present_unverified")
            self.assertEqual(result["observed_controller_statuses"],{
                "controller_unsealed":1,"controller_storage_error":1,"other":1})
            self.assertEqual(result["controller_summary_sha256"],v.digest(summary.read_bytes()))
            self.assertFalse(result["terminal_readback_verified"])

    def test_observation_rejects_symlink_and_special_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            spec,cases=self.observation_fixture(root)
            home=root/cases[0]
            home.mkdir()
            other=root/"other"
            other.mkdir()
            request=home/"request.json"
            request.symlink_to(other/"missing")
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=cases):
                with self.assertRaisesRegex(ValueError,"unsafe observation path"):
                    r.calibration_summary(spec)
                request.unlink()
                request.mkdir()
                with self.assertRaisesRegex(ValueError,"unsafe observation file"):
                    r.calibration_summary(spec)
                request.rmdir()
                (home/"result").symlink_to(other,target_is_directory=True)
                with self.assertRaisesRegex(ValueError,"unsafe observation path"):
                    r.calibration_summary(spec)

    def test_observation_rejects_bad_summary_without_claiming_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            spec,cases=self.observation_fixture(root)
            path=root/"controller-summary.json"
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=cases):
                for rows in ([{"case":cases[0],"status":"controller_terminal"}]*3,
                             [{"case":c,"status":None} for c in cases],
                             [None,None,None]):
                    path.write_bytes(v.encode({"controllers":rows}))
                    with self.assertRaisesRegex(ValueError,"roster differs"):
                        r.calibration_summary(spec)
                path.write_bytes(b'{"controllers":[]}')
                with patch.object(r.dependencies,"MAX_METADATA_BYTES",4):
                    with self.assertRaisesRegex(ValueError,"unsafe controller summary size"):
                        r.calibration_summary(spec)

    def test_case_presence_does_not_pair_files_across_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            spec,cases=self.observation_fixture(root)
            first=root/cases[0]
            first.mkdir()
            (first/"request.json").write_text("unverified")
            split=first/"retry-002"/"result"/cases[0]
            split.mkdir(parents=True)
            (split/"terminal_evidence.json.sha256").write_text("unverified")
            second=root/cases[1]
            paired=second/"result"/cases[1]
            paired.mkdir(parents=True)
            (second/"request.json").write_text("unverified")
            (paired/"terminal_evidence.json.sha256").write_text("unverified")
            with patch("benchmarks.expanded.calibration_readback.campaign_identity",
                       return_value=cases):
                result=r.calibration_summary(spec)
            self.assertEqual(result["observed_case_file_presence"],
                             {"request_and_seal_present":2,"neither_present":1})
            self.assertEqual(result["observed_cases_with_same_attempt_request_and_seal"],1)
            self.assertEqual(result["observed_attempt_file_presence"],
                             {"request_present_seal_missing":1,"seal_present_request_missing":1,
                              "request_and_seal_present":1,"neither_present":1})
            self.assertFalse(result["terminal_readback_verified"])
