"""Physical readback must not mix candidate versions or invent observations."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded.p0_physical_evidence import evaluate, join, verify_arm, campaign_batches, identity_failure_retry_plan, recover_identity_failures
from benchmarks.expanded.p1_full464_controller import input_fingerprint, sha256
from benchmarks.expanded.gate import SCORE_ORIGIN

IMAGE = "a" * 64
COMMIT = "b" * 40
HASHES = {"reads/R1.fastq.gz": "c" * 64, "reads/R2.fastq.gz": "d" * 64}


def write(path, data):
    path.write_text(json.dumps(data))


def case():
    return {
        "case_id": "physical-canary-R001", "candidate_image": IMAGE,
        "candidate_source_commit": COMMIT, "case_hashes": HASHES,
        "input_sha256": input_fingerprint(HASHES),
        "result": {"sha256": IMAGE, "status": "success", "score": 21,
                   "score_origin": SCORE_ORIGIN, "truth_used_at_assembly_time": False,
                   "container_dead": True, "output_sha256": {"conseq.csv": "e"*64}},
        "guard": {"status": "completed", "teardown": {
            "cid": "f"*64, "fresh_absence_check": True, "container_removed": True}},
    }


class PhysicalEvidenceTests(unittest.TestCase):
    def test_guard_and_score_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            row = case()
            write(p / "case.json", row)
            self.assertEqual(verify_arm(p, row, IMAGE, COMMIT,
                             scorer=lambda _: (21, "e"*64)), row["result"])
            with self.assertRaisesRegex(ValueError, "MAX readback differs"):
                verify_arm(p, row, IMAGE, COMMIT, scorer=lambda _: (20, "e"*64))
            row["guard"]["teardown"]["cid"] = None
            write(p / "case.json", row)
            with self.assertRaisesRegex(ValueError, "completed guard"):
                verify_arm(p, row, IMAGE, COMMIT, scorer=lambda _: (21, "e"*64))

    def test_join_only_same_image_and_unique_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            row = case()
            baseline = p / "baseline.jsonl"
            old = {"score": 99, "status": "success", "sha256": "9"*64}
            rival = {"score": 20, "status": "success"}
            with baseline.open("w") as f:
                for i in range(1, 199):
                    f.write(json.dumps({"id": f"R{i:03d}", "cohort": "real",
                        "input_sha256": row["input_sha256"] if i == 1 else f"{i:064x}",
                        "results": {"ivanka": old, "iva": rival}}) + "\n")
            out = p / "batch"
            folder = out / row["case_id"]
            folder.mkdir(parents=True)
            write(folder / "case.json", row)
            (out / "results.jsonl").write_text(json.dumps(row) + "\n")
            prepared = {"candidate_image": IMAGE, "candidate_source_commit": COMMIT,
                        "explicit_case_list": [row["case_id"]]}
            write(out / "prepared_manifest.json", prepared)
            write(out / "summary.json", {"spawned": True,
                "prepared_manifest_sha256": sha256(out / "prepared_manifest.json"),
                "cases_completed": [row["case_id"]], "cases_selected": [row["case_id"]]})
            args = (baseline, sha256(baseline), [out], IMAGE, COMMIT)
            scorer = lambda _: (21, "e"*64)
            joined = join(*args, scorer=scorer)
            self.assertEqual(len(joined), 1)
            self.assertEqual(joined[0]["results"]["ivanka"]["score"], 21)
            self.assertFalse(evaluate(joined)["p0_pass"])
            with self.assertRaisesRegex(ValueError, "duplicate candidate"):
                join(baseline, sha256(baseline), [out, out], IMAGE, COMMIT, scorer=scorer)
            with self.assertRaisesRegex(ValueError, "batch identity"):
                join(baseline, sha256(baseline), [out], "8"*64, COMMIT, scorer=scorer)

    def test_campaign_snapshot_excludes_running_and_checks_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve()
            cases = ["physical-canary-R001", "physical-canary-R002"]
            manifest = {"schema":"ivanka.core.parallel-campaign.v1", "armed":True,
                        "candidate_image": IMAGE, "candidate_source_commit": COMMIT,
                        "explicit_case_list": cases,
                        "parallel_contract":{"priority":0,"profile":{"background":False}}}
            write(p/"campaign.json",manifest)
            one = p/cases[0]/"result"
            two = p/cases[1]/"result"
            one.mkdir(parents=True)
            two.mkdir(parents=True)
            write(one/"prepared_manifest.json",{"explicit_case_list":[cases[0]]})
            write(one/"summary.json",{})
            pin = sha256(p/"campaign.json")
            self.assertEqual(campaign_batches(p,pin,IMAGE,COMMIT),[one])
            with self.assertRaisesRegex(ValueError,"campaign identity"):
                campaign_batches(p,"0"*64,IMAGE,COMMIT)
            write(two/"prepared_manifest.json",{"explicit_case_list":[cases[0]]})
            write(two/"summary.json",{})
            with self.assertRaisesRegex(ValueError,"campaign batch roster"):
                campaign_batches(p,pin,IMAGE,COMMIT)

    def test_identity_retry_requires_explicit_exact_failed_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve()
            failed = case()
            failed["result"].update(status="failed", error="identity_lost",
                                    guard_error="identity_lost", score=None,
                                    returncode=None, exit_code=None)
            failed["guard"]["status"] = "fail_closed"
            good = case()
            good["guard"]["teardown"]["cid"] = "1"*64

            def batch(name, row):
                root = p/name
                folder = root/row["case_id"]
                folder.mkdir(parents=True)
                write(folder/"case.json",row)
                (root/"results.jsonl").write_text(json.dumps(row)+"\n")
                ids = [row["case_id"]]
                write(root/"prepared_manifest.json",{"candidate_image":IMAGE,
                    "candidate_source_commit":COMMIT,"explicit_case_list":ids})
                write(root/"summary.json",{"spawned":True,
                    "prepared_manifest_sha256":sha256(root/"prepared_manifest.json"),
                    "cases_completed":ids,"cases_selected":ids})
                return root

            first = batch("failed",failed)
            retry = batch("retry",good)
            scorer = lambda _: (21,"e"*64)
            plan = identity_failure_retry_plan([first],IMAGE,COMMIT,scorer=scorer)
            self.assertEqual([r["alias"] for r in plan],["R001"])
            self.assertEqual(identity_failure_retry_plan([retry],IMAGE,COMMIT,scorer=scorer),[])
            rows = [{"id":"R001","input_sha256":failed["input_sha256"],
                     "cohort":"real","results":{"ivanka":failed["result"]}}]
            pin = sha256(retry/"results.jsonl")
            recovered, audit = recover_identity_failures(rows,plan,[(retry,pin)],
                                                         IMAGE,COMMIT,scorer=scorer)
            self.assertEqual(recovered[0]["results"]["ivanka"],good["result"])
            self.assertEqual(rows[0]["results"]["ivanka"]["status"],"failed")
            self.assertEqual(audit[0]["case_sha256"],plan[0]["case_sha256"])
            self.assertEqual(audit[0]["retry_ledger_sha256"],pin)
            self.assertEqual(identity_failure_retry_plan([first],IMAGE,COMMIT,scorer=scorer),plan)
            with self.assertRaisesRegex(ValueError,"retry ledger digest"):
                recover_identity_failures(rows,plan,[(retry,"0"*64)],IMAGE,COMMIT,scorer=scorer)
            with self.assertRaisesRegex(ValueError,"lacks an original"):
                recover_identity_failures(rows,[],[(retry,pin)],IMAGE,COMMIT,scorer=scorer)
            with self.assertRaisesRegex(ValueError,"lacks an original"):
                recover_identity_failures(rows,plan,[(retry,pin),(retry,pin)],IMAGE,COMMIT,scorer=scorer)
            with self.assertRaisesRegex(ValueError,"original failure proof"):
                recover_identity_failures(rows,[dict(plan[0],case_sha256="0"*64)],[(retry,pin)],
                                          IMAGE,COMMIT,scorer=scorer)
            failed["result"].update(error="observed_rss_limit",guard_error="observed_rss_limit")
            resource = batch("resource",failed)
            self.assertEqual(identity_failure_retry_plan([resource],IMAGE,COMMIT,scorer=scorer),[])

    def test_missing_staged_input_retry_does_not_accept_arbitrary_failure(self):
        from benchmarks.expanded.p0_physical_evidence import missing_staged_input, failure_retry_plan, recover_failures
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            failed=case()
            batch=p/"failed"
            name=failed["case_id"]
            mate="reads/R1.fastq.gz"
            path=batch/"physical-inputs"/name/mate
            error=f"post_score_input_drift:[Errno 2] No such file or directory: '{path}'"
            failed["result"].update(status="failed", score=None, exit_code=0, returncode=0,
                                    error=error, source_hashes=HASHES)
            self.assertEqual(missing_staged_input(failed,batch),mate)
            for change in ({"returncode":1},{"guard_error":"watchdog_failed"},
                           {"error":"post_score_input_drift:hash mismatch"},
                           {"error":error.replace(str(batch),"/unrelated")},
                           {"source_hashes":{}}):
                row={**failed,"result":{**failed["result"],**change}}
                self.assertIsNone(missing_staged_input(row,batch))
            good=case()
            good["guard"]["teardown"]["cid"]="1"*64
            def write_batch(root,row):
                folder=root/row["case_id"]
                folder.mkdir(parents=True)
                write(folder/"case.json",row)
                (root/"results.jsonl").write_text(json.dumps(row)+"\n")
                ids=[row["case_id"]]
                write(root/"prepared_manifest.json",{"candidate_image":IMAGE,
                    "candidate_source_commit":COMMIT,"explicit_case_list":ids})
                write(root/"summary.json",{"spawned":True,
                    "prepared_manifest_sha256":sha256(root/"prepared_manifest.json"),
                    "cases_completed":ids,"cases_selected":ids})
            write_batch(batch,failed)
            retry=p/"retry"
            write_batch(retry,good)
            scorer=lambda _:(21,"e"*64)
            self.assertEqual(identity_failure_retry_plan([batch],IMAGE,COMMIT,scorer=scorer),[])
            plan=failure_retry_plan([batch],IMAGE,COMMIT,scorer=scorer,include_missing_inputs=True)
            self.assertEqual(plan[0]["reason"],"missing_staged_input_after_success")
            self.assertEqual(plan[0]["missing_mate"],mate)
            rows=[{"id":"R001","input_sha256":failed["input_sha256"],
                   "results":{"ivanka":failed["result"]}}]
            rec,audit=recover_failures(rows,plan,[(retry,sha256(retry/"results.jsonl"))],
                                      IMAGE,COMMIT,scorer=scorer,include_missing_inputs=True)
            self.assertEqual(rec[0]["results"]["ivanka"],good["result"])
            self.assertEqual(audit[0]["missing_mate"],mate)
