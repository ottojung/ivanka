"""A verified per-arm limit teardown must not poison unrelated workers."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import watchdog
from fail_closed_guard.errors import GuardExceeded


CID = "a"*64
BOUND = {"state":"bound","cid":CID,"durable_start":0}
PROOF = {"cid":CID,"container_removed":True,"fresh_absence_check":True,
         "method":"exact_cid_inspect","absence_proof":{"observed_absent":True}}
ACTION = {"action":"teardown","cid":CID,"teardown":PROOF}


class ContainedLimitTests(unittest.TestCase):
    def test_only_fresh_exact_limit_teardown_is_contained(self):
        for reason in ("wall_limit","observed_rss_limit"):
            self.assertTrue(watchdog.contained_limit(reason,BOUND,ACTION,True))
        for reason in ("identity_lost","measurement_unavailable","heartbeat_stale"):
            self.assertFalse(watchdog.contained_limit(reason,BOUND,ACTION,True))
        self.assertFalse(watchdog.contained_limit("wall_limit",BOUND,ACTION,False))
        for proof in (None,dict(PROOF,cid="b"*64),dict(PROOF,fresh_absence_check=False),
                      dict(PROOF,method="list"),dict(PROOF,absence_proof={})):
            self.assertFalse(watchdog.contained_limit("wall_limit",BOUND,
                                                     dict(ACTION,teardown=proof),True))
        for kind in ("none","teardown_failed","release_raced"):
            self.assertFalse(watchdog.contained_limit("wall_limit",BOUND,
                                                     dict(ACTION,action=kind),True))

    def observe_expired(self, root, action):
        def stop_owned(root, worker, cid, env, *, stop=None,before_teardown=None):
            before_teardown()
            return action
        with patch.object(watchdog,"pin_env",return_value={}), \
             patch.object(watchdog,"verify_namespace",return_value=True), \
             patch.object(watchdog,"bound_from_lease",return_value=BOUND), \
             patch.object(watchdog,"teardown_if_owned",side_effect=stop_owned), \
             patch.object(watchdog.heartbeat,"withdraw") as withdraw, \
             patch.object(watchdog.heartbeat,"advertise") as advertise:
            with self.assertRaises(GuardExceeded) as caught:
                watchdog.check_once(root,"worker",storage_conf="fixture",
                                    graphroot="fixture",wall_clock=lambda:2500)
            self.assertEqual(caught.exception.reason,"wall_limit")
            advertise.assert_not_called()
            return withdraw.call_count,caught.exception

    def test_real_decision_still_failed_but_readiness_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            count,exc=self.observe_expired(root,ACTION)
            self.assertEqual(count,0)
            self.assertTrue(exc.watchdog_result["contained_limit"])
            events=watchdog.read_evidence(root)
            self.assertEqual(len(events),2)
            self.assertIsNone(events[0]["teardown"])
            self.assertEqual(events[1]["teardown"],PROOF)
            self.assertEqual(events[1]["result"],"fail_closed")
            self.assertTrue(events[1]["observations"]["contained_limit"])

    def test_unverified_teardown_withdraws_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            count,exc=self.observe_expired(Path(tmp),dict(ACTION,teardown=None))
            self.assertEqual(count,1)
            self.assertFalse(exc.watchdog_result["contained_limit"])
