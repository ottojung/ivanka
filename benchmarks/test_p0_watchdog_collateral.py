import unittest

from benchmarks.expanded import p0_watchdog_collateral as c

OWN="a"*64
FOREIGN="b"*64
PROOF={"cid":OWN,"container_removed":True,"fresh_absence_check":True,
       "method":"exact_cid_inspect","absence_proof":{"observed_absent":True}}


class CollateralWatchdogTests(unittest.TestCase):
    def fixture(self):
        row={"result":{"status":"failed","error":"watchdog_failed","guard_error":"watchdog_failed",
                       "score":None,"returncode":None,"exit_code":None},
             "guard":{"status":"fail_closed","teardown":PROOF}}
        events=[{"lease":"own","owner":"own","state":"active","mode":"pilot","cid":OWN,"at_utc":2380},
                {"lease":"foreign","owner":"foreign","state":"active","mode":"pilot","cid":FOREIGN,"at_utc":0},
                {"lease":"foreign","owner":"foreign","state":"released","cid":FOREIGN,"at_utc":2401.5,
                 "proof":{"pilot_container_id":FOREIGN,"fresh_absence_check":True,
                          "container_removed":False,"kernel_enforcement":False}},
                {"lease":"own","owner":"own","state":"released","cid":OWN,"at_utc":2404,"proof":PROOF}]
        incident={"result":"fail_closed","action":"teardown","reason":"wall_limit",
                  "worker":"foreign","cid":FOREIGN,"durable_start":0,"at_utc":2401,"lease_state":"bound"}
        return row,events,incident

    def test_exact_foreign_wall_limit_only_proposes_retry(self):
        row,events,incident=self.fixture()
        result=c.correlate(row,events,[incident])
        self.assertEqual(result["own_cid"],OWN)
        self.assertEqual(result["own_close_lag_seconds"],3)
        self.assertFalse(result["historical_marker_observed_directly"])
        self.assertFalse(result["launch_authorized"])

    def test_own_failure_or_ambiguous_incident_refused(self):
        row,events,incident=self.fixture()
        self.assertIsNone(c.correlate(row,events,[incident,dict(incident,cid=OWN,worker="own")]))
        self.assertIsNone(c.correlate(row,events,[incident,incident]))
        self.assertIsNone(c.correlate(row,events,[dict(incident,reason="identity_lost")]))
        self.assertIsNone(c.correlate(row,events,[dict(incident,at_utc=2390)]))
        self.assertIsNone(c.correlate(row,events,[dict(incident,durable_start=1)]))
        row["result"]["returncode"]=1
        self.assertIsNone(c.correlate(row,events,[incident]))

    def test_unproven_foreign_or_own_close_refused(self):
        row,events,incident=self.fixture()
        events[2]["proof"]["fresh_absence_check"]=False
        self.assertIsNone(c.correlate(row,events,[incident]))
        events[2]["proof"]["fresh_absence_check"]=True
        events[3]["owner"]="foreign"
        self.assertIsNone(c.correlate(row,events,[incident]))

    def test_reviewed_retry_requires_exact_incident_and_preserves_original(self):
        from pathlib import Path
        import json
        import tempfile
        from unittest.mock import patch
        from benchmarks.expanded.p1_full464_controller import sha256
        from benchmarks.test_p0_physical_evidence import case, IMAGE, COMMIT
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            failed=case()
            failed["guard"]["status"]="fail_closed"
            failed["result"].update(status="failed", error="watchdog_failed",
                guard_error="watchdog_failed", score=None, exit_code=None, returncode=None)
            good=case()
            good["guard"]["teardown"]["cid"]="1"*64
            def write_batch(name,row):
                b=root/name; folder=b/row["case_id"]; folder.mkdir(parents=True)
                (folder/"case.json").write_text(json.dumps(row))
                (b/"results.jsonl").write_text(json.dumps(row)+"\n")
                ids=[row["case_id"]]
                (b/"prepared_manifest.json").write_text(json.dumps({
                    "candidate_image":IMAGE,"candidate_source_commit":COMMIT,"explicit_case_list":ids}))
                (b/"summary.json").write_text(json.dumps({"spawned":True,
                    "prepared_manifest_sha256":sha256(b/"prepared_manifest.json"),
                    "cases_completed":ids,"cases_selected":ids}))
                return b
            first=write_batch("first",failed)
            retry=write_batch("retry",good)
            proof={"alias":"R001","batch":str(first),
                "case_sha256":sha256(first/failed["case_id"]/"case.json"),
                "input_sha256":failed["input_sha256"],"own_cid":"f"*64,
                "historical_marker_observed_directly":False,"launch_authorized":False}
            doc={"proposals":[proof],"schema":c.SCHEMA}
            incident=root/"incident.json";incident.write_text(json.dumps(doc))
            rows=[{"id":"R001","input_sha256":failed["input_sha256"],
                   "results":{"ivanka":failed["result"]}}]
            kwargs=dict(incident=incident,incident_sha=sha256(incident),snapshot=root,
                lease_sha="2"*64,watchdog_sha="3"*64,reviewer="operator",
                retries=[(retry,sha256(retry/"results.jsonl"))],
                scorer=lambda _:(21,"e"*64))
            with patch.object(c,"proposals",return_value=doc) as reproduce:
                rec,audit=c.recover_reviewed(rows,[first],IMAGE,COMMIT,**kwargs)
                self.assertEqual(rec[0]["results"]["ivanka"],good["result"])
                self.assertEqual(rows[0]["results"]["ivanka"],failed["result"])
                self.assertFalse(audit[0]["historical_marker_observed_directly"])
                self.assertEqual(audit[0]["reviewer"],"operator")
                reproduce.assert_called_once()
                for changes in ({"reviewer":""},{"incident_sha":"0"*64},
                                {"retries":kwargs["retries"]*2},
                                {"retries":[(retry,"0"*64)]}):
                    with self.assertRaises(ValueError):
                        c.recover_reviewed(rows,[first],IMAGE,COMMIT,**{**kwargs,**changes})
                with self.assertRaises(ValueError):
                    c.recover_reviewed(rows,[],IMAGE,COMMIT,**kwargs)
            with patch.object(c,"proposals",return_value={"proposals":[]}):
                with self.assertRaisesRegex(ValueError,"reproduction differs"):
                    c.recover_reviewed(rows,[first],IMAGE,COMMIT,**kwargs)
