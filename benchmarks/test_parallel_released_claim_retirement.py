"""A released, never-bound claim is archived only on complete absence proof."""
import json
import os
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock, patch

from fail_closed_guard import heartbeat, lease, resource_pool
from fail_closed_guard import parallel_recovery as recovery
from fail_closed_guard import parallel_recovery_sweep as sweep
from fail_closed_guard import parallel_retirement as retirement
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget, Request

from benchmarks.kernel_accounting.profile import ResourceProfile

GRAPHROOT = "/fixture/store"
LEASE = "idba-ud-1796595043641028443"
TOKEN = "a"*32


class ReleasedClaimRetirementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(
            self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        self.owner = dict(pid=101, fingerprint=[200, 300], cmdline_sha="c"*64)
        self.claim = self.make_claim(LEASE, self.owner)
        # The lease under test whose cidfile makes a listed container
        # attributable; tests for another lease update this with its claim.
        self.attributable_cidfile = self.root/("pilot-"+LEASE+".cid")
        self.table = {}
        self.kw = dict(
            ident=LEASE, claim_sha=recovery.digest(self.claim),
            storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
            snapshot=lambda: self.table,
            probe=lambda pid: pid not in self.table,
            namespace=lambda env, graphroot: graphroot,
            list_containers=lambda env: [], references=lambda needles: [],
            describe=self.attributable,
            wall=lambda: 2000, env={"CONTAINERS_CONF": "/foreign"})

    def attributable(self, env, ids):
        """Default fixture: every listed container carries this lease's cidfile."""
        return [dict(id=cid, cidfile=str(self.attributable_cidfile),
                     name="arm", argv=["podman", "run"]) for cid in ids]

    @staticmethod
    def foreign(env, ids):
        return [dict(id=cid, cidfile="", name="px-unicycler-64d8f873",
                     argv=["podman", "run", "--rm", "--name",
                           "px-unicycler-64d8f873", "image"]) for cid in ids]

    def make_claim(self, ident, controller):
        request = Request("px:"+ident+"-synthetic-PX-H289", 3,
                          ResourceProfile(10, 4*GIB, True))
        path = resource_pool._path(self.root, request.key)
        resource_pool._create(path, dict(
            schema=resource_pool.SCHEMA, budget_sha256=self.budget,
            request=asdict(request), token=TOKEN, lease_id=ident,
            lease_owner=ident, controller=controller))
        cidfile = self.root/("pilot-"+ident+".cid")
        lease.acquire(self.root, ident, "pilot", cidfile=cidfile)
        heartbeat.path(self.root, ident).write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=ident, cid=None, at_utc=1000,
            at_monotonic=900, **controller)))
        return path

    def release(self, ident=LEASE):
        lease.release(self.root, ident, owner=ident, proof={
            "actor": "operator", "reason": "provably_unbound_stale_pilot_lease",
            "checked": {"cid": None, "pid": None, "cidfile_exists": False,
                        "ps_lease_match": False,
                        "podman_graphroot_match": False,
                        "reconcile_reason": "ambiguous_or_missing_cid"}})

    def refuse(self, **kw):
        with self.assertRaises(GuardExceeded):
            retirement.retire_released(self.root, **(self.kw | kw))
        self.assertTrue(self.claim.exists())
        self.assertFalse(
            (self.root/"state/parallel-claim-retirement").exists()
            and any((self.root/"state/parallel-claim-retirement").iterdir()))

    def test_retires_exact_released_claim_with_unchanged_journal(self):
        self.release()
        before = lease.events(self.root)
        original = self.claim.read_bytes()
        archive = retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertEqual((archive/self.claim.name).read_bytes(), original)
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["schema"], retirement.SCHEMA)
        self.assertEqual(record["claim_sha256"], recovery.digest(
            archive/self.claim.name))
        self.assertEqual(record["release"]["state"], "released")
        self.assertEqual(record["container_inventory"], [])
        self.assertEqual(record["process_references"], [])
        self.assertEqual(lease.events(self.root), before)

    def test_live_controller_pid_refuses(self):
        self.release()
        # PID 101 is live and is still the original controller identity.
        self.table[101] = dict(starttime=200, pid_ns=300)
        self.refuse()

    def test_reused_controller_identity_refuses(self):
        self.release()
        self.table[999] = dict(starttime=200, pid_ns=300)
        self.refuse()

    def test_reused_controller_pid_number_still_retires(self):
        """A recycled PID number must not pin a released never-bound claim."""
        self.release()
        # PID 101 exists again but is a different process.
        self.table[101] = dict(starttime=999, pid_ns=999)
        archive = retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["claim_sha256"], recovery.digest(
            archive/self.claim.name))
        self.assertEqual(record["controller_absent"], True)

    def test_sweep_retires_released_claim_when_controller_pid_reused(self):
        """Sweep must not skip a dead released claim just because its PID was reused."""
        self.release()
        table = {101: dict(starttime=999, pid_ns=999)}
        real = retirement.retire_released

        def injected(root, **kw):
            kw.update(namespace=lambda env, graphroot: graphroot,
                      list_containers=lambda env: [],
                      references=lambda needles: [],
                      probe=lambda pid: pid not in table)
            return real(root, **kw)

        rows = sweep.sweep(
            self.root, graphroot=GRAPHROOT,
            storage_sha=recovery.digest(self.conf),
            snapshot=lambda: table,
            recover=Mock(side_effect=GuardExceeded(
                "parallel_recovery_unbound_cid")),
            retire=injected)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "retired")
        self.assertEqual(rows[0]["lease"], LEASE)
        self.assertFalse(self.claim.exists())

    def test_direct_probe_refuses(self):
        self.release()
        self.refuse(probe=lambda _: False)

    def test_unreleased_lease_refuses(self):
        self.refuse()

    def test_bound_lease_refuses(self):
        cid = "d"*64
        lease.bind_cid(self.root, LEASE, cid, pid=102, fingerprint=[201, 301])
        lease.release(self.root, LEASE, cid=cid)
        self.refuse()

    def test_missing_release_proof_refuses(self):
        lease.release(self.root, LEASE, owner=LEASE)
        self.refuse()

    def test_incomplete_release_proof_refuses(self):
        lease.release(self.root, LEASE, owner=LEASE, proof={
            "checked": {"cidfile_exists": False, "ps_lease_match": True,
                        "podman_graphroot_match": False,
                        "cid": None, "pid": None}})
        self.refuse()

    def test_cidfile_present_refuses(self):
        self.release()
        (self.root/("pilot-"+LEASE+".cid")).write_text("e"*64)
        self.refuse()

    def test_unrelated_lease_cidfile_does_not_block_retirement(self):
        """One shared journal: another lease's cidfile is not this claim's."""
        other = "idba-ud-1796595043641028444"
        other_cidfile = self.root/("pilot-"+other+".cid")
        lease.acquire(self.root, other, "pilot", cidfile=other_cidfile)
        other_cidfile.write_text("f"*64)
        self.release()
        archive = retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertEqual((archive/self.claim.name).is_file(), True)
        self.assertEqual(other_cidfile.read_text(), "f"*64)

    def test_unrelated_lease_cidfile_does_not_block_unbound_retirement(self):
        """The live shape: dead never-bound active lease plus foreign cidfile."""
        other = "idba-ud-1796595043641028445"
        other_cidfile = self.root/("pilot-"+other+".cid")
        lease.acquire(self.root, other, "pilot", cidfile=other_cidfile)
        other_cidfile.write_text("f"*64)
        archive = retirement.retire_unbound(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertTrue((archive/self.claim.name).is_file())
        self.assertEqual(other_cidfile.read_text(), "f"*64)

    def test_heartbeat_mismatch_refuses(self):
        self.release()
        path = heartbeat.path(self.root, LEASE)
        beat = json.loads(path.read_bytes())
        beat["cid"] = "e"*64
        path.write_text(json.dumps(beat))
        self.refuse()

    def test_fresh_heartbeat_refuses(self):
        self.release()
        path = heartbeat.path(self.root, LEASE)
        beat = json.loads(path.read_bytes())
        beat["at_utc"] = 1990
        path.write_text(json.dumps(beat))
        self.refuse()

    def test_container_present_refuses(self):
        self.release()
        self.refuse(list_containers=lambda env: ["f"*64])

    def test_process_reference_refuses(self):
        self.release()
        self.refuse(references=lambda needles: [999])

    def test_namespace_mismatch_refuses(self):
        self.release()
        self.refuse(namespace=lambda env, graphroot: "/wrong")

    def test_dead_controller_unbound_active_lease_is_closed_then_retired(self):
        # Regression for the shared-pool deadlock: the controller died after
        # acquiring its lease, before any container, and nothing released it.
        archive = retirement.retire_unbound(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        closed = lease.latest(lease.events(self.root))[LEASE]
        self.assertEqual((closed["state"], closed["reason"], closed["cid"]),
                         ("reconciled", retirement.DEAD_REASON, None))
        self.assertEqual(closed["proof"]["method"], retirement.DEAD_METHOD)
        self.assertEqual(closed["proof"]["container_inventory"], [])
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["release"], closed)

    def test_dead_unbound_close_refuses_on_any_doubt(self):
        cases = [dict(list_containers=lambda env: ["f"*64]),
                 dict(references=lambda needles: [999]),
                 dict(probe=lambda _: False),
                 dict(namespace=lambda env, graphroot: "/wrong"),
                 dict(wall=lambda: 1010)]
        for kw in cases:
            with self.subTest(kw=sorted(kw)):
                before = lease.events(self.root)
                with self.assertRaises(GuardExceeded):
                    retirement.retire_unbound(self.root, **(self.kw | kw))
                self.assertEqual(lease.events(self.root), before)
                self.assertTrue(self.claim.exists())
        self.table[101] = dict(starttime=200, pid_ns=300)
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **self.kw)
        (self.root/("pilot-"+LEASE+".cid")).write_text("e"*64)
        self.table.clear()
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **self.kw)
        self.assertEqual(lease.latest(lease.events(self.root))[LEASE]["state"], "active")

    def test_foreign_container_in_shared_store_does_not_block_close(self):
        # Regression (Dec 12 2026): an unleased operator container kept the
        # shared store non-empty, so a dead arm's lease could never close and
        # its stale heartbeat withdrew the watchdog for every worker.
        cid = "d"*64
        archive = retirement.retire_unbound(
            self.root, **(self.kw | dict(list_containers=lambda env: [cid],
                                         describe=self.foreign)))
        self.assertFalse(self.claim.exists())
        closed = lease.latest(lease.events(self.root))[LEASE]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"]["container_inventory"], [cid])
        self.assertEqual(closed["proof"]["attributable_containers"], [])
        self.assertEqual([row["id"] for row in closed["proof"]["foreign_containers"]],
                         [cid])
        self.assertTrue(retirement.recorded_absence(closed["proof"]))
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["container_inventory"], [cid])
        self.assertEqual(record["attributable_containers"], [])

    def test_attributable_container_still_refuses(self):
        cid = "d"*64
        owner_argv = lambda env, ids: [dict(
            id=i, cidfile="", name="x",
            argv=["podman", "run", "--label", "owner="+LEASE]) for i in ids]
        named = lambda env, ids: [dict(id=i, cidfile="", name="p1-"+TOKEN,
                                       argv=[]) for i in ids]
        missing = lambda env, ids: []
        def broken(env, ids):
            raise RuntimeError("inspect failed")
        for describe in (self.attributable, owner_argv, named, missing, broken):
            with self.subTest(describe=getattr(describe, "__name__", "lambda")):
                before = lease.events(self.root)
                with self.assertRaises(GuardExceeded):
                    retirement.retire_unbound(self.root, **(self.kw | dict(
                        list_containers=lambda env: [cid], describe=describe)))
                self.assertEqual(lease.events(self.root), before)
                self.assertTrue(self.claim.exists())

    def test_foreign_inventory_shape_must_match_listing(self):
        good = {"method": retirement.DEAD_METHOD, "controller_absent": True,
                "cidfile_absent": True, "process_references": [], "cid": None}
        self.assertTrue(retirement.recorded_absence(good | {"container_inventory": []}))
        self.assertTrue(retirement.recorded_absence(good | {
            "container_inventory": ["a"], "attributable_containers": [],
            "foreign_containers": [{"id": "a"}]}))
        for bad in ({"container_inventory": ["a"]},
                    {"container_inventory": ["a"], "attributable_containers": ["a"],
                     "foreign_containers": []},
                    {"container_inventory": ["a", "b"], "attributable_containers": [],
                     "foreign_containers": [{"id": "a"}]}):
            self.assertFalse(retirement.recorded_absence(good | bad))

    def test_describe_containers_parses_exact_inspect(self):
        cid = "e"*64
        line = "\t".join(json.dumps(v) for v in
                         (cid, "", "px-tadpole", ["podman", "run"]))
        with patch.object(retirement.binding, "command", return_value=line) as run:
            rows = retirement.describe_containers({"E": "1"}, [cid])
        self.assertEqual(rows, [dict(id=cid, cidfile="", name="px-tadpole",
                                     argv=["podman", "run"])])
        self.assertIn(cid, run.call_args[0][0])
        for bad in ("x", "\t".join(json.dumps(v) for v in ("f"*64, "", "n", []))):
            with patch.object(retirement.binding, "command", return_value=bad):
                with self.assertRaises(GuardExceeded):
                    retirement.describe_containers({}, [cid])

    def test_dead_unbound_close_refuses_bound_lease(self):
        lease.bind_cid(self.root, LEASE, "d"*64, pid=102, fingerprint=[201, 301])
        with self.assertRaises(GuardExceeded):
            retirement.close_dead_unbound(self.root, **self.kw)

    def p1_lease(self):
        """A P1 arm lease p1-<owner>-<token> whose harness armed STOP.<token>."""
        token = "1ac5268c5b3b60ac91b8b963"
        ident = "p1-claude-repl-" + token
        owner = dict(pid=111, fingerprint=[210, 310], cmdline_sha="d"*64)
        claim = self.make_claim(ident, owner)
        self.attributable_cidfile = self.root/("pilot-"+ident+".cid")
        stop = self.root/("STOP."+token)
        stop.write_text(ident+"\n")
        kw = self.kw | dict(ident=ident, claim_sha=recovery.digest(claim))
        return ident, claim, stop, kw

    def abort(self, ident, cid, proof=True, owner=None, cidfile=None):
        """A startup abort that tore its exact CID down, as p1_harness writes it."""
        teardown = {"cid": cid, "container_removed": True, "fresh_absence_check": True,
                    "kernel_enforcement": False, "method": "exact_cid_inspect",
                    "absence_proof": {"checked_at_utc": "2026-12-24T17:52:41Z",
                                      "inspected_after": False, "inspected_before": True,
                                      "observed_absent": True}}
        event = {"schema": lease.SCHEMA, "event": "startup_abort", "lease_id": ident,
                 "owner": owner or ident, "cid": cid, "lease_state": "active_unreleased",
                 "cidfile": str(cidfile or self.root/("pilot-"+ident+".cid")),
                 "reason": "watchdog_failed", "teardown_result": "proven"}
        if proof:
            event["teardown"] = teardown
        lease.append(self.root, event)

    def test_sweep_retires_claim_whose_startup_abort_proved_its_teardown(self):
        """Regression (Dec 24 2026, cfa44e2a R026): the watchdog failed closed
        during container start, the startup abort removed the exact CID with a
        proof, and the lease stayed active. Exact recovery refused (never bound)
        and the sweep refused retirement (a CID in the history), so every later
        arm in the pool was refused."""
        ident, claim, stop, kw = self.p1_lease()
        self.abort(ident, "e"*64)
        seen = []
        def inspect(env, cid):
            seen.append(cid)
            return False
        real = retirement.retire_unbound
        retire = Mock(side_effect=lambda root, **k: real(root, **(self.kw | {
            key: value for key, value in k.items() if key != "snapshot"} | dict(inspect=inspect))))
        rows = sweep.sweep(self.root, graphroot=GRAPHROOT,
                           storage_sha=recovery.digest(self.conf), snapshot=lambda: self.table,
                           recover=Mock(side_effect=GuardExceeded("parallel_recovery_spawn_authorized")),
                           retire=retire)
        self.assertIn({"state": "retired", "lease": ident},
                      [{"state": r["state"], "lease": r.get("lease")} for r in rows], rows)
        self.assertFalse(claim.exists())
        self.assertFalse(stop.exists())
        self.assertIn("e"*64, seen)
        closed = lease.latest(lease.events(self.root))[ident]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"]["startup_aborts"][0]["cid"], "e"*64)

    def test_proven_abort_still_refuses_on_any_doubt(self):
        ident, claim, stop, kw = self.p1_lease()
        self.abort(ident, "e"*64)
        def boom(env, cid):
            raise RuntimeError("podman unavailable")
        for name, inspect in (("present", lambda env, cid: True), ("unknown", boom)):
            with self.subTest(name):
                with self.assertRaises(GuardExceeded) as cm:
                    retirement.retire_unbound(self.root, **(kw | dict(inspect=inspect)))
                self.assertIn(cm.exception.reason, ("parallel_retirement_container_present",
                                                    "parallel_retirement_scan_unavailable"))
                self.assertTrue(claim.exists())
                self.assertTrue(stop.exists())
                self.assertEqual(lease.latest(lease.events(self.root))[ident]["state"], "active")

    def test_abort_of_another_owner_or_cidfile_refuses(self):
        for bad in (dict(owner="someone-else"), dict(cidfile="/elsewhere/x.cid")):
            with self.subTest(bad=bad):
                ident, claim, stop, kw = self.p1_lease()
                self.abort(ident, "e"*64, **bad)
                with self.assertRaises(GuardExceeded) as cm:
                    retirement.retire_unbound(self.root, **(kw | dict(inspect=lambda env, cid: False)))
                self.assertEqual(cm.exception.reason, "parallel_retirement_abort_identity")
                self.assertTrue(claim.exists())
                claim.unlink()
                stop.unlink()

    def test_sweep_refuses_abort_without_a_valid_teardown_proof(self):
        ident, claim, stop, kw = self.p1_lease()
        self.abort(ident, "e"*64, proof=False)
        retire = Mock()
        rows = sweep.sweep(self.root, graphroot=GRAPHROOT,
                           storage_sha=recovery.digest(self.conf), snapshot=lambda: self.table,
                           recover=Mock(side_effect=GuardExceeded("parallel_recovery_spawn_authorized")),
                           retire=retire)
        self.assertNotIn(ident, [c.kwargs["ident"] for c in retire.call_args_list])
        self.assertTrue(claim.exists())
        self.assertIn({"state": "refused", "claim": claim.name},
                      [{"state": r["state"], "claim": r.get("claim")} for r in rows])

    def test_proven_abort_next_to_a_bound_cid_refuses(self):
        ident, claim, stop, kw = self.p1_lease()
        self.abort(ident, "e"*64)
        lease.append(self.root, {"schema": lease.SCHEMA, "event": "bind_failed",
                                 "lease_id": ident, "owner": ident, "cid": "f"*64})
        self.assertIsNone(retirement.aborted_cids(lease.events(self.root), ident))
        self.assertFalse(sweep.aborted_with_proof(self.root, ident))
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **(kw | dict(inspect=lambda env, cid: False)))
        self.assertTrue(claim.exists())

    def test_dead_arm_own_stop_is_archived_with_claim(self):
        # Regression (Dec 12 2026): a P1 arm aborted at startup with a proven
        # exact teardown left its lease active and its own STOP.<token>.
        # Retirement refused the armed STOP, stale-STOP retirement refused the
        # claim, and the watchdog failed closed for the whole pool.
        ident, claim, stop, kw = self.p1_lease()
        self.abort(ident, "c"*64)
        original = stop.read_bytes()
        archive = retirement.retire_unbound(self.root, **(kw | dict(inspect=lambda env, cid: False)))
        self.assertFalse(claim.exists())
        self.assertFalse(stop.exists())
        self.assertEqual((archive/stop.name).read_bytes(), original)
        closed = lease.latest(lease.events(self.root))[ident]
        self.assertEqual(closed["state"], "reconciled")
        self.assertEqual(closed["proof"]["stop"]["path"], str(stop))
        self.assertEqual(len(closed["proof"]["startup_aborts"]), 1)
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["stop"]["disposition"], "archive_with_claim")

    def test_dead_arm_own_stop_still_needs_full_absence_proof(self):
        ident, claim, stop, kw = self.p1_lease()
        for bad in (dict(list_containers=lambda env: ["f"*64]),
                    dict(references=lambda needles: [999]),
                    dict(wall=lambda: 1010)):
            with self.subTest(kw=sorted(bad)):
                with self.assertRaises(GuardExceeded):
                    retirement.retire_unbound(self.root, **(kw | bad))
                self.assertTrue(claim.exists())
                self.assertTrue(stop.exists())
        self.table[111] = dict(starttime=210, pid_ns=310)
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **kw)
        self.assertTrue(stop.exists())

    def test_second_stop_for_owner_still_refuses(self):
        ident, claim, stop, kw = self.p1_lease()
        (self.root/("STOP."+"b"*24)).write_text(ident+"\n")
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **kw)
        self.assertTrue(claim.exists())
        self.assertEqual(lease.latest(lease.events(self.root))[ident]["state"], "active")

    def test_archived_stop_evidence_does_not_block_retirement(self):
        # Live regression (Dec 22 2026): archived STOP evidence naming the
        # same owner (STOP.retired-*.bak and friends) was treated as an armed
        # sentinel by stop_scan. The dead arm's claim could then never be
        # retired and the watchdog stayed withdrawn for the whole pool. Only
        # the harness shape STOP.<token_hex(12)> is armed; historical evidence
        # keeps its exact bytes and does not pin admission.
        ident, claim, stop, kw = self.p1_lease()
        archived = ["STOP.retired-20261130T162304Z.bak",
                    "STOP.resolved-20261124T0718Z", "STOP.bak.1303952"]
        for name in archived:
            (self.root/name).write_text(ident+"\n")
        archive = retirement.retire_unbound(self.root, **kw)
        self.assertFalse(claim.exists())
        self.assertFalse(stop.exists())
        self.assertEqual((archive/stop.name).read_text(), ident+"\n")
        self.assertEqual(sorted(path.name for path in self.root.glob("STOP.*")),
                         sorted(archived))

    def test_own_stop_symlink_still_refuses(self):
        ident, claim, stop, kw = self.p1_lease()
        target = self.root/"owner-stop"
        target.write_text(ident+"\n")
        stop.unlink()
        stop.symlink_to(target)
        with self.assertRaises(GuardExceeded):
            retirement.retire_unbound(self.root, **kw)
        self.assertTrue(claim.exists())

    def test_launcher_spawn_failure_release_retires(self):
        lease.release(self.root, LEASE, owner=LEASE, proof={
            "method": "pre_spawn_abort", "reason": "spawn_failed",
            "stopped": True, "kernel_enforcement": False})
        retirement.retire_unbound(self.root, **self.kw)
        self.assertFalse(self.claim.exists())

    def test_recorded_operator_absence_release_retires(self):
        lease.release(self.root, LEASE, owner=LEASE, proof={
            "schema": "ivanka.unbound-pilot-no-container-proof.v1",
            "active_cid": None, "active_pid": None, "cidfile_absent": True,
            "process_refs": [], "container_inventory_regular": []})
        retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())

    def test_sweep_offers_authorized_never_bound_claim_to_retirement(self):
        """A permit-authorized claim that never bound a CID is not stuck forever."""
        real = retirement.retire_unbound
        injected = Mock(side_effect=lambda root, **kw: real(root, **(self.kw | {
            k: v for k, v in kw.items() if k not in ("snapshot",)})))
        # The pre-spawn path refuses an issued permit, or a capability that
        # names other watchdog sources, before it reaches any absence proof.
        rows = sweep.sweep(
            self.root, graphroot=GRAPHROOT,
            storage_sha=recovery.digest(self.conf),
            snapshot=lambda: self.table,
            recover=Mock(side_effect=GuardExceeded("parallel_spawn_authority_unavailable")),
            retire=injected)
        self.assertEqual(rows[0]["state"], "retired", rows)
        self.assertFalse(self.claim.exists())

    def test_sweep_refuses_retirement_when_startup_abort_recorded_a_cid(self):
        """A CID in any event of the lease is a bound container, not unbound.

        The launcher journals lifecycle events under ``lease_id`` rather than
        ``lease``. Two real leases in the shared journal carry their only CID
        in a startup_abort event, so reading only ``lease``-keyed events would
        archive their claim as never-bound while the recorded container could
        still exist.
        """
        lease.append(self.root, {"schema": lease.SCHEMA,
                                 "event": "startup_abort", "lease_id": LEASE,
                                 "owner": LEASE, "cid": "c"*64,
                                 "teardown_result": "unproven"})
        retire = Mock()
        rows = sweep.sweep(
            self.root, graphroot=GRAPHROOT,
            storage_sha=recovery.digest(self.conf),
            snapshot=lambda: self.table,
            recover=Mock(side_effect=GuardExceeded("parallel_recovery_unbound_cid")),
            retire=retire)
        retire.assert_not_called()
        self.assertEqual(rows[0]["state"], "refused", rows)
        self.assertTrue(self.claim.exists())

    def test_sweep_retires_live_startup_abort_shape_preserving_foreign_state(self):
        """The observed dead never-bound lease, end to end through the sweep.

        Same shape as the live PX claim: an active CID-null acquisition, spawn
        authorization, a failed bind and a startup abort under ``lease_id``, a
        stale heartbeat, the arm's own STOP, plus foreign state that must not
        be touched (a dot-named remap STOP for the same owner and another
        lease's still-present cidfile).
        """
        token = "fbd5e0db6d557443c94023c9"
        ident = "p1-agent-live-shape-" + token
        owner = dict(pid=121, fingerprint=[220, 320], cmdline_sha="e"*64)
        claim = self.make_claim(ident, owner)
        own = self.root/("STOP."+token)
        own.write_text(ident+"\n")
        foreign_stop = self.root/".remap-pilot.STOP"
        foreign_stop.write_text(ident+"\n")
        other = "idba-ud-1796595043641028446"
        foreign_cidfile = self.root/("pilot-"+other+".cid")
        lease.acquire(self.root, other, "pilot", cidfile=foreign_cidfile)
        foreign_cidfile.write_text("f"*64)
        for event in ({"event": "parallel_spawn_authorized"},
                      {"event": "bind_unavailable"},
                      {"event": "startup_abort", "detail": "binding_unavailable",
                       "late_cid": "absent", "late_cid_after_reap": "absent",
                       "launcher_alive": False,
                       "lease_state": "active_unreleased",
                       "reason": "binding_unavailable"}):
            lease.append(self.root, {"schema": lease.SCHEMA, "lease_id": ident,
                                     "owner": ident, "cid": None, **event})
        real = retirement.retire_unbound

        def injected(root, **kw):
            kw.update(namespace=lambda env, graphroot: graphroot,
                      list_containers=lambda env: [],
                      references=lambda needles: [],
                      probe=lambda pid: pid not in self.table)
            return real(root, **kw)

        rows = sweep.sweep(
            self.root, graphroot=GRAPHROOT,
            storage_sha=recovery.digest(self.conf),
            snapshot=lambda: self.table,
            recover=Mock(side_effect=GuardExceeded(
                "parallel_spawn_authority_unavailable")),
            retire=injected)
        self.assertEqual(rows[0]["state"], "retired", rows)
        self.assertFalse(claim.exists())
        self.assertFalse(own.exists())
        self.assertEqual(foreign_stop.read_text(), ident+"\n")
        self.assertEqual(foreign_cidfile.read_text(), "f"*64)
        closed = lease.latest(lease.events(self.root))[ident]
        self.assertEqual((closed["state"], closed["reason"], closed["cid"]),
                         ("reconciled", retirement.DEAD_REASON, None))
        self.assertEqual(len(closed["proof"]["startup_aborts"]), 1)

    def test_sweep_does_not_offer_bound_claim_to_retirement(self):
        lease.bind_cid(self.root, LEASE, "d"*64, pid=102, fingerprint=[201, 301])
        retire = Mock()
        rows = sweep.sweep(
            self.root, graphroot=GRAPHROOT,
            storage_sha=recovery.digest(self.conf),
            snapshot=lambda: self.table,
            recover=Mock(side_effect=GuardExceeded("parallel_recovery_task_present")),
            retire=retire)
        retire.assert_not_called()
        self.assertEqual(rows[0]["state"], "refused")

    def test_claim_digest_drift_refuses(self):
        self.release()
        self.refuse(claim_sha="e"*64)

    def test_global_stop_refuses(self):
        self.release()
        (self.root/"STOP").write_text("hold\n")
        self.refuse()

    def test_stop_armed_for_owner_refuses(self):
        self.release()
        (self.root/"STOP.0123456789ab").write_text(LEASE+"\n")
        self.refuse()

    def test_symlinked_owner_stop_refuses(self):
        self.release()
        target = self.root/"owner-stop"
        target.write_text(LEASE+"\n")
        (self.root/"STOP.0123456789ab").symlink_to(target)
        self.refuse()

    def test_symlinked_foreign_stop_refuses(self):
        self.release()
        target = self.root/"foreign-stop"
        target.write_text("someone-else\n")
        (self.root/"STOP.0123456789ab").symlink_to(target)
        self.refuse()

    def test_nonregular_stop_refuses(self):
        self.release()
        (self.root/"STOP.0123456789ab").mkdir()
        self.refuse()

    def test_recorded_cidfile_path_is_a_process_needle(self):
        self.release()
        cidfile = str(self.root/("pilot-"+LEASE+".cid"))
        observed = {}

        def references(needles):
            observed["needles"] = set(needles)
            return [999] if cidfile in needles else []

        with self.assertRaises(GuardExceeded):
            retirement.retire_released(
                self.root, **(self.kw | {"references": references}))
        self.assertIn(cidfile, observed["needles"])
        self.assertTrue(self.claim.exists())

    def test_sweep_default_retire_path(self):
        """The sweep's own default imports and runs the real retirement."""
        self.release()
        real = retirement.retire_released

        def injected(root, **kw):
            kw.update(namespace=lambda env, graphroot: graphroot,
                      list_containers=lambda env: [],
                      references=lambda needles: [],
                      probe=lambda pid: True)
            return real(root, **kw)

        with patch.object(retirement, "retire_released", injected):
            rows = sweep.sweep(
                self.root, graphroot=GRAPHROOT,
                storage_sha=recovery.digest(self.conf), snapshot=lambda: {},
                recover=Mock(side_effect=GuardExceeded(
                    "parallel_recovery_unbound_cid")))
        self.assertEqual(rows[0]["state"], "retired")
        self.assertFalse(self.claim.exists())
        self.assertTrue((self.root/"state/parallel-claim-retirement").is_dir())

    def test_live_peer_claim_is_preserved(self):
        self.release()
        peer_owner = dict(pid=103, fingerprint=[202, 302],
                          cmdline_sha="d"*64)
        peer = self.make_claim("peer", peer_owner)
        peer_bytes = peer.read_bytes()
        self.table[103] = dict(starttime=202, pid_ns=302)
        retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        self.assertEqual(peer.read_bytes(), peer_bytes)
        self.assertEqual(
            lease.latest(lease.events(self.root))["peer"]["state"], "active")

    def test_admission_failure_is_resolved_by_retirement(self):
        _, budget = resource_pool.read_budget(self.root)
        with self.assertRaises(GuardExceeded) as raised:
            resource_pool.active_claims(self.root, budget,
                                        snapshot=lambda: {})
        self.assertEqual(raised.exception.reason, "binding_unavailable")
        self.release()
        retirement.retire_released(self.root, **self.kw)
        self.assertEqual(resource_pool.active_claims(
            self.root, budget, snapshot=lambda: {}), [])

    def test_sweep_offers_unbound_release_to_retirement(self):
        self.release()
        archive = Path("/audit/retired")
        retire = Mock(return_value=archive)
        with self.subTest():
            rows = sweep.sweep(
                self.root, graphroot=GRAPHROOT,
                storage_sha=recovery.digest(self.conf), snapshot=lambda: {},
                recover=Mock(side_effect=GuardExceeded(
                    "parallel_recovery_unbound_cid")), retire=retire)
        self.assertEqual(rows, [{"state": "retired", "lease": LEASE,
                                 "archive": archive.name}])
        self.assertEqual(retire.call_args.kwargs["ident"], LEASE)


