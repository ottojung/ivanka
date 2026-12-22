"""Sampling gap diagnostics must not replace fail-closed safety semantics."""
import unittest
from unittest.mock import patch

from assembler_bench.exploratory_runtime import monitor
from fail_closed_guard import watch, startup
from fail_closed_guard.errors import GuardExceeded


CID = "a"*64
ANCHOR = {"pid":100,"ppid":1,"starttime":1,"pid_ns":10,
          "cmdline_sha":"b"*64,"rss":100,"state":"S"}
PROOF = {"cid":CID,"container_removed":True,"fresh_absence_check":True}


class SampleGapTests(unittest.TestCase):
    def test_live_anchor_and_missing_child_rss_preserves_both_reasons(self):
        bound = startup.bind(CID,100,ANCHOR)
        table = {100:ANCHOR,101:{"pid":101,"ppid":100,"starttime":2,
                                 "pid_ns":10,"rss":None,"state":"R"}}
        def cannot_attest():
            raise GuardExceeded("identity_lost")
        with self.assertRaises(GuardExceeded) as caught:
            watch.watch_bound(bound,limit=1000,wall_seconds=10,running=lambda:True,
                              snapshot=lambda:table,measure=lambda:None,stop=lambda _:PROOF,
                              attest_exit=cannot_attest,strict_proof=True)
        exc=caught.exception
        self.assertEqual(exc.reason,"identity_lost")
        self.assertIsNone(exc.guard_result["peak_rss"])
        gap=exc.guard_result["sample_gap"]
        self.assertEqual(gap["trigger"],"measurement_unavailable")
        self.assertEqual(gap["phase"],"rss")
        self.assertEqual(gap["non_zombie_missing_rss"],1)
        self.assertEqual(gap["attestation_error"],"identity_lost")
        self.assertTrue(gap["anchor"]["observed"]["identity_matches"])
        self.assertEqual(exc.guard_result["teardown"],PROOF)

    def test_natural_exit_retains_gap_without_fabricating_measurement(self):
        bound=startup.bind(CID,100,ANCHOR)
        proof={"cid":CID,"returncode":0,"absence_proof":{"observed_absent":True}}
        result=watch.watch_bound(bound,limit=1000,wall_seconds=10,running=lambda:True,
                                 snapshot=dict,measure=lambda:None,stop=lambda _:PROOF,
                                 attest_exit=lambda:proof,strict_proof=True)
        self.assertIsNone(result["peak_rss"])
        self.assertEqual(result["natural_exit"],proof)
        self.assertEqual(result["sample_gap"]["trigger"],"identity_lost")
        self.assertFalse(result["sample_gap"]["anchor"]["observed"]["present"])


MEMBER = {"pid":101,"ppid":100,"pgid":100,"starttime":2,"pid_ns":10,
          "rss":None,"state":"R","status_error":"FileNotFoundError",
          "stat_second_error":"FileNotFoundError","stat_first_error":None,
          "structural_unavailable":False,"cmdline_sha":"c"*64}
NATURAL = {"cid":CID,"returncode":0,"absence_proof":{"observed_absent":True}}


class WatchPilotResnapshotTests(unittest.TestCase):
    """The PX pilot guard must use the reviewed strict-pilot resnapshot."""

    def run_pilot(self, tables):
        calls=[]
        def snapshot():
            calls.append(1)
            return tables[min(len(calls)-1,len(tables)-1)]
        def attest(*_args, **_kwargs):
            if len(calls) < 2:
                # A vanished member while the container is live is not an
                # exact-CID absence; the H031 records attest identity_lost.
                raise GuardExceeded("identity_lost")
            return NATURAL
        class Proc:
            pid=4242
            def poll(self):
                return None if len(calls) < 2 else 0
        with patch.object(monitor,"_bind_started",
                          return_value=startup.bind(CID,100,ANCHOR)), \
             patch.object(monitor.natural_exit,"wait_and_attest",side_effect=attest):
            return monitor.watch_pilot(
                Proc(),{"wall_seconds":10,"rss_bytes":1000},cidfile="unused",
                env={},interval=0.5,sleep=lambda _:None,snapshot=snapshot,
                stop=lambda _:PROOF)

    def test_transient_member_gap_is_replaced_by_complete_resnapshot(self):
        gap={100:ANCHOR,101:MEMBER}
        result=self.run_pilot([gap,{100:ANCHOR}])
        self.assertEqual(result["peak_rss"],100)
        self.assertEqual(result["sample_gap"]["complete_resnapshot"],
                         {"attempts":1,"resolved":True,"limit":3,
                          "fresh_members":1,"previous_gap_members":1,
                          "absent_in_fresh":1})

    def test_unreadable_member_still_fails_closed(self):
        unreadable=dict(MEMBER,status_error="PermissionError")
        with self.assertRaises(GuardExceeded) as caught:
            self.run_pilot([{100:ANCHOR,101:unreadable}])
        exc=caught.exception
        self.assertEqual(exc.reason,"identity_lost")
        self.assertEqual(exc.teardown,PROOF)
        self.assertNotIn("complete_resnapshot",exc.guard_result["sample_gap"])
