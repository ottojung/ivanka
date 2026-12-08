"""Advisory pregrant capacity waits cannot authorize or reissue an arm."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from scripts import core_parallel_campaign as c


class PregrantTests(unittest.TestCase):
    def test_immediate_wait_and_deadline(self):
        self.assertIsNone(c.wait_pregrant_capacity(Path("/unused"),0,hint=lambda r:True))
        self.assertEqual(c.wait_pregrant_capacity(Path("/unused"),0,hint=lambda r:False),
                         "pregrant_capacity_deferred")
        now=[0.]
        def sleep(sec):now[0]+=sec
        self.assertIsNone(c.wait_pregrant_capacity(Path("/unused"),4,
                         hint=lambda r:now[0]>=2,sleep=sleep,monotonic=lambda:now[0]))
        self.assertEqual(now[0],2)
        now[0]=0
        self.assertEqual(c.wait_pregrant_capacity(Path("/unused"),2,
                         hint=lambda r:now[0]>=2,sleep=sleep,monotonic=lambda:now[0]),
                         "pregrant_capacity_deferred")
        now[0]=0
        self.assertEqual(c.wait_pregrant_capacity(Path("/unused"),4,
                         hint=lambda r:False,drain=lambda:now[0]>=1,
                         sleep=sleep,monotonic=lambda:now[0]),"not_launched_after_local_drain")

    def test_busy_registered_check_never_issues_or_spawns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=SimpleNamespace(out=root,owner="owner",runner=root/"runner",runner_sha256="a",
                receipt=root/"receipt",receipt_sha256="b",python="python",image="c",commit="d",
                priority=1,lease_root=root,calibration_rival="haploflow",calibration_plan=root/"plan",
                calibration_plan_sha256="e",armed=True,register_calibration_version=True,
                pregrant_wait_seconds=0)
            pins={a.runner:"a",a.receipt:"b",a.calibration_plan:"e"}
            with patch.object(c,"sha",side_effect=lambda p:pins[p]), \
                    patch.object(c.runner,"parallel_slot_path",return_value=root/"grant.json"), \
                    patch.object(c.subprocess,"run",return_value=Mock(returncode=0)) as run, \
                    patch.object(c,"check_manifest",return_value={}), \
                    patch.object(c,"wait_pregrant_capacity",return_value="pregrant_capacity_deferred"), \
                    patch.object(c,"issue_grant") as issue:
                result=c.run_one(a,"case",{})
            self.assertEqual(result["status"],"pregrant_capacity_deferred")
            issue.assert_not_called()
            self.assertEqual(run.call_count,1)
            self.assertIn("--check",run.call_args.args[0])
            self.assertFalse((root/"case"/"request.json").exists())
            self.assertFalse((root/"case"/"result").exists())

    def test_deferred_campaign_preserves_suffix(self):
        launched=[]
        def worker(case):
            launched.append(case)
            return {"case":case,"status":"pregrant_capacity_deferred","returncode":2}
        rows=list(c.run_many(["a","b","c"],1,worker))
        self.assertEqual(launched,["a"])
        self.assertEqual([r["status"] for r in rows],["pregrant_capacity_deferred",
            "not_launched_after_pregrant_deferral","not_launched_after_pregrant_deferral"])