class ProcessReferenceScanTests(unittest.TestCase):
    def test_command_line_and_descriptor_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            first, second = proc/"10", proc/"11"
            (first/"fd").mkdir(parents=True)
            (second/"fd").mkdir(parents=True)
            (first/"cmdline").write_bytes(b"worker\0needle\0")
            (second/"cmdline").write_bytes(b"other\0")
            (second/"fd/3").symlink_to("/tmp/needle-output")
            self.assertEqual(retirement.process_references(
                ["needle"], root=proc, exclude=set()), [10, 11])
            self.assertEqual(retirement.process_references(
                ["needle"], root=proc, exclude={10, 11}), [])

    def test_zombie_with_unreadable_roster_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            entry = proc/"13"
            entry.mkdir()
            (entry/"cmdline").write_bytes(b"")
            (entry/"stat").write_text("13 (git) Z 12 13 13 0 -1 0")
            (entry/"fd").symlink_to("/missing")
            self.assertEqual(retirement.process_references(
                ["needle"], root=proc, exclude=set()), [])
            (entry/"stat").write_text("13 (git) S 12 13 13 0 -1 0")
            with self.assertRaises(GuardExceeded):
                retirement.process_references(["needle"], root=proc,
                                              exclude=set())

    def test_unreadable_roster_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            entry = proc/"12"
            entry.mkdir()
            (entry/"cmdline").write_bytes(b"")
            (entry/"fd").symlink_to("/missing")
            with self.assertRaises(GuardExceeded):
                retirement.process_references(["needle"], root=proc,
                                              exclude=set())


