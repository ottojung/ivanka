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
