import unittest
import hashlib
from pathlib import Path
import tempfile
from unittest.mock import Mock, patch
from scripts import p1_passive_rss as s
from benchmarks.fail_closed_guard.errors import GuardExceeded


class PassiveRSS(unittest.TestCase):
    def test_program_attribution_rejects_observable_exec_transition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); p=root/"5"; (p/"ns").mkdir(parents=True)
            (p/"ns/pid").touch()
            (p/"cmdline").write_bytes(b"python\x00")
            (p/"exe").symlink_to("/usr/bin/python")
            row={"starttime":42,"pid_ns":(p/"ns/pid").stat().st_ino,
                 "cmdline_sha":hashlib.sha256(b"python\x00").hexdigest()}
            with patch.object(s.proc,"_stat",return_value=("R",1,1,42)):
                self.assertEqual(s.program(5,row,root),"python")
                with patch.object(s.os,"readlink",side_effect=["/usr/bin/python","/usr/bin/ivanka"]):
                    self.assertEqual(s.program(5,row,root),s.UNKNOWN)
                (p/"cmdline").write_bytes(b"ivanka\x00")
                self.assertEqual(s.program(5,row,root),s.UNKNOWN)

    def test_attribution_uses_same_sum_and_unknown_is_explicit(self):
        table={
            1:{"pid":1,"ppid":0,"pid_ns":7,"starttime":100,"state":"S","rss":100},
            2:{"pid":2,"ppid":1,"pid_ns":7,"starttime":101,"state":"R","rss":200},
            3:{"pid":3,"ppid":1,"pid_ns":8,"starttime":102,"state":"R","rss":300},
            4:{"pid":4,"ppid":0,"pid_ns":9,"starttime":103,"state":"R","rss":900},
        }
        bound={"pid":1,"fingerprint":[100,7]}
        row=s.attribute(table,bound,executable=lambda pid,r: "unknown" if pid==3 else "python")
        self.assertEqual(row["tree_rss_bytes"],600)
        self.assertEqual(row["rss_by_executable_bytes"],{"python":300,"unknown":300})
        table[2]["rss"]=None
        with self.assertRaises(GuardExceeded):
            s.attribute(table,bound)

    def test_exact_cid_rechecked_and_controller_identity_bound(self):
        cid="a"*64
        c={"lease_owner":"owner","controller":{"pid":9,"fingerprint":[99,8],"cmdline_sha":"h"}}
        event={"schema":s.lease.SCHEMA,"lease":"id","state":"active","mode":"pilot",
               "cid":cid,"pid":1,"fingerprint":[100,7],"owner":"owner"}
        table={1:{"pid":1,"ppid":0,"pid_ns":7,"starttime":100,"state":"S","rss":100},
               9:{"pid":9,"ppid":0,"pid_ns":8,"starttime":99,"cmdline_sha":"h","rss":100}}
        args=dict(owners=lambda root:{"id":c},events=lambda root:[event],
                  snapshot=lambda:table,executable=lambda p,r:"python")
        inspect=Mock(side_effect=[1,1])
        rows=s.collect(None,None,inspect=inspect,**args)
        self.assertEqual(len(rows),1)
        self.assertFalse(rows[0]["qualification_claim"])
        self.assertEqual(rows[0]["cid"],cid)
        self.assertEqual(inspect.call_count,2)
        self.assertEqual(s.collect(None,None,inspect=Mock(side_effect=[1,None]),**args),[])
        table[9]["starttime"]=1000
        self.assertEqual(s.collect(None,None,inspect=Mock(return_value=1),**args),[])
