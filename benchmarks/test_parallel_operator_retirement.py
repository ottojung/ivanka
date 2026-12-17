"""Operator-authorized retirement only after complete independent absence proof."""
import json
import tempfile
import time
import unittest
from dataclasses import asdict
from pathlib import Path

from fail_closed_guard import (heartbeat, lease, parallel_p1_reservation,
                               parallel_spawn_permit as permit, resource_pool)
from fail_closed_guard import parallel_operator_retirement as operator
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget, Request

from benchmarks.kernel_accounting.profile import ResourceProfile

GRAPHROOT = "/fixture/store"
CAPABILITY = "d"*64


class OperatorRetirementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(
            self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        self.owner = "direction-candidate-complex_mixture-s001"
        self.ident = "p1-"+self.owner+"-"+"4f"*12
        self.token = "a"*32
        self.controller = dict(pid=101, fingerprint=[200, 300],
                               cmdline_sha="c"*64)
        self.table = {}
        self.request = Request("core:"+self.ident, 1,
                               ResourceProfile(10, 4*GIB, False))
        self.claim = self.make_claim()
        self.kw = dict(
            ident=self.ident, claim_sha=operator.digest(self.claim),
            storage_sha=operator.digest(self.conf), graphroot=GRAPHROOT,
            authorization="board: operator authorized exact retirement",
            snapshot=lambda: self.table,
            probe=lambda pid: pid not in self.table,
            namespace=lambda env, graphroot: graphroot,
            list_containers=lambda env: [], references=lambda needles: [],
            capability=lambda root, sha, graphroot, *, snapshot,
            controller_pid_ns: CAPABILITY,
            wall=lambda: 2000, env={"CONTAINERS_CONF": "/foreign"})

    def make_claim(self):
        path = resource_pool._path(self.root, self.request.key)
        claim = dict(
            schema=resource_pool.SCHEMA, budget_sha256=self.budget,
            request=asdict(self.request), token=self.token,
            lease_id=self.ident, lease_owner=self.owner,
            controller=self.controller)
        claim["spawn_permit"] = permit.prepare(
            self.root, self.ident, self.token,
            p1_stop_token=self.ident.rsplit("-", 1)[-1])
        names = parallel_p1_reservation.paths(self.root, claim)
        self.stop = names["stop"]
        self.stop.write_text(self.owner+"\n")
        names["pinned"].parent.mkdir(mode=0o700, exist_ok=True)
        self.marker = names["pinned"]
        self.marker.write_text(json.dumps(dict(
            schema=parallel_p1_reservation.SCHEMA, lease=self.ident,
            owner=self.owner, claim_token=self.token, at_utc=900),
            sort_keys=True)+"\n")
        self.cidfile = names["cidfile"]
        resource_pool._create(path, claim)
        heartbeat._write(heartbeat.path(self.root, self.ident), dict(
            schema=heartbeat.SCHEMA, lease=self.ident, cid=None,
            at_utc=1000, at_monotonic=900, **self.controller))
        lease.acquire(self.root, self.ident, "pilot", owner=self.owner,
                      cidfile=self.cidfile)
        permit.authorize(self.root, claim, operator.digest(path))
        return path

    def refuse(self, **kw):
        before = self.claim.read_bytes()
        with self.assertRaises(GuardExceeded):
            operator.retire_authorized(self.root, **(self.kw | kw))
        self.assertEqual(self.claim.read_bytes(), before)
        base = self.root/"state/parallel-operator-retirement"
        self.assertFalse(base.exists() and any(base.iterdir()))
        self.assertTrue(self.stop.exists())
        self.assertNotIn("reconciled", json.dumps(lease.events(self.root)))

    def test_retires_exact_claim_and_archives_stop(self):
        archive = operator.retire_authorized(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.stop.exists())
        # The reservation contract keeps its CID marker as a tombstone.
        self.assertTrue(self.marker.exists())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["schema"], operator.SCHEMA)
        self.assertEqual(record["claim_sha256"], self.kw["claim_sha"])
        self.assertIn("board: operator authorized",
                      record["proof"]["authorization"])
        self.assertIs(record["proof"]["historical_spawn_not_provable"], True)
        self.assertIs(record["proof"]["kernel_enforcement"], False)
        closed = lease.latest(lease.events(self.root)).get(self.ident)
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["reason"], operator.REASON)
        self.assertIsNone(closed["cid"])
        self.assertEqual(closed["proof"], record["proof"])
        self.assertEqual(closed["archive"], archive.name)
        self.assertEqual(closed["archive_sha256"],
                         operator.digest(archive/"retirement.json"))

    def test_already_retired_is_idempotent(self):
        archive = operator.retire_authorized(self.root, **self.kw)
        again = operator.retire_authorized(self.root, **self.kw)
        self.assertIs(again["already_retired"], True)
        self.assertEqual(Path(again["archive"]), archive)

    def test_interrupted_apply_is_retryable(self):
        from unittest.mock import patch
        real = operator.os.rename
        state = {"calls": 0}

        def failing(source, target):
            state["calls"] += 1
            if state["calls"] == 1:
                raise OSError("simulated crash before the STOP rename")
            return real(source, target)

        with patch.object(operator.os, "rename", side_effect=failing):
            with self.assertRaises(OSError):
                operator.retire_authorized(self.root, **self.kw)
        self.assertTrue(self.claim.exists())
        self.assertTrue(self.stop.exists())
        self.assertEqual(
            lease.latest(lease.events(self.root))[self.ident]["state"],
            "reconciled")
        first = list((self.root/"state/parallel-operator-retirement").iterdir())
        self.assertEqual(len(first), 1)
        before = operator.digest(first[0]/"retirement.json")
        archive = operator.retire_authorized(self.root, **self.kw)
        self.assertEqual(archive, first[0])
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.stop.exists())
        # The archive record is immutable across the retry.
        self.assertEqual(operator.digest(archive/"retirement.json"), before)

    def test_inspect_returns_proof_without_mutation(self):
        record = operator.retire_authorized(self.root, apply=False, **self.kw)
        self.assertIs(record["applied"], False)
        self.assertEqual(record["proof"]["method"], operator.PROOF_METHOD)
        self.assertIs(record["proof"]["historical_spawn_not_provable"], True)
        self.assertTrue(self.claim.exists())
        self.assertTrue(self.stop.exists())
        self.assertNotIn("reconciled", json.dumps(lease.events(self.root)))
        self.assertFalse((self.root/"state/parallel-operator-retirement").exists())

    def test_empty_authorization_refuses(self):
        self.refuse(authorization="   ")

    def test_live_controller_refuses(self):
        self.table[101] = dict(starttime=200, pid_ns=300)
        self.refuse()

    def test_controller_identity_present_elsewhere_refuses(self):
        self.table[999] = dict(starttime=200, pid_ns=300)
        self.refuse()

    def test_reused_controller_pid_number_still_retires(self):
        self.table[101] = dict(starttime=999, pid_ns=999)
        archive = operator.retire_authorized(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertIs(record["proof"]["controller_absent"], True)

    def test_nonempty_container_store_refuses(self):
        self.refuse(list_containers=lambda env: ["live"])

    def test_process_reference_refuses(self):
        self.refuse(references=lambda needles: [4242])

    def test_fresh_heartbeat_refuses(self):
        heartbeat._write(heartbeat.path(self.root, self.ident), dict(
            schema=heartbeat.SCHEMA, lease=self.ident, cid=None,
            at_utc=1990, at_monotonic=900, **self.controller))
        self.refuse()

    def test_present_cidfile_refuses(self):
        self.cidfile.write_text("f"*64)
        self.refuse()

    def test_claim_digest_drift_refuses(self):
        self.refuse(claim_sha="0"*64)

    def test_global_stop_refuses(self):
        (self.root/"STOP").write_text("someone\n")
        self.refuse()

    def test_owner_stop_missing_refuses(self):
        self.stop.unlink()
        before = self.claim.read_bytes()
        with self.assertRaises(GuardExceeded):
            operator.retire_authorized(self.root, **self.kw)
        self.assertEqual(self.claim.read_bytes(), before)
        self.assertNotIn("reconciled", json.dumps(lease.events(self.root)))

    def test_capability_failure_refuses(self):
        def refused(root, sha, graphroot, *, snapshot, controller_pid_ns):
            raise GuardExceeded("parallel_spawn_authority_unavailable")
        self.refuse(capability=refused)

    def test_absent_spawn_permit_refuses(self):
        marker, _ = permit.check(self.root, json.loads(self.claim.read_bytes()))
        marker.unlink()
        self.refuse()

    def test_permit_binding_mismatch_refuses(self):
        marker, _ = permit.check(self.root, json.loads(self.claim.read_bytes()))
        row = json.loads(marker.read_bytes())
        row["heartbeat_sha256"] = "0"*64
        marker.write_text(json.dumps(row, sort_keys=True)+"\n")
        self.refuse()

    def refresh(self, at_utc=None, cid=None):
        """Rewrite the heartbeat as a controller does after the permit."""
        heartbeat._write(heartbeat.path(self.root, self.ident), dict(
            schema=heartbeat.SCHEMA, lease=self.ident, cid=cid,
            at_utc=time.time()+10 if at_utc is None else at_utc,
            at_monotonic=950, **self.controller))
        later = time.time()+100
        return dict(wall=lambda: later, accept_refreshed_heartbeat=True)

    def test_refreshed_heartbeat_with_option_retires(self):
        marker, _ = permit.check(self.root, json.loads(self.claim.read_bytes()))
        permit_beat = json.loads(marker.read_bytes())["heartbeat_sha256"]
        archive = operator.retire_authorized(self.root, **(self.kw | self.refresh()))
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.stop.exists())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertIs(record["proof"]["heartbeat_refreshed_after_permit"], True)
        self.assertEqual(record["permit_heartbeat_sha256"], permit_beat)
        closed = lease.latest(lease.events(self.root)).get(self.ident)
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"], record["proof"])

    def test_refreshed_heartbeat_without_option_refuses(self):
        options = self.refresh()
        self.refuse(wall=options["wall"])

    def test_option_with_unchanged_heartbeat_refuses(self):
        self.refuse(accept_refreshed_heartbeat=True)

    def test_default_proof_omits_refresh(self):
        record = operator.retire_authorized(self.root, apply=False, **self.kw)
        self.assertNotIn("heartbeat_refreshed_after_permit", record["proof"])
        self.assertNotIn("permit_heartbeat_sha256", record)

    def test_refreshed_heartbeat_with_cid_refuses(self):
        self.refuse(**self.refresh(cid="e"*64))

    def test_refreshed_heartbeat_older_than_authorization_refuses(self):
        self.refuse(**self.refresh(at_utc=1500))

    def test_option_must_be_a_bool(self):
        self.refuse(accept_refreshed_heartbeat="yes")

    def test_owner_arm_live_refuses(self):
        other = "p1-"+self.owner+"-"+"ab"*12
        lease.acquire(self.root, other, "pilot", owner=self.owner,
                      cidfile=self.root/"cidfiles"/("b"*32+".cid"))
        self.refuse()

    def test_already_closed_lease_refuses(self):
        lease.release(self.root, self.ident, owner=self.owner,
                      proof={"method": "pre_spawn_abort", "reason": "wall_limit",
                             "stopped": True, "kernel_enforcement": False})
        self.refuse()

    def test_stop_owner_mismatch_refuses(self):
        self.stop.write_text("somebody-else\n")
        self.refuse()

    def test_stop_symlink_refuses(self):
        target = self.root/"foreign-stop"
        target.write_text(self.owner+"\n")
        self.stop.unlink()
        self.stop.symlink_to(target)
        self.refuse()

    def test_missing_pinned_marker_refuses(self):
        self.marker.unlink()
        self.refuse()

    def test_function_has_no_spawn_or_container_callback(self):
        """The maintenance API cannot launch anything: there is no seam."""
        import inspect
        signature = inspect.signature(operator.retire_authorized)
        self.assertFalse({"spawn", "launch", "stop_cid", "teardown"} &
                         set(signature.parameters))


if __name__ == "__main__":
    unittest.main()
