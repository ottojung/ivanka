import unittest
from fail_closed_guard import startup, watch
from fail_closed_guard.errors import GuardExceeded

CID = "a"*64
PROOF = {"cid":CID,"container_removed":True,"fresh_absence_check":True}


def record(pid, **changes):
    r={"pid":pid,"ppid":1 if pid==100 else 100,"pgid":100,
       "starttime":pid+10,"pid_ns":55,"state":"R","rss":100,
       "cmdline_sha":"b"*64,"cgroup":"0::/unit",
       "structural_unavailable":False,"exit_proven":False}
    r.update(changes)
    return r


class ResnapshotTests(unittest.TestCase):
    def run_sample(self, samples, *, limit=1000, running=None, clock=None):
        a=record(100)
        bound=startup.bind(CID,100,a)
        calls=[]
        def sample():
            calls.append(1)
            return samples[min(len(calls)-1,len(samples)-1)]
        if running is None:
            def running():
                return len(calls)<len(samples)
        def attest():
            if running():
                raise GuardExceeded("identity_lost")
            return {"cid":CID,"returncode":0,"absence_proof":{"observed_absent":True}}
        args={"clock":clock} if clock is not None else {}
        result=watch.watch_bound(bound,limit=limit,wall_seconds=10,running=running,
            snapshot=sample,measure=lambda:None,stop=lambda _:PROOF,attest_exit=attest,
            strict_proof=True,sleep=lambda _:None,**args)
        return result,calls

    def test_complete_fresh_sample_measured_not_original_gap(self):
        bad={100:record(100),101:record(101,rss=None,status_error="FileNotFoundError")}
        fresh={100:record(100),101:record(101,rss=250)}
        result,calls=self.run_sample([bad,fresh])
        self.assertEqual(len(calls),2)
        self.assertEqual(result["peak_rss"],350)
        self.assertEqual(result["sample_gap"]["complete_resnapshot"],
                         {"attempts":1,"resolved":True,"limit":3,"fresh_members":2,
                          "previous_gap_members":1,"absent_in_fresh":0})

    def test_fresh_complete_roster_after_child_exit(self):
        bad={100:record(100),101:record(101,rss=None)}
        result,_=self.run_sample([bad,{100:record(100)}])
        self.assertEqual(result["peak_rss"],100)
        self.assertEqual(result["sample_gap"]["complete_resnapshot"]["absent_in_fresh"],1)

    def test_reused_member_or_anchor_fails_closed(self):
        bad={100:record(100),101:record(101,rss=None)}
        for fresh in ({100:record(100),101:record(101,starttime=999)},
                      {100:record(100,starttime=999),101:record(101)}):
            with self.assertRaises(GuardExceeded) as e:
                self.run_sample([bad,fresh])
            self.assertEqual(e.exception.reason,"identity_lost")
            self.assertEqual(e.exception.teardown,PROOF)
            self.assertIsNone(e.exception.peak_rss)

    def test_live_member_cannot_escape_fresh_roster(self):
        bad={100:record(100),101:record(101,rss=None,pid_ns=56)}
        fresh={100:record(100),101:record(101,pid_ns=56,ppid=1)}
        with self.assertRaises(GuardExceeded) as e:
            self.run_sample([bad,fresh])
        self.assertEqual(e.exception.reason,"measurement_unavailable")
        self.assertIsNone(e.exception.peak_rss)
        self.assertEqual(e.exception.teardown,PROOF)

    def test_persistent_gap_and_permission_error_do_not_get_a_sample(self):
        bad={100:record(100),101:record(101,rss=None)}
        with self.assertRaises(GuardExceeded) as e:
            self.run_sample([bad]*6,running=lambda:True)
        self.assertEqual(e.exception.guard_result["sample_gap"]["complete_resnapshot"]["attempts"],3)
        self.assertIsNone(e.exception.peak_rss)
        denied={100:record(100),101:record(101,rss=None,status_error="PermissionError")}
        with self.assertRaises(GuardExceeded) as e:
            self.run_sample([denied],running=lambda:True)
        self.assertNotIn("complete_resnapshot",e.exception.guard_result["sample_gap"])

    def test_fresh_limit_breach_still_enforced(self):
        bad={100:record(100),101:record(101,rss=None)}
        fresh={100:record(100),101:record(101,rss=2000)}
        with self.assertRaises(GuardExceeded) as e:
            self.run_sample([bad,fresh],limit=1000)
        self.assertEqual(e.exception.reason,"observed_rss_limit")
        self.assertEqual(e.exception.peak_rss,2100)
        self.assertEqual(e.exception.teardown,PROOF)

    def test_resnapshot_never_extends_deadline(self):
        bad={100:record(100),101:record(101,rss=None)}
        fresh={100:record(100),101:record(101,rss=200)}
        values=iter([0,0,0,11])
        with self.assertRaises(GuardExceeded) as e:
            self.run_sample([bad,fresh],clock=lambda:next(values,11))
        self.assertEqual(e.exception.reason,"wall_limit")
        self.assertIsNone(e.exception.peak_rss)

    def test_reaped_zombie_requires_a_fresh_complete_sample(self):
        bad = {100: record(100), 101: record(
            101, rss=None, state="Z", cmdline_sha=None,
            status_error="FileNotFoundError", stat_second_error="FileNotFoundError")}
        result, calls = self.run_sample([bad, {100: record(100), 102: record(102, rss=250)}])
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["peak_rss"], 350)
        self.assertEqual(result["sample_gap"]["complete_resnapshot"]["absent_in_fresh"], 1)

    def test_reaped_child_pid_reuse_is_still_refused(self):
        bad = {100: record(100), 101: record(
            101, rss=None, state="Z", status_error="FileNotFoundError",
            stat_second_error="FileNotFoundError")}
        fresh = {100: record(100), 101: record(101, starttime=999)}
        with self.assertRaises(GuardExceeded) as exc:
            self.run_sample([bad, fresh])
        self.assertEqual(exc.exception.reason, "identity_lost")
        self.assertEqual(exc.exception.teardown, PROOF)
        self.assertIsNone(exc.exception.peak_rss)

    def test_reaped_child_does_not_bypass_permission_or_structural_errors(self):
        for field, value in (("stat_first_error", "FileNotFoundError"),
                             ("stat_second_error", "PermissionError"),
                             ("stat_second_error", "identity_changed"),
                             ("status_error", "PermissionError"),
                             ("structural_unavailable", True)):
            row = record(101, rss=None, state="Z", status_error="FileNotFoundError",
                         stat_second_error="FileNotFoundError")
            row[field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(GuardExceeded) as exc:
                    self.run_sample([{100: record(100), 101: row}], running=lambda: True)
                self.assertNotIn("complete_resnapshot", exc.exception.guard_result["sample_gap"])

    def test_live_child_disappearing_on_second_stat_can_be_replaced(self):
        bad = {100: record(100), 101: record(
            101, rss=None, status_error="FileNotFoundError",
            stat_second_error="FileNotFoundError")}
        result, _ = self.run_sample([bad, {100: record(100), 102: record(102, rss=100)}])
        self.assertEqual(result["peak_rss"], 200)
        self.assertTrue(result["sample_gap"]["complete_resnapshot"]["resolved"])
