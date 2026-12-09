"""Verify core entrypoint resource binding without spawning a container."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from benchmarks.fail_closed_guard import resource_pool
from benchmarks.fail_closed_guard.resource_budget import Budget, GIB


class CoreParallelEntrypointTests(unittest.TestCase):
    def test_source_pins_bind_concurrent_guard_and_profiles(self):
        proof = runner.verify_guard_source_pins(parallel=True)
        self.assertEqual(proof["head"], runner.PARALLEL_GUARD_HEAD)
        self.assertEqual(proof["parallel_spawn_amendment"],
                         runner.GUARD_PARALLEL_SPAWN_AMENDMENT)
        self.assertEqual(proof["diagnostic_amendment"], runner.GUARD_DIAGNOSTIC_AMENDMENT)
        self.assertEqual(proof["rss_reread_amendment"], runner.GUARD_RSS_REREAD_AMENDMENT)
        self.assertEqual(proof["bounded_rss_reread_amendment"], runner.GUARD_BOUNDED_RSS_REREAD_AMENDMENT)
        self.assertEqual(proof["acquisition_frontier_amendment"], runner.GUARD_ACQUISITION_FRONTIER_AMENDMENT)
        self.assertEqual(proof["copy_release_amendment"], runner.GUARD_COPY_RELEASE_AMENDMENT)
        self.assertEqual(proof["lease_reconcile_amendment"], runner.GUARD_LEASE_RECONCILE_AMENDMENT)
        for name in ("watchdog", "watchdog_contract", "lease", "watchdog_frontier"):
            self.assertEqual(proof["digests"][name], runner.REVIEWED_GUARD_DIGESTS[name][1])
        self.assertEqual(proof["digests"]["proc"], runner.REVIEWED_GUARD_DIGESTS["proc"][1])
        self.assertFalse(proof["deployed"])
        for name in ("resource_pool.py", "parallel_spawn_permit.py",
                     "parallel_p1_reservation.py", "parallel_recovery.py"):
            relative = "fail_closed_guard/" + name
            self.assertEqual(proof["digests"][relative],
                             runner.PARALLEL_GUARD_DIGESTS[relative])

    def test_exact_profile_and_slot_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            resource_pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4_000_000_000))
            args = argparse.Namespace(lease_root=root, parallel_priority=1)
            contract = runner.parallel_contract(args)
            self.assertEqual(contract["profile"]["threads"], 10)
            self.assertFalse(contract["profile"]["background"])
            manifest = {"candidate_source_commit": "a"*40, "candidate_image": "b"*64,
                        "owner": "core-test", "paths": {"evidence_root": str(root/"result")},
                        "parallel_contract": contract}
            request = runner.core_request(contract, manifest, "opaque-case")
            self.assertEqual(request.priority, 1)
            self.assertEqual(request.profile.threads, 10)
            other = dict(manifest, owner="other")
            self.assertEqual(request.key, runner.core_request(contract, other, "opaque-case").key)
            self.assertNotEqual(request.key, runner.core_request(contract, other, "another-case").key)
            bindings = runner.slot_bindings(manifest, "c"*64)
            record = dict(schema="ivanka.p1.operator-slot.v1", slot="test-slot",
                          expires_utc=9999999999, **bindings)
            auth = root/"slot.json"
            auth.write_text(json.dumps(record))
            self.assertEqual(runner.verify_operator_slot("test-slot", path=auth, **bindings), record)
            wrong = dict(bindings, parallel_contract=dict(contract, priority=2))
            with self.assertRaisesRegex(ValueError, "parallel resource contract"):
                runner.verify_operator_slot("test-slot", path=auth, **wrong)
            del record["parallel_contract"]
            auth.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "parallel resource contract"):
                runner.verify_operator_slot("test-slot", path=auth, **bindings)
            self.assertIsNone(runner.parallel_contract(argparse.Namespace(lease_root=root)))
            with self.assertRaises(ValueError):
                runner.parallel_contract(argparse.Namespace(lease_root=root, parallel_priority=3))

    def test_parallel_operator_grants_are_independent_and_path_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = runner.parallel_slot_path("slot-a", auth_root=root)
            b = runner.parallel_slot_path("slot-b", auth_root=root)
            self.assertNotEqual(a, b)
            self.assertEqual(a.parent, b.parent)
            self.assertEqual(runner.parallel_slot_path("../outside", auth_root=root).parent,
                             root/"parallel-grants")
            (root/"parallel-grants").symlink_to(root/"missing")
            with self.assertRaisesRegex(ValueError, "symlink"):
                runner.parallel_slot_path("slot-a", auth_root=root)

    def test_same_owner_parallel_stop_retires_only_exact_bound_lease(self):
        from benchmarks.fail_closed_guard import lease, stop
        from benchmarks.fail_closed_guard.errors import GuardExceeded
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            owner, cid = "same-owner", "a"*64
            lease.acquire(root, "one", "pilot", owner=owner, cid=cid)
            lease.acquire(root, "two", "pilot", owner=owner, cidfile=root/"two.cid")
            one = root/"STOP.one"
            two = root/"STOP.two"
            stop.ensure_armed(one, owner)
            stop.ensure_armed(two, owner)
            proof = {"cid": cid, "container_removed": True,
                     "fresh_absence_check": True}
            with self.assertRaisesRegex(GuardExceeded, "stop_owner_ambiguous"):
                stop.retire_stop(one, proof, owner=owner, lease_root=root, cid=cid)
            with self.assertRaisesRegex(GuardExceeded, "stop_owner_unauthorized"):
                stop.retire_stop(one, proof, owner=owner, lease_root=root, cid=cid,
                                 lease_id="two")
            self.assertTrue(one.exists())
            stop.retire_stop(one, proof, owner=owner, lease_root=root, cid=cid,
                             lease_id="one")
            state = lease.latest(lease.events(root))
            self.assertEqual(state["one"]["state"], "released")
            self.assertEqual(state["two"]["state"], "active")
            self.assertFalse(one.exists())
            self.assertTrue(two.exists())

    def test_prelaunch_refusal_not_a_started_attempt(self):
        row = {"guard": {"status": "fail_closed"},
               "result": {"argv": [], "error": "parallel_capacity_unavailable"}}
        self.assertTrue(runner.is_parallel_prelaunch_refusal(row))
        row["result"]["argv"] = ["podman", "run"]
        self.assertFalse(runner.is_parallel_prelaunch_refusal(row))
        row["result"]["argv"] = []
        row["result"]["exit_code"] = 125
        self.assertFalse(runner.is_parallel_prelaunch_refusal(row))

    def test_spawn_authority_refusal_is_a_prelaunch_refusal(self):
        row = {"guard": {"status": "fail_closed", "teardown": None},
               "result": {"argv": [], "error": "parallel_spawn_authority_unavailable",
                          "exit_code": None, "guard_result": None,
                          "guard_teardown_error": None}}
        self.assertTrue(runner.is_parallel_prelaunch_refusal(row))
        row["result"]["argv"] = ["podman", "run"]
        self.assertFalse(runner.is_parallel_prelaunch_refusal(row))
