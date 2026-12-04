import copy
import unittest

from benchmarks.expanded import p0_rss_collateral as c
from benchmarks import test_p0_watchdog_collateral as fixture

OWN, FOREIGN = fixture.OWN, fixture.FOREIGN


class RssCollateralTests(unittest.TestCase):
    def fixture(self):
        row, events, incident = fixture.CollateralWatchdogTests().fixture()
        events[1].update(pid=10, fingerprint=[20,30])
        events.append({"event":"stop_retired","lease":"own","owner":"own",
                       "cid":OWN,"at_utc":2403,"proof":events[3]["proof"]})
        incident.update(reason="observed_rss_limit", rss_limit_bytes=4_000_000_000,
                        observations={
            "bound":{"rss":4_000_000_001,"pid":10,
                "sample_diagnostic":{"sample_after_inspect":True,"first_pid":10,"second_pid":10},
                "identity":{"observed":{"identity_matches":True,"present":True,
                                        "pid":10,"starttime":20,"pid_ns":30}}},
            "controller":{"identity":{"observed":{"identity_matches":True,"present":True,"pid":12}}},
            "heartbeat":{"cid":FOREIGN,"pid":12,"age_seconds":.1}})
        return row,events,incident

    def audit_race(self):
        return {"worker":"own","cid":None,"reason":"unsupported_lease",
                "lease_state":"unsupported","action":"none","observations":{},
                "teardown":None,"at_utc":2404.1,"result":"fail_closed"}

    def test_exact_measured_limit_with_or_without_audit_tail(self):
        row,events,incident=self.fixture()
        for observations in ([incident],[incident,self.audit_race()]):
            result=c.correlate(row,events,observations)
            self.assertEqual(result["own_cid"],OWN)
            self.assertFalse(result["historical_marker_observed_directly"])
            self.assertFalse(result["recovery_authorized"])
            self.assertFalse(result["launch_authorized"])
            self.assertEqual(result["foreign_rss_bytes"],4_000_000_001)

    def test_rejects_unknown_own_or_foreign_fault(self):
        row,events,incident=self.fixture()
        race=self.audit_race()
        for change in ({"at_utc":2405},{"cid":OWN},{"action":"teardown"},
                       {"reason":"identity_lost"},{"observations":{"unproven":True}}):
            self.assertIsNone(c.correlate(row,events,[incident,{**race,**change}]))
        self.assertIsNone(c.correlate(row,events,[incident,incident]))
        self.assertIsNone(c.correlate(row,events[:-1],[incident]))
        self.assertIsNone(c.correlate(row,events,[dict(incident,reason="measurement_unavailable")]))

    def test_rejects_unproven_or_below_limit_rss(self):
        row,events,incident=self.fixture()
        for k,v in (("rss",4_000_000_000),("pid",11),("rss",None)):
            other=copy.deepcopy(incident);other["observations"]["bound"][k]=v
            self.assertIsNone(c.correlate(row,events,[other]))
        other=copy.deepcopy(incident)
        other["observations"]["bound"]["sample_diagnostic"]["second_pid"]=11
        self.assertIsNone(c.correlate(row,events,[other]))
        other=copy.deepcopy(incident)
        other["observations"]["bound"]["identity"]["observed"]["starttime"]=21
        self.assertIsNone(c.correlate(row,events,[other]))
        other=copy.deepcopy(incident)
        other["observations"]["heartbeat"]["cid"]=OWN
        self.assertIsNone(c.correlate(row,events,[other]))
        events[2]["proof"]["fresh_absence_check"]=False
        self.assertIsNone(c.correlate(row,events,[incident]))

class ReviewedRssRecoveryTests(unittest.TestCase):
    def test_recovery_does_not_mutate_original_or_reuse_container(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from benchmarks.test_p0_physical_evidence import case, IMAGE, COMMIT
        from benchmarks.expanded.p1_full464_controller import sha256
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            old=case()
            old["guard"]["status"]="fail_closed"
            old["result"].update(status="failed",error="watchdog_failed",
                guard_error="watchdog_failed",score=None,exit_code=None,returncode=None)
            good=case()
            good["guard"]["teardown"]["cid"]="1"*64
            def batch(name,row):
                b=root/name; folder=b/row["case_id"];folder.mkdir(parents=True)
                (folder/"case.json").write_text(json.dumps(row))
                (b/"results.jsonl").write_text(json.dumps(row)+"\n")
                ids=[row["case_id"]]
                (b/"prepared_manifest.json").write_text(json.dumps({
                    "candidate_image":IMAGE,"candidate_source_commit":COMMIT,
                    "explicit_case_list":ids}))
                (b/"summary.json").write_text(json.dumps({"spawned":True,
                    "prepared_manifest_sha256":sha256(b/"prepared_manifest.json"),
                    "cases_completed":ids,"cases_selected":ids}))
                return b
            first,retry=batch("first",old),batch("retry",good)
            proof={"alias":"R001","batch":str(first),"input_sha256":old["input_sha256"],
                   "own_cid":"f"*64,"foreign_cid":"2"*64,"recovery_authorized":False}
            doc={"schema":c.SCHEMA,"proposals":[proof]}
            incident=root/"incident.json";incident.write_text(json.dumps(doc))
            rows=[{"id":"R001","input_sha256":old["input_sha256"],"results":{"ivanka":old["result"]}}]
            kw=dict(incident=incident,incident_sha=sha256(incident),snapshot=root,
                lease_sha="a"*64,watchdog_sha="b"*64,reviewer="operator",
                retries=[(retry,sha256(retry/"results.jsonl"))],scorer=lambda _: (21,"e"*64))
            with patch.object(c,"propose",return_value=doc):
                rec,audit=c.recover_reviewed(rows,[first],IMAGE,COMMIT,**kw)
                self.assertEqual(rec[0]["results"]["ivanka"],good["result"])
                self.assertEqual(rows[0]["results"]["ivanka"],old["result"])
                self.assertTrue(audit[0]["reviewed_recovery_accepted"])
                for change in ({"reviewer":""},{"incident_sha":"0"*64},
                               {"retries":kw["retries"]*2},{"retries":[(retry,"0"*64)]}):
                    with self.assertRaises(ValueError):
                        c.recover_reviewed(rows,[first],IMAGE,COMMIT,**{**kw,**change})
                with self.assertRaises(ValueError):
                    c.recover_reviewed(rec,[first],IMAGE,COMMIT,**kw)
                with self.assertRaises(ValueError):
                    c.recover_reviewed(rows,[],IMAGE,COMMIT,**kw)
                proof["foreign_cid"]="1"*64
                incident.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError,"reused incident container"):
                    c.recover_reviewed(rows,[first],IMAGE,COMMIT,
                                       **{**kw,"incident_sha":sha256(incident)})
            with patch.object(c,"propose",return_value={"proposals":[]}):
                with self.assertRaisesRegex(ValueError,"reproduction differs"):
                    c.recover_reviewed(rows,[first],IMAGE,COMMIT,
                                       **{**kw,"incident_sha":sha256(incident)})
