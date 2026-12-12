import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from benchmarks import clean_run, retained_artifacts
from benchmarks.assembler_bench import px_cohort_scheduler as sched
from benchmarks.assembler_bench import px_unowned_failure_gc as orphan
from benchmarks.assembler_bench import px_unscored_table_gc as tables
from benchmarks.assembler_bench import px_closed_remap_gc as remap_gc
from benchmarks.assembler_bench import remap_runner as remap


class HistoricalCleanupTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root/"state/parallel-arm-locks").mkdir(parents=True)
        self.arm = {"tool_id":"skesa","cohort":"physical","alias":"PX-R001",
                    "source_commit":"a"*40,"adapter_commit":"b"*40,
                    "image_sha256":"c"*64,
                    "input_sha256":{"R1":"d"*64,"R2":"e"*64}}
        self.receipt = sched.record_outcome(
            self.root,self.arm,None,"failure",failure_reason="watchdog_evidence_unreadable",
            runner_receipt_sha256="f"*64)
        self.output = self.root/"outputs/skesa-PX-R001"
        self.output.mkdir(parents=True)
        self.store = SimpleNamespace(root=self.root,latest={},lease_active=lambda _:False,
                                     dead=lambda _:True)
        p = patch("benchmarks.migrate_scratch_archives._active_fds",return_value=None)
        p.start()
        self.addCleanup(p.stop)

    def test_orphan_requires_fresh_mount_absence_and_no_result(self):
        scratch=self.output/"scratch"
        scratch.mkdir()
        (scratch/"working.sam").write_text("garbage")
        (self.output/"nuc.csv").write_text("unscored root output")
        (self.output/"coverage_maps").mkdir()
        (self.output/"coverage_maps/coverage.svg").write_text("generated")
        (self.output/"timing.json").write_text("{}")
        with patch.object(orphan,"_absent",return_value=False):
            with self.assertRaisesRegex(ValueError,"ownership"):
                orphan.retire(self.output,self.store,apply=True)
        with patch.object(orphan,"_absent",return_value=True) as absent:
            report=orphan.retire(self.output,self.store,apply=True)
        self.assertEqual(report["status"],"cleaned")
        self.assertEqual(absent.call_count,2)
        self.assertFalse(scratch.exists())
        self.assertFalse((self.output/"nuc.csv").exists())
        self.assertFalse((self.output/"coverage_maps").exists())
        self.assertTrue((self.output/"timing.json").exists())
        self.assertEqual(sched.verify_receipt(self.root,self.arm),self.receipt)

    def test_unscored_tables_preserve_source_pins(self):
        path=sched.receipt_path(self.root,self.arm)
        source={"receipt":sched.sha256_file(path)}
        seal=retained_artifacts.seal_terminal_evidence(self.output,{"failure":self.receipt},source)[0]
        data=self.output/"nuc.csv"; data.write_text("unscored")
        pin=self.output/"conseq.csv"; pin.write_text("pinned")
        source["conseq.csv"]=sched.sha256_file(pin)
        seal.unlink(); seal.with_name(seal.name+".sha256").unlink()
        seal=retained_artifacts.seal_terminal_evidence(self.output,{"failure":self.receipt},source)[0]
        evidence=retained_artifacts.sealed_document(seal)
        with patch.object(clean_run,"sealed_binding_with_seal",return_value=(evidence,source,"1"*64,"px:"+sched.receipt_id(self.arm),seal)):
            self.assertEqual(tables.retire(self.output,self.store,apply=True)["status"],"cleaned")
        self.assertFalse(data.exists())
        self.assertEqual(pin.read_text(),"pinned")
        self.assertTrue(seal.exists())

    def test_interrupted_remap_superseded_measured_case(self):
        run="remap-real-old"; alias="R002"
        folder=self.root/"remap/attempts"/(alias+"-"+run)
        scratch=folder/"scratch"; scratch.mkdir(parents=True)
        (scratch/"working.sam").write_text("garbage")
        argv=["podman","--name","old","--cidfile",str(folder/"cid-exec"),str(folder)+":/results:rw"]
        digest=hashlib.sha256(json.dumps(argv,sort_keys=True).encode()).hexdigest()
        inputs={"read_sha256":{"R1":"a"*64,"R2":"b"*64},"canonical_manifest_sha256":"c"*64}
        image={"id":"d"*64,"digest":"sha256:"+"e"*64}
        source={"commit":"f"*40}
        plan={"schema":remap.PLAN_SCHEMA,"alias":alias,"run_id":run,"attempt_id":"a",
              "argv":argv,"argv_sha256":digest,"inputs":inputs,"image":image,"source":source}
        def write(p,doc):p.write_text(json.dumps(doc))
        write(folder/"plan.json",plan)
        from benchmarks.assembler_bench.exploratory_runtime import pilot
        from benchmarks.assembler_bench.remap_pilot_cli import AUTHORIZATION_SCHEMA, AUTHORIZATION_SCOPE
        write(folder/"authorization.json",{"alias":alias,"run_id":run,"expires_at_utc":1,
             "schema":AUTHORIZATION_SCHEMA,"scope":AUTHORIZATION_SCOPE,"watchdog_graphroot":pilot.STORE})
        write(folder/"receipt.json",{"schema":"ivanka.guarded-canary.receipt.v1","status":"attempted",
             "case":alias,"attempt_id":"a","argv_sha256":digest})
        final=folder.parent/"R002-remap-real-new"/"conseq.csv"
        final.parent.mkdir(); final.write_text("ACGT")
        canonical={"schema":remap.RECEIPT_SCHEMA,"alias":alias,"cohort":"real","run_id":"remap-real-new",
                   "status":"measured","qualification_claim":"NONE","de_novo":False,
                   "inputs":inputs,"image":image,"source":source,
                   "outputs":{"conseq_csv_sha256":sched.sha256_file(final),"final_max_path_retained":str(final)}}
        canonical["receipt_sha256"]=remap.digest(canonical)
        p=sched.remap_receipt_path(self.root,alias);p.parent.mkdir(parents=True);write(p,canonical)
        with patch.object(remap_gc,"_absent",return_value=False):
            with self.assertRaisesRegex(ValueError,"owned"):
                remap_gc.retire(folder,self.store,apply=True)
        with patch.object(remap_gc,"_absent",return_value=True) as absent:
            self.assertEqual(remap_gc.retire(folder,self.store,apply=True)["status"],"cleaned")
        self.assertEqual(absent.call_count,2)
        self.assertEqual(final.read_text(),"ACGT")
        self.assertFalse(scratch.exists())

if __name__=="__main__":
    unittest.main()
