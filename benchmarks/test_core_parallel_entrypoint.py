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
        self.assertEqual(proof["digests"]["fail_closed_guard/resource_pool.py"],
                         runner.PARALLEL_GUARD_DIGESTS["fail_closed_guard/resource_pool.py"])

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

    def test_prelaunch_refusal_not_a_started_attempt(self):
        row = {"guard": {"status": "fail_closed"},
               "result": {"argv": [], "error": "parallel_capacity_unavailable"}}
        self.assertTrue(runner.is_parallel_prelaunch_refusal(row))
        row["result"]["argv"] = ["podman", "run"]
        self.assertFalse(runner.is_parallel_prelaunch_refusal(row))
        row["result"]["argv"] = []
        row["result"]["exit_code"] = 125
        self.assertFalse(runner.is_parallel_prelaunch_refusal(row))
