"""Exact recovery preserves unrelated live claims and refuses ambiguity."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fail_closed_guard import heartbeat, lease, parallel_recovery as recovery, resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile

CID = "a"*64
PEER_CID = "b"*64
GRAPHROOT = "/fixture/store"


class ClaimRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        self.owner = dict(pid=101, fingerprint=[200, 300], cmdline_sha="c"*64)
        self.target = self.claim("target", self.owner, CID, 102, [201, 301])
        self.peer = self.claim("peer", dict(pid=103, fingerprint=[202, 302],
                                          cmdline_sha="d"*64), PEER_CID, 104, [203, 303])
        self.peer_bytes = self.peer.read_bytes()
        self.peer_event = lease.latest(lease.events(self.root))["peer"]
        self.table = {103: dict(starttime=202, pid_ns=302),
                      104: dict(starttime=203, pid_ns=303)}
        self.inspect = Mock(return_value=False)
        self.kw = dict(ident="target", claim_sha=recovery.digest(self.target),
                       storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
                       snapshot=lambda: self.table, probe=lambda p: p not in self.table,
                       inspect=self.inspect, namespace=lambda env, graphroot: graphroot,
                       wall=lambda: 2000, env={"CONTAINERS_CONF": "/foreign"})

    def claim(self, ident, controller, cid, pid, fingerprint):
        request = Request("core:"+ident, 0, ResourceProfile(10, 4*GIB, False))
        path = resource_pool._path(self.root, request.key)
        resource_pool._create(path, dict(schema=resource_pool.SCHEMA,
                                        budget_sha256=self.budget, request=asdict(request),
                                        token=ident, lease_id=ident, lease_owner=ident,
                                        controller=controller))
        lease.acquire(self.root, ident, "pilot", cid=cid)
        lease.bind_cid(self.root, ident, cid, pid=pid, fingerprint=fingerprint)
        heartbeat.path(self.root, ident).write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=ident, cid=cid, at_utc=1000,
            at_monotonic=900, **controller)))
        return path

    def peer_unchanged(self):
        self.assertEqual(self.peer.read_bytes(), self.peer_bytes)
        self.assertEqual(lease.latest(lease.events(self.root))["peer"], self.peer_event)

    def refuse(self, **kw):
        with self.assertRaises(GuardExceeded):
            recovery.recover(self.root, **(self.kw | kw))
        self.assertTrue(self.target.exists())
        self.assertEqual(lease.latest(lease.events(self.root))["target"]["state"], "active")
        self.peer_unchanged()

    def test_recover_exact_dead_claim_with_live_peer(self):
        original = self.target.read_bytes()
        archive = recovery.recover(self.root, **self.kw)
        self.assertFalse(self.target.exists())
        self.assertEqual((archive/self.target.name).read_bytes(), original)
        report = json.loads((archive/"recovery.json").read_bytes())
        closed = lease.latest(lease.events(self.root))["target"]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"], report["proof"])
        self.assertEqual(self.inspect.call_count, 2)
        for call in self.inspect.call_args_list:
            self.assertEqual(call.args[1], CID)
            self.assertNotIn("CONTAINERS_CONF", call.args[0])
        self.peer_unchanged()

    def test_reused_controller_pid_recovers_when_original_identity_absent(self):
        # Same PID number, different identity: original controller is gone.
        # The original fingerprint is absent from the whole table, so exact
        # recovery may proceed (PID reuse is not resurrection).
        self.table[101] = dict(starttime=999, pid_ns=300)
        archive = recovery.recover(self.root, **self.kw)
        self.assertFalse(self.target.exists())
        report = json.loads((archive/"recovery.json").read_bytes())
        closed = lease.latest(lease.events(self.root))["target"]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"], report["proof"])
        self.peer_unchanged()

    def test_reused_pid_number_with_original_identity_absent_recovers(self):
        """A recycled controller PID number is not the original controller."""
        # PID 101 is live again but is not the original identity and the
        # original fingerprint is absent from the whole table.
        self.table[101] = dict(starttime=999, pid_ns=999)
        archive = recovery.recover(self.root, **self.kw)
        self.assertFalse(self.target.exists())
        report = json.loads((archive/"recovery.json").read_bytes())
        closed = lease.latest(lease.events(self.root))["target"]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"], report["proof"])
        self.peer_unchanged()

    def test_live_init_refuses(self):
        self.table[102] = dict(starttime=201, pid_ns=301)
        self.refuse()

    def test_relocated_identity_refuses(self):
        self.table[999] = dict(starttime=200, pid_ns=300)
        self.refuse()

    def test_direct_probe_refuses(self):
        self.refuse(probe=lambda _: False)

    def test_inspect_present_refuses(self):
        self.inspect.side_effect = [False, True]
        self.refuse()

    def test_wrong_claim_digest_refuses(self):
        self.refuse(claim_sha="e"*64)

    def test_wrong_namespace_refuses(self):
        self.refuse(namespace=lambda env, graphroot: "/wrong")

    def test_heartbeat_mismatch_refuses(self):
        path = heartbeat.path(self.root, "target")
        beat = json.loads(path.read_bytes())
        beat["cid"] = PEER_CID
        path.write_text(json.dumps(beat))
        self.refuse()

    def test_already_closed_is_archived_without_duplicate_close(self):
        lease.release(self.root, "target", cid=CID)
        before = lease.events(self.root)
        recovery.recover(self.root, **self.kw)
        self.assertEqual(lease.events(self.root), before)
        self.assertFalse(self.target.exists())
        self.peer_unchanged()


class ClaimRecoveryStopTests(unittest.TestCase):
    """The exact recovery also retires the arm-owned STOP.<token> sentinel."""

    TOKEN = "0123456789abcdef01234567"
    IDENT = "p1-stop-owner-" + TOKEN
    OWNER = "stop-owner"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        self.controller = dict(pid=101, fingerprint=[200, 300], cmdline_sha="c"*64)
        request = Request("core:stop", 0, ResourceProfile(10, 4*GIB, False))
        self.claim = resource_pool._path(self.root, request.key)
        resource_pool._create(self.claim, dict(schema=resource_pool.SCHEMA,
                                              budget_sha256=self.budget,
                                              request=asdict(request), token="t",
                                              lease_id=self.IDENT,
                                              lease_owner=self.OWNER,
                                              controller=self.controller))
        lease.acquire(self.root, self.IDENT, "pilot", owner=self.OWNER, cid=CID)
        lease.bind_cid(self.root, self.IDENT, CID, owner=self.OWNER, pid=102,
                       fingerprint=[201, 301])
        heartbeat.path(self.root, self.IDENT).write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=self.IDENT, cid=CID, at_utc=1000,
            at_monotonic=900, **self.controller)))
        self.stop = self.root/("STOP."+self.TOKEN)
        self.stop.write_text(self.OWNER+"\n")
        self.table = {}
        self.inspect = Mock(return_value=False)
        self.kw = dict(ident=self.IDENT, claim_sha=recovery.digest(self.claim),
                       storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
                       snapshot=lambda: self.table, probe=lambda p: p not in self.table,
                       inspect=self.inspect, namespace=lambda env, graphroot: graphroot,
                       wall=lambda: 2000, env={"CONTAINERS_CONF": "/foreign"})

    def test_recover_archives_orphan_stop(self):
        original = self.stop.read_bytes()
        archive = recovery.recover(self.root, **self.kw)
        self.assertFalse(self.stop.exists())
        self.assertEqual((archive/self.stop.name).read_bytes(), original)
        record = json.loads((archive/"recovery.json").read_bytes())
        self.assertEqual(record["stop"]["sha256"],
                         hashlib.sha256(original).hexdigest())
        self.assertEqual(record["stop"]["disposition"], "archive_with_claim")
        self.assertFalse(self.claim.exists())

    def test_recover_without_stop_is_unchanged(self):
        self.stop.unlink()
        archive = recovery.recover(self.root, **self.kw)
        record = json.loads((archive/"recovery.json").read_bytes())
        self.assertIsNone(record["stop"])
        self.assertFalse(self.claim.exists())

    def test_foreign_stop_refuses_before_any_mutation(self):
        self.stop.write_text("someone-else\n")
        claim_bytes = self.claim.read_bytes()
        with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_stop_owner_mismatch"):
            recovery.recover(self.root, **self.kw)
        self.assertEqual(self.claim.read_bytes(), claim_bytes)
        self.assertEqual(self.stop.read_text(), "someone-else\n")
        self.assertEqual(lease.latest(lease.events(self.root))[self.IDENT]["state"],
                         "active")

    def test_symlink_stop_refuses(self):
        target = self.root/"foreign-stop"
        target.write_text(self.OWNER+"\n")
        self.stop.unlink()
        self.stop.symlink_to(target)
        with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_stop_invalid"):
            recovery.recover(self.root, **self.kw)
        self.assertTrue(self.stop.is_symlink())
        self.assertTrue(self.claim.exists())

    def test_stop_drift_refusal_then_retry_heals(self):
        """A replaced sentinel leaves a reconciled lease; the retry archives it.

        The refusal is fail-closed: the claim is untouched and the reconciled
        lease plus the partial archive remain as evidence. A second transaction
        sees the stable sentinel and completes both archives.
        """
        original = self.stop.read_bytes()
        real_sha256 = hashlib.sha256
        reads = {"stop": 0}

        class Drifted:
            def hexdigest(self):
                return "f"*64

        def drifting(data=b""):
            if data == original:
                reads["stop"] += 1
                if reads["stop"] == 2:
                    return Drifted()
            return real_sha256(data)

        with patch.object(recovery.hashlib, "sha256", drifting):
            with self.assertRaisesRegex(GuardExceeded,
                                        "parallel_recovery_stop_drift"):
                recovery.recover(self.root, **self.kw)
        self.assertTrue(self.claim.exists())
        self.assertEqual(self.stop.read_bytes(), original)
        self.assertEqual(
            lease.latest(lease.events(self.root))[self.IDENT]["state"],
            "reconciled")
        partial = list((self.root/"state/parallel-claim-recovery").iterdir())
        self.assertEqual(len(partial), 1)
        self.assertTrue((partial[0]/"recovery.json").is_file())
        self.assertFalse((partial[0]/self.stop.name).exists())

        archive = recovery.recover(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.stop.exists())
        self.assertEqual((archive/self.stop.name).read_bytes(), original)
