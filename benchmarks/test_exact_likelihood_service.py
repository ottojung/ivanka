"""Durable scheduler state is not scientific evidence."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_service as s
from benchmarks.test_exact_likelihood_publication import base,proof


def job(alias,tool="ivanka",cohort="real"):
    b=base(tool)
    b["source"].update(alias=alias,cohort=cohort)
    return {"base":b,"kind":"archive","stages":["covered","uncovered"]}


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.store=e.Cache(self.root/"cache")
        self.state=s.Scheduler(self.store.root/"scheduler")

    def test_cooldown_is_stage_bound_and_survives_restart(self):
        j=job("R001")
        now=1000.
        doc=self.state.read(now)
        self.store.put(j["base"],"covered",proof(j["base"]))
        s.record_completion([j],self.store,doc,now)
        self.state.write(doc)
        reloaded=s.Scheduler(self.state.root).read(now+1)
        self.assertEqual(doc,reloaded)
        self.assertEqual(s.choose([[j]],self.store,reloaded,now+1,1),[])
        later=self.state.read(now+s.RETRY_SECONDS+1)
        self.assertEqual(s.choose([[j]],self.store,later,now+s.RETRY_SECONDS+1,1)[0][0]["stages"],
                         ["uncovered"])
        changed=deepcopy(j)
        changed["base"]["source"]["receipt_file_sha256"]="0"*64
        self.assertEqual(s.choose([[changed]],self.store,reloaded,now+1,1)[0][0]["stages"],
                         ["covered","uncovered"])

    def test_fair_physical_synthetic_order_and_work_conservation(self):
        groups=[[job(f"R{i:03}")] for i in range(1,5)]+[
            [job(f"H{i:03}",cohort="synthetic")] for i in range(1,4)]
        doc=self.state.read(10)
        selected=s.choose(groups,self.store,doc,10,6)
        self.assertEqual([g[0]["base"]["source"]["cohort"] for g in selected],
                         ["real","real","real","synthetic","real","synthetic"])
        doc["cursor"]=3
        selected=s.choose(groups[:2],self.store,doc,10,2)
        self.assertEqual(len(selected),2)
        self.assertEqual(s.choose([],self.store,doc,10,2),[])

    def test_attempt_never_creates_a_metric_and_lock_excludes_peer(self):
        j=job("R001")
        doc=self.state.read(10)
        s.record_completion([j],self.store,doc,10)
        self.assertIsNone(self.store.get(j["base"],"covered"))
        with e.controller_lock(self.store.root):
            with self.assertRaises(BlockingIOError):
                with e.controller_lock(self.store.root):
                    self.fail("duplicate controller entered")
        with e.controller_lock(self.store.root):
            pass

    def test_budget_retry_token_and_primary_completion_distinct(self):
        j=job("R001")
        prior={**proof(j["base"]),"status":"budget_exceeded","value":None,
               "charged_cells":e.CELL_BUDGET+1}
        self.store.put(j["base"],"covered",prior)
        retry={**j,"stages":["covered"],"prior_refusals":{"covered":prior}}
        self.assertNotEqual(s.stage_token(j,"covered"),s.stage_token(retry,"covered"))
        doc=self.state.read(10)
        self.assertEqual(s.choose([[retry]],self.store,doc,10,1),[[retry]])
        complete={**prior,"schema":e.RETRY_SCHEMA,"cell_budget":e.RETRY_CELL_BUDGET,
                  "status":"measured","value":2.,"prior_refusal":prior}
        self.store.put(j["base"],"covered",complete)
        self.assertEqual(s.choose([[retry]],self.store,doc,10,1),[])

    def test_malformed_or_symlink_state_refused(self):
        self.state.path.symlink_to(self.root/"missing")
        with self.assertRaises(ValueError):
            self.state.read(10)
        self.state.path.unlink()
        self.state.path.write_text("{}")
        self.state.path.chmod(0o600)
        with self.assertRaises(ValueError):
            self.state.read(10)


    def test_refresh_retains_groups_across_snapshot_skew(self):
        import contextlib
        import io
        prior = [[job("R001")]]
        skew = s.branch_data.UnsupportedSnapshot("unsupported snapshot transport stage")
        with patch.object(s, "signed_groups", side_effect=skew):
            tip, groups, error = s.refresh_groups(self.store, prior)
        self.assertIsNone(tip)
        self.assertIs(groups, prior)
        self.assertIsInstance(error, s.branch_data.UnsupportedSnapshot)
        with patch.object(s, "signed_groups", side_effect=ValueError("asset digest mismatch: runs.json")):
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                s.refresh_groups(self.store, prior)
        for fitted, marker in ((False, "EXACT_BACKFILL_SNAPSHOT_UNSUPPORTED"),
                               (True, "ABUNDANCE_BACKFILL_SNAPSHOT_UNSUPPORTED")):
            output = io.StringIO()
            with patch.object(s, "signed_groups", side_effect=skew), \
                    contextlib.redirect_stdout(output):
                _, kept, _ = s.refresh_groups(self.store, prior, fit_abundance=fitted)
            self.assertIs(kept, prior)
            self.assertIn(marker, output.getvalue())

    def test_signed_groups_reads_v2_and_classifies_future_transport(self):
        runs = {"runs": [
            {"cohort": "real", "tools": [], "samples": [{"alias": "R001"}]},
            {"cohort": "combined", "tools": [],
             "samples": [{"alias": "R-R001", "family": "physical"}]},
        ]}
        files = {"runs.json": json.dumps(runs, sort_keys=True,
                                         separators=(",", ":")).encode() + b"\n",
                 **{name: b"{}\n" for name in s.branch_data.ASSETS[1:]}}
        frame = s.branch_data.pack(files, stage=1)
        self.assertEqual(
            json.loads(gzip.decompress(frame).split(b"\n", 1)[0])["schema"],
            s.branch_data.SCHEMA_V2)

        def future_stage(header):
            header["stage"] = 2

        def reframe(change):
            line, body = gzip.decompress(frame).split(b"\n", 1)
            document = json.loads(line)
            change(document)
            return gzip.compress(
                json.dumps(document, separators=(",", ":")).encode() + b"\n" + body, mtime=0)

        with patch.object(s.branch_data, "Branch") as branch:
            branch.return_value.tip.return_value = "a" * 40
            branch.return_value.read.return_value = frame
            self.assertEqual(s.signed_groups(self.store), ("a" * 40, []))
            branch.return_value.read.return_value = reframe(future_stage)
            with self.assertRaises(s.branch_data.UnsupportedSnapshot):
                s.signed_groups(self.store)

    def test_signed_groups_rejects_invalid_snapshot_before_scheduling(self):
        with patch.object(s.branch_data,"Branch") as branch, \
                patch.object(s.branch_data,"unpack_report",return_value={}), \
                patch.object(s.exact,"validate_report",side_effect=ValueError("bad proof")), \
                patch.object(s.worker,"jobs") as jobs:
            branch.return_value.tip.return_value="a"*40
            with self.assertRaisesRegex(ValueError,"bad proof"):
                s.signed_groups(self.store,cohort="synthetic")
            jobs.assert_not_called()

    def test_signed_groups_passes_exact_scope(self):
        with patch.object(s.branch_data,"Branch") as branch, \
                patch.object(s.branch_data,"unpack_report",return_value={}), \
                patch.object(s.exact,"validate_report"), \
                patch.object(s.worker,"jobs",return_value=[]) as jobs:
            branch.return_value.tip.return_value="a"*40
            self.assertEqual(s.signed_groups(self.store,cohort="synthetic",
                             aliases=["H006"],tools=["ivanka"],retry_budget=True),("a"*40,[]))
            jobs.assert_called_once_with({},self.store,cohort="synthetic",
                                         aliases=["H006"],tools=["ivanka"],retry_budget=True)
