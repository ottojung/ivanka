"""Orphaned STOP.<token> retirement only after its exact lease closed.

Live 2026-12-09 audits found per-arm STOP.<24hex> files whose exact
``p1-<owner>-<token>`` lease was already reconciled, with no claim
present and no active lease, yet the sentinel remained forever:
``stop.retire_stop`` requires a still-active lease and claim recovery
requires a present claim, so neither could ever remove it.
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from fail_closed_guard import lease, resource_pool
from fail_closed_guard import parallel_recovery_sweep as sweep
from fail_closed_guard import parallel_stale_stop as stale
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget

CID = "a" * 64
TOKEN = "0123456789abcdef01234567"
PEER_TOKEN = "fedcba9876543210fedcba98"


class StaleStopTests(unittest.TestCase):
    OWNER = "p1-owner"
    IDENT = "p1-" + OWNER + "-" + TOKEN

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        resource_pool.initialize(
            self.root, Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB))
        self.cidfile = self.root / ("pilot-" + self.IDENT + ".cid")
        self.stop = self.root / ("STOP." + TOKEN)
        self.kw = {"token": TOKEN, "snapshot": dict, "wall": lambda: 2000}

    def arm(self, ident=None, owner=None, token=TOKEN, *, close="released",
            pid=102, fingerprint=None):
        ident = ident or self.IDENT
        owner = self.OWNER if owner is None else owner
        fingerprint = fingerprint or [201, 301]
        lease.acquire(self.root, ident, "pilot", owner=owner, cid=CID,
                      cidfile=str(self.cidfile)
                      if ident == self.IDENT else None)
        lease.bind_cid(self.root, ident, CID, owner=owner, pid=pid,
                       fingerprint=fingerprint)
        if close == "released":
            lease.release(self.root, ident, owner=owner, cid=CID)
        elif close == "reconciled":
            lease.append(self.root, {
                "schema": lease.SCHEMA, "lease": ident, "owner": owner,
                "state": "reconciled", "reason": "proven_absent",
                "cid": CID, "at_utc": 1500})
        (self.root / ("STOP." + token)).write_text(owner + "\n")

    def assert_refused(self, reason):
        before = lease.events(self.root)
        with self.assertRaisesRegex(GuardExceeded, reason):
            stale.retire_stale_stop(self.root, **self.kw)
        self.assertTrue(self.stop.exists())
        self.assertEqual(lease.events(self.root), before)
        base = self.root / "state" / "parallel-stale-stop-retirement"
        self.assertFalse(base.exists() and any(base.iterdir()))

    def test_released_lease_stale_stop_archived_without_lease_append(self):
        self.arm(close="released")
        # A live peer with its own active lease and sentinel is untouched.
        peer_ident = "p1-peer-" + PEER_TOKEN
        self.arm(ident=peer_ident, owner="peer", token=PEER_TOKEN,
                 close=None, pid=202, fingerprint=[401, 501])
        before = lease.events(self.root)
        raw = self.stop.read_bytes()
        archive = stale.retire_stale_stop(self.root, **self.kw)
        self.assertFalse(self.stop.exists())
        self.assertEqual((archive / self.stop.name).read_bytes(), raw)
        record = json.loads((archive / "retirement.json").read_bytes())
        self.assertEqual(record["schema"], stale.SCHEMA)
        self.assertEqual(record["lease"], self.IDENT)
        self.assertEqual(record["owner"], self.OWNER)
        self.assertEqual(record["closed_lease"]["state"], "released")
        self.assertEqual(record["stop"]["sha256"],
                         hashlib.sha256(raw).hexdigest())
        self.assertTrue(record["claim_absent"])
        self.assertTrue(record["cidfiles_absent"])
        self.assertEqual(lease.events(self.root), before)
        self.assertEqual(
            lease.latest(lease.events(self.root))[peer_ident]["state"],
            "active")
        self.assertTrue(
            (self.root / ("STOP." + PEER_TOKEN)).exists())

    def test_reconciled_lease_stale_stop_archived(self):
        # The live pattern: startup reconciliation closed the lease as
        # proven_absent and left the sentinel orphaned.
        self.arm(close="reconciled")
        archive = stale.retire_stale_stop(self.root, **self.kw)
        self.assertFalse(self.stop.exists())
        record = json.loads((archive / "retirement.json").read_bytes())
        self.assertEqual(record["closed_lease"]["state"], "reconciled")
        self.assertEqual(record["closed_lease"]["reason"], "proven_absent")

    def test_active_lease_never_retired(self):
        self.arm(close=None)
        self.assert_refused("stale_stop_lease_active")

    def test_foreign_close_never_retires_active_lease(self):
        # lease.latest ignores a foreign-owner close, so the exact lease
        # is still active and the sentinel must stay.
        self.arm(close=None)
        lease.append(self.root, {
            "schema": lease.SCHEMA, "lease": self.IDENT,
            "owner": "foreign", "state": "released", "cid": CID,
            "at_utc": 1600})
        self.assert_refused("stale_stop_lease_active")

    def test_live_fingerprint_never_retired(self):
        self.arm(close="reconciled")
        live = {102: {"starttime": 201, "pid_ns": 301}}
        with self.assertRaisesRegex(GuardExceeded,
                                    "stale_stop_identity_present"):
            stale.retire_stale_stop(
                self.root, token=TOKEN, snapshot=lambda: live,
                wall=lambda: 2000)
        self.assertTrue(self.stop.exists())

    def test_present_claim_never_retired_via_stale_stop(self):
        self.arm(close="reconciled")
        claims = resource_pool._directory(self.root)
        (claims / "claim.json").write_text(json.dumps(
            {"lease_id": self.IDENT}) + "\n")
        self.assert_refused("stale_stop_claim_present")

    def test_owner_mismatch_refused(self):
        self.arm(close="reconciled")
        self.stop.write_text("someone-else\n")
        self.assert_refused("stale_stop_lease_owner_mismatch")

    def test_no_lease_for_token_refused(self):
        # A STOP with no verifiable lease identity is operator evidence,
        # never an automatic deletion candidate.
        self.stop.write_text(self.OWNER + "\n")
        self.assert_refused("stale_stop_lease_ambiguous")

    def test_symlink_stop_refused(self):
        self.arm(close="reconciled")
        target = self.root / "foreign-stop"
        target.write_text(self.OWNER + "\n")
        self.stop.unlink()
        self.stop.symlink_to(target)
        with self.assertRaisesRegex(GuardExceeded, "stale_stop_invalid"):
            stale.retire_stale_stop(self.root, **self.kw)
        self.assertTrue(self.stop.is_symlink())

    def test_present_cidfile_refused(self):
        self.arm(close="reconciled")
        self.cidfile.write_text(CID + "\n")
        self.assert_refused("stale_stop_cidfile_present")

    def test_tokens_ignores_non_arm_stop_names(self):
        (self.root / "STOP.0123456789ab").write_text(self.OWNER + "\n")
        (self.root / "STOP.resolved-old").write_text(self.OWNER + "\n")
        (self.root / ("." + "remap-pilot.STOP")).write_text("x\n")
        self.stop.write_text(self.OWNER + "\n")
        self.assertEqual(stale.tokens(self.root), [TOKEN])

    def test_sweep_retires_claimless_stale_stop_bounded(self):
        self.arm(close="reconciled")
        peer_ident = "p1-peer-" + PEER_TOKEN
        self.arm(ident=peer_ident, owner="peer", token=PEER_TOKEN,
                 close="released", pid=202, fingerprint=[401, 501])
        recover = Mock()
        rows = sweep.sweep(self.root, graphroot="/fixture",
                           storage_sha="f" * 64, snapshot=dict,
                           recover=recover, limit=1)
        self.assertEqual([row["state"] for row in rows],
                         ["stale_stop_retired"])
        recover.assert_not_called()
        remaining = sorted(name for name in
                           (self.root / ("STOP." + PEER_TOKEN),
                            self.stop) if name.exists())
        self.assertEqual(len(remaining), 1)
        rows = sweep.sweep(self.root, graphroot="/fixture",
                           storage_sha="f" * 64, snapshot=dict,
                           recover=recover, limit=1)
        self.assertEqual([row["state"] for row in rows],
                         ["stale_stop_retired"])
        self.assertFalse((self.root / ("STOP." + PEER_TOKEN)).exists())

    def test_sweep_refuses_active_stop_without_blocking_peers(self):
        self.arm(close=None)
        peer_ident = "p1-peer-" + PEER_TOKEN
        self.arm(ident=peer_ident, owner="peer", token=PEER_TOKEN,
                 close="released", pid=202, fingerprint=[401, 501])
        rows = sweep.sweep(self.root, graphroot="/fixture",
                           storage_sha="f" * 64, snapshot=dict,
                           recover=Mock(), limit=16)
        states = {row.get("stop"): row["state"] for row in rows}
        self.assertEqual(states["STOP." + TOKEN], "refused")
        self.assertEqual(states["STOP." + PEER_TOKEN],
                         "stale_stop_retired")
        self.assertTrue(self.stop.exists())
        self.assertEqual(
            lease.latest(lease.events(self.root))[self.IDENT]["state"],
            "active")

    def test_supervisor_sweeps_when_only_stale_stop_present(self):
        # Natural boundary: no claims at all, but a stale sentinel is
        # present, so start_parallel must still run the recovery sweep
        # (which now also retires that sentinel) before planning work.
        from contextlib import nullcontext

        from assembler_bench import px_cohort_scheduler as sched
        from assembler_bench import px_parallel_supervisor as parallel
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        resource_pool.initialize(
            root, Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4_000_000_000))
        (root / ("STOP." + TOKEN)).write_text(self.OWNER + "\n")
        supervisor = MagicMock()
        supervisor.root = root
        supervisor.registry = root / "registry.json"
        supervisor.remap_runner = None
        supervisor._stopped.return_value = False
        plan = {"tools": [], "blocked": [], "remap_all_ids": []}
        with (
            patch.object(parallel.sched, "receipt_transaction",
                         return_value=nullcontext()),
            patch.object(parallel.sup.terminal_recovery,
                         "consume_records"),
            patch.object(parallel.parallel_recovery_sweep,
                         "from_registry", return_value=[]) as sweep_mock,
            patch.object(parallel.sup, "eligibility_fingerprint",
                         return_value="pin"),
            patch.object(sched, "build_plan", return_value=plan),
            self.assertRaises(parallel.sup.HandoffRequired),
        ):
            parallel.start_parallel(supervisor)
        sweep_mock.assert_called_once_with(root, supervisor.registry)


if __name__ == "__main__":
    unittest.main()