class StorageRunnerScanTests(unittest.TestCase):
    """Inside the storage runner, host tasks refuse their fd roster."""

    def make(self, proc, pid, uid_map, cmdline=b"host\0", state="S"):
        entry = proc/str(pid)
        entry.mkdir()
        (entry/"cmdline").write_bytes(cmdline)
        (entry/"stat").write_text(f"{pid} (x) {state} 1 {pid} {pid} 0 -1 0")
        (entry/"uid_map").write_text(uid_map)
        (entry/"fd").write_text("not a directory: the roster is refused")
        return entry

    def runner(self, proc):
        (proc/"self").mkdir()
        (proc/"self/uid_map").write_text("0 1001 1\n1 100000 65536\n")

    def test_host_task_is_matched_by_command_line_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            self.runner(proc)
            self.make(proc, 24, "0 4294967295 4294967295\n")
            self.assertEqual(retirement.process_references(["needle"], root=proc, exclude=set()), [])
            self.make(proc, 25, "0 4294967295 4294967295\n", cmdline=b"cat\0needle.cid\0")
            self.assertEqual(retirement.process_references(["needle"], root=proc, exclude=set()), [25])

    def test_runner_task_with_refused_roster_still_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            self.runner(proc)
            self.make(proc, 30, "0 1001 1\n1 100000 65536\n")
            with self.assertRaises(GuardExceeded):
                retirement.process_references(["needle"], root=proc, exclude=set())

    def test_other_namespace_or_unknown_map_fails_closed(self):
        for own, theirs in (("0 0 4294967295\n", "0 4294967295 4294967295\n"),
                            (None, "0 4294967295 4294967295\n"),
                            ("0 1001 1\n", "0 2002 1\n"),
                            ("0 1001 1\n", None)):
            with self.subTest(own=own, theirs=theirs), tempfile.TemporaryDirectory() as tmp:
                proc = Path(tmp)
                if own is not None:
                    (proc/"self").mkdir()
                    (proc/"self/uid_map").write_text(own)
                entry = self.make(proc, 40, theirs or "")
                if theirs is None:
                    (entry/"uid_map").unlink()
                with self.assertRaises(GuardExceeded):
                    retirement.process_references(["needle"], root=proc, exclude=set())

    def test_listed_roster_with_refused_links_as_the_kernel_does(self):
        """The kernel lists a host task's fd directory but refuses each readlink."""
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            self.runner(proc)
            host = self.make(proc, 24, "0 4294967295 4294967295\n")
            (host/"fd").unlink()
            (host/"fd").mkdir()
            (host/"fd/3").symlink_to("/tmp/needle-claim")
            inner = self.make(proc, 31, "0 1001 1\n1 100000 65536\n")
            (inner/"fd").unlink()
            (inner/"fd").mkdir()
            (inner/"fd/4").symlink_to("/tmp/needle-claim")
            real = os.readlink

            def readlink(path):
                if "/24/" in str(path):
                    raise PermissionError(13, "Permission denied")
                return real(path)
            with patch.object(retirement.os, "readlink", readlink):
                self.assertEqual(retirement.process_references(["needle"], root=proc, exclude=set()), [31])
                (proc/"self/uid_map").write_text("")
                with self.assertRaises(GuardExceeded):
                    retirement.process_references(["needle"], root=proc, exclude=set())
