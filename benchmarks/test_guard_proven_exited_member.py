"""Adversarial tests for exact non-anchor exit evidence and missing RSS."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import proc, tree, startup, watch
from fail_closed_guard.errors import GuardExceeded

CID = "a"*64
PROOF = {"cid":CID,"container_removed":True,"fresh_absence_check":True}


def record(pid, **changes):
    value = {"pid":pid,"ppid":1 if pid==100 else 100,"pgid":100,
             "starttime":pid+10,"pid_ns":55,"state":"S","rss":1024,
             "cmdline_sha":"b"*64,"cgroup":"0::/unit",
             "structural_unavailable":False,"exit_proven":False}
    value.update(changes)
    return value


class ExitedMemberTests(unittest.TestCase):
    def test_same_snapshot_exact_exited_child_and_measured_anchor(self):
        table = {100:record(100),101:record(101,rss=None,state="Z",exit_proven=True)}
        self.assertEqual(tree.rss_bytes(table,{100,101},anchor_pid=100),1024)
        for changes in (
                {"exit_proven":False},{"state":"R"},{"pid":102},
                {"starttime":None},{"pid_ns":None},{"ppid":None},
                {"structural_unavailable":True},{"stat_second_error":"identity_changed"},
                {"status_error":"PermissionError"}):
            with self.subTest(changes=changes):
                bad = dict(table)
                bad[101] = {**bad[101],**changes}
                with self.assertRaises(GuardExceeded) as caught:
                    tree.rss_bytes(bad,{100,101},anchor_pid=100)
                self.assertEqual(caught.exception.reason,"measurement_unavailable")
                self.assertEqual(caught.exception.measurement_detail["pid"],101)
        with self.assertRaises(GuardExceeded):
            tree.rss_bytes(table,{100,101})
        with self.assertRaises(GuardExceeded):
            tree.rss_bytes(table,{100,101,102},anchor_pid=100)

    def test_exited_anchor_is_not_a_zero_measurement(self):
        for rss in (None,0):
            table = {100:record(100,rss=rss,state="Z",exit_proven=True),
                     101:record(101)}
            with self.assertRaises(GuardExceeded) as caught:
                tree.rss_bytes(table,{100,101},anchor_pid=100)
            self.assertEqual(caught.exception.measurement_detail["scope"],"anchor")

    def test_real_readable_values_still_summed(self):
        table = {100:record(100,rss=100),101:record(101,rss=200)}
        self.assertEqual(tree.rss_bytes(table,{100,101},anchor_pid=100),300)
        for value in (-1,False,2.5):
            table[101]["rss"]=value
            with self.assertRaises(GuardExceeded):
                tree.rss_bytes(table,{100,101},anchor_pid=100)

    def test_proc_second_stat_proves_only_exact_same_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry=Path(tmp)/"101"
            (entry/"ns").mkdir(parents=True)
            (entry/"ns/pid").touch()
            (entry/"cmdline").write_bytes(b"worker")
            (entry/"status").write_text("State:\tZ (zombie)\n")
            (entry/"cgroup").write_text("0::/unit\n")
            first=("R",100,100,111)
            for second,expected in ((("Z",100,100,111),True),
                                    (("X",100,100,111),True),
                                    (("R",100,100,111),False),
                                    (("Z",100,100,112),False),
                                    (FileNotFoundError(),False)):
                with self.subTest(second=second), patch.object(proc,"_stat",side_effect=[first,second,second,second,second]):
                    r=proc._record(entry)
                    self.assertEqual(r["exit_proven"],expected)
                    self.assertIsNone(r["rss"])
                    if second == ("Z",100,100,112):
                        self.assertTrue(r["structural_unavailable"])
                        self.assertEqual(r["stat_second_error"],"identity_changed")
            (entry/"status").write_text("VmRSS: 123 kB\n")
            with patch.object(proc,"_stat",return_value=first) as stat:
                r=proc._record(entry)
                self.assertEqual(stat.call_count,1)
                self.assertEqual(r["rss"],123*1024)
                self.assertFalse(r["exit_proven"])

    def test_live_missing_rss_reread_requires_exact_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry=Path(tmp)/"101"
            (entry/"ns").mkdir(parents=True)
            (entry/"ns/pid").touch()
            (entry/"cmdline").write_bytes(b"worker")
            (entry/"cgroup").write_text("0::/unit\n")
            live=("R",100,100,111)
            exited=("Z",100,100,111)
            cases=[
                (4096,live,4096,False,False),
                (0,live,0,False,False),
                (None,live,None,False,False),
                (None,exited,None,True,False),
                (4096,("R",100,100,112),None,False,True),
                (4096,FileNotFoundError(),None,False,False),
                (PermissionError(),live,None,False,False),
            ]
            for rss,final,want,exit_proven,structural in cases:
                with self.subTest(rss=rss,final=final), \
                     patch.object(proc,"_stat",side_effect=[live,live,final,final,final]), \
                     patch.object(proc,"_rss",side_effect=[None,rss,rss,rss]) as probe:
                    r=proc._record(entry)
                    self.assertEqual(probe.call_count,4 if rss is None and final==live else 2)
                    self.assertEqual(r["rss"],want)
                    self.assertEqual(r["exit_proven"],exit_proven)
                    self.assertEqual(r["structural_unavailable"],structural)
                    table={100:record(100),101:r}
                    if want is None and not exit_proven:
                        with self.assertRaises(GuardExceeded):
                            tree.rss_bytes(table,{100,101},anchor_pid=100)
                    else:
                        self.assertEqual(tree.rss_bytes(table,{100,101},anchor_pid=100),
                                         1024+(want or 0))
            from types import SimpleNamespace
            with patch.object(proc,"_stat",side_effect=[live,live,live]), \
                 patch.object(proc,"_rss",side_effect=[None,4096]), \
                 patch.object(proc.os,"stat",side_effect=[
                     SimpleNamespace(st_ino=55),SimpleNamespace(st_ino=56)]):
                r=proc._record(entry)
                self.assertIsNone(r["rss"])
                self.assertTrue(r["structural_unavailable"])
                self.assertEqual(r["stat_second_error"],"identity_changed")
            # An actual status read error is not a transient absent field.
            with patch.object(proc,"_stat",side_effect=[live,live]), \
                 patch.object(proc,"_rss",side_effect=PermissionError()) as probe:
                r=proc._record(entry)
                self.assertEqual(probe.call_count,1)
                self.assertIsNone(r["rss"])
                self.assertFalse(r["exit_proven"])

    def test_bounded_transient_rss_observation_retains_exact_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry=Path(tmp)/"101"
            (entry/"ns").mkdir(parents=True)
            (entry/"ns/pid").touch()
            (entry/"cmdline").write_bytes(b"worker")
            (entry/"cgroup").write_text("0::/unit")
            live=("R",100,100,111)
            for samples, final, want, count in (
                    ([None,None,4096],live,4096,3),
                    ([None,None,None,4096],live,4096,4),
                    ([None,None,None,None],live,None,4),
                    ([None,None,4096],("R",100,100,112),None,3),
                    ([None,None,PermissionError()],live,None,3)):
                with self.subTest(samples=samples,final=final), \
                     patch.object(proc,"_stat",side_effect=[live,live,live,final,final]), \
                     patch.object(proc,"_rss",side_effect=samples) as probe, \
                     patch.object(proc.time,"sleep") as pause:
                    r=proc._record(entry)
                    self.assertEqual(r["rss"],want)
                    self.assertEqual(probe.call_count,count)
                    self.assertLessEqual(pause.call_count,2)
                    if want is None:
                        with self.assertRaises(GuardExceeded):
                            tree.rss_bytes({100:record(100),101:r},{100,101},anchor_pid=100)
                    else:
                        self.assertEqual(tree.rss_bytes({100:record(100),101:r},{100,101},anchor_pid=100),1024+want)

    def test_failed_sample_keeps_member_and_attestation_reasons(self):
        a=record(100)
        bound=startup.bind(CID,100,a)
        bad={100:a,101:record(101,rss=None,state="Z",exit_proven=False)}
        def fail_exit():
            raise GuardExceeded("identity_lost")
        with self.assertRaises(GuardExceeded) as caught:
            watch.watch_bound(bound,limit=10000,wall_seconds=10,running=lambda:True,
                              snapshot=lambda:bad,measure=lambda:None,
                              stop=lambda _:PROOF,attest_exit=fail_exit,strict_proof=True)
        self.assertEqual(caught.exception.reason,"identity_lost")
        gap=caught.exception.guard_result["sample_gap"]
        self.assertEqual(gap["trigger"],"measurement_unavailable")
        self.assertEqual(gap["measurement_detail"]["pid"],101)
        self.assertEqual(gap["unproven_missing_rss"],1)
        self.assertEqual(gap["attestation_error"],"identity_lost")
        self.assertIsNone(caught.exception.guard_result["peak_rss"])
        self.assertEqual(caught.exception.guard_result["teardown"],PROOF)
