"""Prospective pre-spawn authority is durable and legacy ambiguity stays blocked."""
from contextlib import ExitStack
from dataclasses import asdict
import errno
import fcntl
import hashlib
import json
import os
import select
import subprocess
import sys
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from fail_closed_guard import heartbeat, lease, parallel_recovery as recovery, resource_pool
from fail_closed_guard import parallel_spawn_permit as permit, p1_harness, watchdog
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting import ProfileUnavailable
from benchmarks.kernel_accounting.profile import ResourceProfile
from assembler_bench.exploratory_runtime import launch

GRAPHROOT = "/fixture/store"
PID_NS = os.stat("/proc/self/ns/pid").st_ino
OWNER = {"pid": 101, "fingerprint": [200, PID_NS], "cmdline_sha": "c"*64}
OBSERVER = {"pid": 111, "fingerprint": [211, PID_NS], "cmdline_sha": "e"*64}
CID = "a"*64


def ready():
    return {"ready": True, "identity_bound": True, "starttime": 1, "pid_ns": PID_NS}


def watchdog_event(at_utc):
    """One complete canonical watchdog-evidence record."""
    return {"schema": watchdog.SCHEMA, "action": "none", "at_utc": at_utc,
            "cid": None, "cid_source": None, "durable_start": None,
            "enforcement": "userspace_observed", "kernel_enforcement": False,
            "lease_state": "absent", "observations": {}, "process_group": None,
            "reason": "inspection_unavailable", "result": "fail_closed",
            "worker": None}


def torn_watchdog_line():
    """One recognized torn line: truncated canonical prefix + full record."""
    prefix = json.dumps(watchdog_event(1000.0), sort_keys=True)
    cut = prefix.find('"observations"') + 5
    suffix = json.dumps(watchdog_event(1010.0), sort_keys=True)
    return (prefix[:cut] + suffix + "\n").encode()


def observer_table(owner=OBSERVER):
    return {owner["pid"]: {"starttime": owner["fingerprint"][0],
                           "pid_ns": owner["fingerprint"][1],
                           "cmdline_sha": owner["cmdline_sha"]}}


def install_observer(root, graphroot=GRAPHROOT, owner=OBSERVER):
    """Write the exact ALIVE/capability pair for one process identity."""
    conf = Path(root)/"storage.conf"
    heartbeat.alive_path(root).write_text(json.dumps({
        "schema": heartbeat.ALIVE_SCHEMA, "at_utc": time.time(),
        "pid": owner["pid"], "fingerprint": owner["fingerprint"],
        "cmdline_sha": owner["cmdline_sha"], "graphroot": graphroot}))
    permit.capability_path(root).write_text(json.dumps({
        "schema": permit.CAPABILITY, "controller": owner, "graphroot": graphroot,
        "storage_sha256": recovery.digest(conf),
        "sources": permit._source_identity()}))


def observer_identity(pid, table=None):
    return OBSERVER if pid == OBSERVER["pid"] else OWNER


class PermitRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        self.request = Request("core:target", 1, ResourceProfile(10, 4*GIB, False))
        self.table = {}
        self.snapshot = lambda: {**self.table, **observer_table()}
        install_observer(self.root)
        self.slot = resource_pool.Slot(self.root, self.request, "target", "owner",
                                      readiness=ready, spawn_permit=True,
                                      snapshot=self.snapshot)
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            self.slot.__enter__()
        self.claim = self.slot.target
        self.row = self.slot.record
        self.marker = permit.directory(self.root)/(self.row["spawn_permit"]["permit_key"]+".json")
        self.cidfile = self.root/"target.cid"
        self.inspect = Mock(return_value=False)
        self.kw = dict(ident="target", claim_sha=recovery.digest(self.claim),
                       storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
                       snapshot=self.snapshot, probe=lambda p: p not in self.table,
                       inspect=self.inspect, namespace=lambda env, graphroot: graphroot,
                       wall=lambda: 2000, env={})
        self.crashed = False
        self.addCleanup(self.crash)

    def crash(self):
        # Simulate kernel release of the advisory lock, not Slot.__exit__.
        if not self.crashed:
            self.slot.claim_guard.__exit__(None, None, None)
            self.slot.claim_guard = None
            self.slot.barrier.__exit__(None, None, None)
            self.crashed = True

    def acquire(self):
        heartbeat.path(self.root, "target").write_text(json.dumps({
            "schema": heartbeat.SCHEMA, "lease": "target", "cid": None,
            "at_utc": 1000, "at_monotonic": 900, **OWNER}))
        lease.acquire(self.root, "target", "pilot", owner="owner", cidfile=self.cidfile)

    def authorize(self):
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            return self.slot.authorize_spawn()

    def recover(self, **kwargs):
        self.crash()
        return recovery.recover(self.root, **(self.kw | kwargs))

    def refuse(self, **kwargs):
        before = self.claim.read_bytes()
        with self.assertRaises((GuardExceeded, OSError, ValueError)):
            self.recover(**kwargs)
        self.assertEqual(self.claim.read_bytes(), before)
        self.inspect.assert_not_called()

    def peer(self):
        request = Request("core:peer", 1, ResourceProfile(10, 4*GIB, False))
        path = resource_pool._path(self.root, request.key)
        controller = {"pid": 102, "fingerprint": [201, 301], "cmdline_sha": "d"*64}
        resource_pool._create(path, {"schema": resource_pool.SCHEMA,
            "budget_sha256": self.budget, "request": asdict(request), "token": "peer",
            "lease_id": "peer", "lease_owner": "peer", "controller": controller})
        lease.acquire(self.root, "peer", "pilot", cid=CID)
        self.table[102] = {"starttime": 201, "pid_ns": 301}
        return path

    def replace_claim_inode(self):
        raw = self.claim.read_bytes()
        prior = self.root/"original-claim.json"
        self.claim.rename(prior)
        self.claim.write_bytes(raw)
        self.assertNotEqual(prior.stat().st_ino, self.claim.stat().st_ino)

    def test_byte_identical_replacement_cannot_authorize(self):
        self.acquire()
        self.replace_claim_inode()
        with self.assertRaisesRegex(GuardExceeded, "parallel_claim_identity_lost"):
            self.authorize()
        self.assertFalse(self.marker.exists())
        self.assertFalse(any(r.get("event") == "parallel_spawn_authorized"
                             for r in lease.events(self.root)))
        self.assertTrue(self.claim.exists())

    def test_inode_replaced_during_authorization_keeps_durable_refusal(self):
        self.acquire()
        authorize = permit.authorize

        def replaced(*args):
            result = authorize(*args)
            self.replace_claim_inode()
            return result

        with patch.object(permit, "authorize", side_effect=replaced):
            with self.assertRaisesRegex(GuardExceeded, "parallel_claim_identity_lost"):
                self.authorize()
        self.assertTrue(self.marker.is_file())
        self.assertTrue(self.claim.exists())
        self.assertTrue(any(r.get("event") == "parallel_spawn_authorized"
                            for r in lease.events(self.root)))

    def test_byte_identical_replacement_cannot_retire_at_exit(self):
        self.replace_claim_inode()
        try:
            with self.assertRaisesRegex(GuardExceeded, "parallel_claim_identity_lost"):
                self.slot.__exit__(None, None, None)
        finally:
            self.crashed = True
        self.assertTrue(self.claim.is_file())
        self.assertIsNone(self.slot.claim_fd)

    def test_recovery_refuses_inode_replacement_during_proof(self):
        self.acquire()
        before = lease.events(self.root)

        def replaced_snapshot():
            self.replace_claim_inode()
            return observer_table()

        with self.assertRaisesRegex(GuardExceeded, "parallel_claim_identity_lost"):
            self.recover(snapshot=replaced_snapshot)
        self.assertTrue(self.claim.is_file())
        self.assertEqual(lease.events(self.root), before)
        self.assertFalse((self.root/"state"/"parallel-claim-recovery").exists())

    def test_missing_compatible_watchdog_refuses(self):
        self.acquire()
        permit.capability_path(self.root).unlink()
        self.refuse()

    def test_observer_replaced_after_admission_cannot_authorize(self):
        self.acquire()
        other = {"pid": 112, "fingerprint": [212, PID_NS], "cmdline_sha": "f"*64}
        install_observer(self.root, owner=other)
        with self.assertRaises(GuardExceeded):
            self.authorize()
        self.assertFalse(self.marker.exists())
        self.assertFalse(any(r.get("event") == "parallel_spawn_authorized"
                             for r in lease.events(self.root)))

    def test_valid_new_observer_after_admission_refused_by_digest(self):
        self.acquire()
        other = {"pid": 112, "fingerprint": [212, PID_NS], "cmdline_sha": "f"*64}
        self.table.update(observer_table(other))
        install_observer(self.root, owner=other)
        # Both observers really are live in the fixture and the new pair
        # is internally valid. Only its mismatch with the admitted digest
        # can refuse authority here.
        with patch.object(heartbeat, "identity", side_effect=lambda pid, table=None:
                          other if pid == other["pid"] else observer_identity(pid, table)):
            valid = permit.require_live_capability(self.root, snapshot=self.snapshot,
                                                   controller_pid_ns=PID_NS)
            self.assertNotEqual(valid, self.slot.capability)
            with self.assertRaisesRegex(GuardExceeded, "parallel_spawn_authority_unavailable"):
                self.slot.authorize_spawn()
        self.assertFalse(self.marker.exists())
        self.assertFalse(any(r.get("event") == "parallel_spawn_authorized"
                             for r in lease.events(self.root)))

    def test_global_boundary_refuses(self):
        self.acquire()
        (self.root/"STOP").touch()
        self.refuse()

    def test_controller_lock_refuses_even_with_incorrect_dead_snapshot(self):
        self.acquire()
        with self.assertRaisesRegex(GuardExceeded, "parallel_claim_controller_locked"):
            recovery.recover(self.root, **self.kw)
        self.assertTrue(self.claim.exists())
        self.assertEqual(lease.latest(lease.events(self.root))["target"]["state"], "active")

    def test_never_acquired_and_live_peer_remain_distinct(self):
        peer = self.peer()
        before = peer.read_bytes()
        events = lease.events(self.root)
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        self.assertEqual(peer.read_bytes(), before)
        self.assertEqual(lease.events(self.root), events)
        outcome = json.loads((archive/"lease-outcome.json").read_bytes())
        self.assertEqual(outcome, {"state": "never_acquired", "closed_lease": None})
        report = json.loads((archive/"recovery.json").read_bytes())
        self.assertFalse(report["scientific_attempt"])
        self.assertTrue(report["proof"]["permit_absent"])
        self.inspect.assert_not_called()

    def test_initial_unbound_lease_recovers_only_without_authority(self):
        self.acquire()
        peer = self.peer()
        prior = peer.read_bytes()
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        self.assertEqual(peer.read_bytes(), prior)
        current = lease.latest(lease.events(self.root))
        self.assertEqual(current["peer"]["cid"], CID)
        self.assertEqual(current["target"]["state"], "reconciled")
        self.assertIsNone(current["target"]["cid"])
        self.assertEqual(current["target"]["proof"]["method"], "parallel_spawn_authority_absent")
        self.assertEqual(json.loads((archive/"lease-outcome.json").read_bytes())["closed_lease"],
                         current["target"])
        self.inspect.assert_not_called()
        self.assertTrue(permit.released_proof(self.root, "target",
            storage_sha=self.kw["storage_sha"], graphroot=GRAPHROOT))
        from fail_closed_guard import watchdog
        with patch.object(watchdog, "verify_namespace", return_value=GRAPHROOT), \
                patch.object(watchdog.heartbeat, "withdraw") as withdraw, \
                patch.object(watchdog.heartbeat, "advertise") as advertise:
            result = watchdog.check_once(self.root, "target", storage_conf=self.conf, graphroot=GRAPHROOT)
        self.assertEqual(result["reason"], "pre_spawn_lease_released_before_observation")
        withdraw.assert_not_called()
        advertise.assert_not_called()

    def test_tampered_recovery_archive_is_not_neutral_watchdog_evidence(self):
        self.acquire()
        archive = self.recover()
        self.assertTrue(permit.released_proof(self.root, "target",
            storage_sha=self.kw["storage_sha"], graphroot=GRAPHROOT))
        path = archive/"recovery.json"
        path.write_bytes(path.read_bytes()+b" ")
        self.assertFalse(permit.released_proof(self.root, "target",
            storage_sha=self.kw["storage_sha"], graphroot=GRAPHROOT))

    def test_authorized_unbound_never_recovers_even_if_marker_deleted(self):
        self.acquire()
        self.assertEqual(self.authorize(), self.marker)
        raw = self.marker.read_bytes()
        doc = json.loads(raw)
        self.assertEqual(doc["schema"], permit.SCHEMA)
        self.assertEqual(doc["claim_sha256"], self.kw["claim_sha"])
        audits = [r for r in lease.events(self.root) if r.get("event") == "parallel_spawn_authorized"]
        self.assertEqual(len(audits), 1)
        self.assertEqual(audits[0]["permit_sha256"], permit.digest(raw))
        self.refuse()
        self.marker.unlink()
        self.refuse()

    def test_failed_audit_retains_marker_and_prevents_recovery(self):
        self.acquire()
        with patch.object(lease, "append", side_effect=OSError(errno.ENOSPC, "fixture full")):
            with self.assertRaises(OSError):
                self.authorize()
        self.assertTrue(self.marker.is_file())
        self.refuse()

    def test_marker_survives_lost_journal_audit(self):
        self.acquire()
        prior = lease.path(self.root).read_bytes()
        self.authorize()
        lease.path(self.root).write_bytes(prior)
        self.refuse()

    def test_namespace_replacement_and_torn_journal_refused(self):
        self.acquire()
        old = permit.directory(self.root)
        old.rename(old.with_name("prior-namespace"))
        permit._namespace(self.root, create=True)
        self.refuse()

    def test_journal_replacement_or_torn_tail_refused(self):
        self.acquire()
        path = lease.path(self.root)
        raw = path.read_bytes()
        path.rename(path.with_suffix(".prior"))
        path.write_bytes(raw)
        self.refuse()

    def test_invalidated_watchdog_frontier_cannot_authorize(self):
        # The lease binds an exact frontier of the watchdog evidence journal.
        # A later replacement that is not the quarantine normalization leaves
        # that frontier unreadable, so the arm could never be observed. Spawn
        # authority is durable: it must not be published for such a frontier.
        watchdog.append_evidence(self.root, watchdog_event(1000.0))
        self.acquire()
        journal = watchdog.evidence_path(self.root)
        bound = lease.events(self.root)[0]["watchdog_acquisition_frontier"]
        self.assertEqual(bound["bytes"], len(journal.read_bytes()))
        # Real offline repair shape: exclusive flock, then os.replace with a
        # journal that is not the quarantine rewrite of the bound bytes.
        fd = os.open(journal, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            replacement = journal.with_name("replacement.tmp")
            replacement.write_text(
                json.dumps(watchdog_event(2000.0), sort_keys=True) + "\n")
            os.replace(replacement, journal)
        finally:
            os.close(fd)
        with self.assertRaises(GuardExceeded):
            self.authorize()
        self.assertFalse(self.marker.exists())

    def test_repair_cannot_replace_frontier_between_proof_and_permit(self):
        # Proving the frontier and publishing the permit must be one locked
        # step: a repair that replaces the journal after the proof would
        # durably authorize an arm whose evidence can never be read back.
        watchdog.append_evidence(self.root, watchdog_event(1000.0))
        self.acquire()
        journal = watchdog.evidence_path(self.root)
        real_create = resource_pool._create
        state = {}
        workers = []

        def create_during_repair(path, row):
            finished = threading.Event()
            go = threading.Event()

            def repair():
                go.wait(10)
                fd = os.open(journal, os.O_RDWR)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    replacement = journal.with_name("replacement.tmp")
                    replacement.write_text(
                        json.dumps(watchdog_event(2000.0), sort_keys=True) + "\n")
                    os.replace(replacement, journal)
                finally:
                    os.close(fd)
                finished.set()

            worker = threading.Thread(target=repair)
            worker.start()
            workers.append((worker, finished))
            # The permit is published under the same shared flock the repair
            # needs, so this nonblocking probe must fail before ``go`` lets
            # the repair run. It is deterministic, not a timing race.
            probe = os.open(journal, os.O_RDWR)
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                state["serialized"] = True
            else:
                state["serialized"] = False
                fcntl.flock(probe, fcntl.LOCK_UN)
            finally:
                os.close(probe)
                go.set()
            if not state["serialized"]:
                # Let the repair finish so the permit below is genuinely
                # bound to a superseded frontier; that is the failure.
                self.assertTrue(finished.wait(10))
            return real_create(path, row)

        with patch.object(resource_pool, "_create", create_during_repair):
            self.assertEqual(self.authorize(), self.marker)
        for worker, finished in workers:
            worker.join(30)
            self.assertFalse(worker.is_alive())
            self.assertTrue(finished.is_set())
        self.assertTrue(
            state["serialized"],
            "repair replaced the journal before the permit was durable")

    def test_quarantine_replacement_keeps_frontier_authorizable(self):
        # The offline quarantine rewrite drops only a recognized torn prefix.
        # A frontier bound before it must stay valid through the recorded
        # logical digest, or a healthy journal would lose the arm forever.
        from scripts import quarantine_torn_watchdog_lines as quarantine
        watchdog.evidence_path(self.root).write_bytes(torn_watchdog_line())
        self.acquire()
        report = quarantine.quarantine(self.root,
                                       backup_dir=self.root/"backup",
                                       apply=True)
        self.assertTrue(report["applied"])
        self.assertEqual(self.authorize(), self.marker)

    def test_torn_json_refused(self):
        self.acquire()
        with lease.path(self.root).open("ab") as f:
            f.write(b'{"schema":')
        self.refuse()

    def test_non_utf8_lease_journal_is_one_guard_refusal(self):
        self.acquire()
        with lease.path(self.root).open("ab") as f:
            f.write(b'{"schema": "ivanka.worker-lease.v1", "note": "\xff"}\n')
        with self.assertRaises(GuardExceeded) as raised:
            permit._journal(self.root)
        self.assertEqual(raised.exception.reason, "journal_unreadable")

    def test_utf16_lease_journal_is_refused_by_both_readers(self):
        # json.loads(bytes) auto-detects a UTF-16 BOM, but the lease journal
        # is UTF-8 by contract. One authoritative reader must not accept a
        # row that the other classifies as journal damage.
        row = {"schema": lease.SCHEMA, "lease": "utf16", "owner": "utf16",
               "state": "active", "mode": "pilot", "cid": CID, "pid": None,
               "at_utc": 1000.0}
        lease.path(self.root).write_bytes(
            json.dumps(row, sort_keys=True).encode("utf-16") + b"\n")
        with self.assertRaises(GuardExceeded) as lease_error:
            lease.events(self.root)
        self.assertEqual(lease_error.exception.reason, "journal_unreadable")
        with self.assertRaises(GuardExceeded) as permit_error:
            permit._journal(self.root)
        self.assertEqual(permit_error.exception.reason, "journal_unreadable")

    def test_late_cidfile_and_heartbeat_bind_refused(self):
        self.acquire()
        self.cidfile.write_text(CID+"\n")
        self.refuse()
        self.cidfile.unlink()
        target = heartbeat.path(self.root, "target")
        row = json.loads(target.read_bytes())
        row["cid"] = CID
        target.write_text(json.dumps(row))
        self.refuse()

    def test_original_controller_present_refused(self):
        self.acquire()
        self.table[101] = dict(zip(("starttime", "pid_ns"), OWNER["fingerprint"]))
        self.refuse()
        self.table.clear()
        self.refuse(probe=lambda _pid: False)

    def test_reused_pid_with_incomplete_identity_refused(self):
        self.acquire()
        self.table[101] = {"starttime": 999, "pid_ns": 300,
                           "structural_unavailable": True}
        self.refuse()
        self.table[101] = {"starttime": 999}
        self.refuse()

    def test_unambiguous_reused_pid_reconciles(self):
        self.acquire()
        self.table[101] = {"starttime": 999, "pid_ns": 300}
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        current = lease.latest(lease.events(self.root))["target"]
        self.assertEqual(current["state"], "reconciled")
        self.assertIsNone(current["cid"])
        self.assertEqual(current["proof"]["method"], "parallel_spawn_authority_absent")
        self.assertFalse(json.loads((archive/"recovery.json").read_bytes())["scientific_attempt"])
        self.inspect.assert_not_called()

    def test_other_pid_same_kernel_fingerprint_refuses(self):
        self.acquire()
        self.table[909] = dict(zip(("starttime", "pid_ns"), OWNER["fingerprint"]))
        before = lease.events(self.root)
        claim = self.claim.read_bytes()
        with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_identity_present"):
            self.recover()
        self.assertEqual(self.claim.read_bytes(), claim)
        self.assertEqual(lease.events(self.root), before)
        self.inspect.assert_not_called()

    def test_legacy_unbound_remains_refused(self):
        self.acquire()
        row = dict(self.row)
        del row["spawn_permit"]
        self.claim.write_bytes(resource_pool.canonical(row))
        self.kw["claim_sha"] = recovery.digest(self.claim)
        self.crash()
        with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_unbound_cid"):
            recovery.recover(self.root, **self.kw)
        self.assertTrue(self.claim.exists())
        self.assertEqual(lease.latest(lease.events(self.root))["target"]["state"], "active")

    def test_recovery_after_interruption_does_not_duplicate_close(self):
        self.acquire()
        with patch.object(recovery.os, "rename", side_effect=OSError("interrupted archive")):
            with self.assertRaisesRegex(OSError, "interrupted archive"):
                self.recover()
        before = lease.events(self.root)
        self.assertEqual(lease.latest(before)["target"]["state"], "reconciled")
        self.assertTrue(self.claim.exists())
        self.recover()
        self.assertEqual(lease.events(self.root), before)
        self.assertFalse(self.claim.exists())

    def test_ordinary_exit_cannot_discard_authorized_claim_if_journal_lost(self):
        self.acquire()
        self.authorize()
        lease.path(self.root).write_bytes(b"")
        self.slot.__exit__(None, None, None)
        self.crashed = True
        self.assertTrue(self.claim.exists())
        self.assertTrue(self.marker.is_file())


class ClaimLifetimeTests(unittest.TestCase):
    def test_real_child_death_releases_exact_inode_lock(self):
        # A disposable fixture process, not a benchmark or a Podman worker.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()/"claim.json"
            path.write_text("{}")
            program = (
                "from fail_closed_guard.resource_pool import claim_lock; "
                "import sys, os; "
                "lock=claim_lock(sys.argv[1]); lock.__enter__(); "
                "print('locked', flush=True); sys.stdin.buffer.read(1); os._exit(17)"
            )
            with subprocess.Popen([sys.executable, "-c", program, str(path)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as child:
                try:
                    self.assertEqual(child.stdout.readline().strip(), "locked")
                    with self.assertRaisesRegex(GuardExceeded, "parallel_claim_controller_locked"):
                        with resource_pool.claim_lock(path):
                            self.fail("live controller's lock was acquired")
                    child.stdin.write("x")
                    child.stdin.flush()
                    self.assertEqual(child.wait(timeout=5), 17)
                    with resource_pool.claim_lock(path):
                        self.assertTrue(path.is_file())
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait(timeout=5)


    def fork_lifetime(self, *, execute):
        # Both children are isolated fixture processes. The controller exits
        # without Python cleanup, leaving the inherited open file description
        # alive only in its fork child. exec must honor O_CLOEXEC.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()/"claim.json"
            path.write_text("{}")
            program = """
import os, sys
from fail_closed_guard.resource_pool import claim_lock
lock = claim_lock(sys.argv[1])
fd = lock.__enter__()
if os.fork():
    os._exit(17)
if sys.argv[2] == "exec":
    code = "import sys; print('ready', flush=True); sys.stdin.buffer.read(1)"
    os.execv(sys.executable, [sys.executable, "-c", code])
print("ready", flush=True)
sys.stdin.buffer.read(1)
os._exit(0)
"""
            with subprocess.Popen([sys.executable, "-c", program, str(path),
                                   "exec" if execute else "fork"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as controller:
                try:
                    self.assertEqual(controller.wait(timeout=5), 17)
                    self.assertTrue(select.select([controller.stdout], [], [], 5)[0],
                                    "fixture descendant did not become ready")
                    self.assertEqual(controller.stdout.readline().strip(), "ready")
                    if execute:
                        with resource_pool.claim_lock(path):
                            self.assertTrue(path.is_file())
                    else:
                        with self.assertRaisesRegex(GuardExceeded,
                                                   "parallel_claim_controller_locked"):
                            with resource_pool.claim_lock(path):
                                self.fail("fork child still holds the claim")
                    controller.stdin.write("x")
                    controller.stdin.flush()
                    # EOF is delivered when the descendant exits. The
                    # original controller's exit alone is not sufficient.
                    self.assertTrue(select.select([controller.stdout], [], [], 5)[0],
                                    "fixture descendant did not exit")
                    self.assertEqual(controller.stdout.readline(), "")
                    with resource_pool.claim_lock(path):
                        self.assertTrue(path.is_file())
                finally:
                    controller.stdin.close()
                    if controller.poll() is None:
                        controller.kill()
                        controller.wait(timeout=5)

    def test_fork_child_retains_claim_lock_after_controller_death(self):
        self.fork_lifetime(execute=False)

    def test_exec_child_does_not_inherit_claim_lock(self):
        self.fork_lifetime(execute=True)


class ActualCrashBoundaryTests(unittest.TestCase):
    """Actual child exits, real /proc and flock; no benchmark or Podman."""
    def fixture(self, stage):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        conf = root/"storage.conf"
        conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        install_observer(root, owner=heartbeat.identity(os.getpid()))
        program = """
import os, sys
from pathlib import Path
from fail_closed_guard import resource_pool, heartbeat, lease
from fail_closed_guard.resource_budget import Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile
root, stage = Path(sys.argv[1]), sys.argv[2]
request = Request("core:crash", 1, ResourceProfile(10, 4*GIB, False))
slot = resource_pool.Slot(root, request, "crash", "owner",
    readiness=lambda: {"ready":True,"identity_bound":True,
        "pid_ns":os.stat("/proc/self/ns/pid").st_ino}, spawn_permit=True)
slot.__enter__()
if stage != "claim":
    heartbeat.Emitter(root, "crash").before_spawn()
    lease.acquire(root, "crash", "pilot", owner="owner", cidfile=root/"crash.cid")
if stage == "authorized":
    slot.authorize_spawn()
print(slot.target, flush=True)
os._exit(17)
"""
        run = subprocess.run([sys.executable, "-c", program, str(root), stage],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 17, run.stderr)
        claim = Path(run.stdout.strip())
        row = json.loads(claim.read_bytes())
        self.assertFalse(Path("/proc", str(row["controller"]["pid"])).exists())
        # Capability from this live fixture process, only namespace check
        # mocked. The live observer daemon is not started or modified.
        from fail_closed_guard import store
        with patch.object(store, "verify_namespace", return_value=GRAPHROOT):
            permit.advertise_capability(root, storage_conf=conf,
                                        graphroot=GRAPHROOT, env={})
        inspect = Mock(return_value=False)
        args = dict(ident="crash", claim_sha=recovery.digest(claim),
                    storage_sha=recovery.digest(conf), graphroot=GRAPHROOT,
                    env={}, inspect=inspect, namespace=lambda env, graphroot: graphroot,
                    wall=lambda: time.time()+31)
        return root, claim, args, inspect

    def recover_with_real_identity(self, stage):
        # Linux starttime is tick-granular: independent processes in the
        # same PID namespace can legitimately have identical two-field
        # fingerprints. The guard conservatively refuses such ambiguity,
        # even when the exact child PID is gone. Observe that real refusal
        # rather than assuming all host workloads have unique start ticks.
        from fail_closed_guard import proc
        for _ in range(3):
            root, claim, args, inspect = self.fixture(stage)
            raw = claim.read_bytes()
            controller = json.loads(raw)["controller"]
            before = lease.events(root)
            collisions = []

            def snapshot(controller=controller, collisions=collisions):
                table = proc.snapshot()
                collisions.extend(pid for pid, item in table.items()
                                  if pid != controller["pid"]
                                  and [item.get("starttime"), item.get("pid_ns")]
                                  == controller["fingerprint"])
                return table

            try:
                archive = recovery.recover(root, snapshot=snapshot, **args)
            except GuardExceeded as exc:
                if exc.reason != "parallel_recovery_identity_present":
                    raise
                self.assertTrue(collisions, "refusal needs observed kernel collision")
                self.assertEqual(claim.read_bytes(), raw)
                self.assertEqual(lease.events(root), before)
                inspect.assert_not_called()
                continue
            return root, claim, args, inspect, archive
        # Each attempt independently proved a real ambiguity and preserved
        # state. The deterministic fixture tests also require successful
        # recovery when the fingerprint is unambiguous.
        return None

    def test_actual_controller_death_before_acquire(self):
        result = self.recover_with_real_identity("claim")
        if result is None:
            return
        root, claim, args, inspect, archive = result
        self.assertFalse(claim.exists())
        self.assertEqual(json.loads((archive/"lease-outcome.json").read_bytes())["state"],
                         "never_acquired")
        self.assertNotIn("crash", lease.latest(lease.events(root)))
        inspect.assert_not_called()

    def test_actual_controller_death_before_authority(self):
        result = self.recover_with_real_identity("acquired")
        if result is None:
            return
        root, claim, args, inspect, archive = result
        self.assertFalse(claim.exists())
        row = lease.latest(lease.events(root))["crash"]
        self.assertEqual(row["state"], "reconciled")
        self.assertIsNone(row["cid"])
        self.assertTrue(permit.released_proof(root, "crash", storage_sha=args["storage_sha"],
                                              graphroot=GRAPHROOT))
        inspect.assert_not_called()

    def test_actual_controller_death_after_authority_refuses(self):
        root, claim, args, inspect = self.fixture("authorized")
        before = lease.events(root)
        with self.assertRaisesRegex(GuardExceeded, "parallel_recovery_spawn_authorized"):
            recovery.recover(root, **args)
        self.assertTrue(claim.exists())
        self.assertEqual(lease.events(root), before)
        inspect.assert_not_called()


class WatchdogCapabilityTests(unittest.TestCase):
    def test_capability_binds_live_exact_source_and_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            conf = root/"storage.conf"
            conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
            from fail_closed_guard import store
            with patch.object(store, "verify_namespace", return_value=GRAPHROOT), \
                    patch.object(heartbeat, "identity", return_value=OWNER):
                row = permit.advertise_capability(root, storage_conf=conf, graphroot=GRAPHROOT, env={})
                sha = recovery.digest(conf)
                self.assertEqual(permit.require_capability(root, sha, GRAPHROOT, snapshot=lambda: {}),
                                 recovery.digest(permit.capability_path(root)))
                with self.assertRaises(GuardExceeded):
                    permit.require_capability(root, sha, "other", snapshot=lambda: {})
                with self.assertRaises(GuardExceeded):
                    permit.require_capability(root, sha, GRAPHROOT, snapshot=lambda: {},
                                              controller_pid_ns=301)
                row["sources"]["watchdog.py"] = "0"*64
                permit.capability_path(root).write_text(json.dumps(row))
                with self.assertRaises(GuardExceeded):
                    permit.require_capability(root, sha, GRAPHROOT, snapshot=lambda: {})
            with patch.object(heartbeat, "identity", side_effect=GuardExceeded("binding_unavailable")):
                row["sources"] = permit._source_identity()
                permit.capability_path(root).write_text(json.dumps(row))
                with self.assertRaises(GuardExceeded):
                    permit.require_capability(root, sha, GRAPHROOT, snapshot=lambda: {})


class AdmissionCapabilityTests(unittest.TestCase):
    """An old or mismatched observer is refused before a claim is published."""

    def root(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root/"storage.conf").write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        return root

    def slot(self, root):
        return resource_pool.Slot(
            root, Request("core:admit", 1, ResourceProfile(10, 4*GIB, False)),
            "admit", "owner", readiness=ready, spawn_permit=True,
            snapshot=observer_table)

    def refuse(self, root):
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            with self.assertRaises(GuardExceeded):
                with self.slot(root):
                    self.fail("old or mismatched observer admitted")
        self.assertFalse(any(resource_pool._directory(root).iterdir()))

    def test_legacy_observer_without_capability_refuses_before_claim(self):
        root = self.root()
        # Legacy readiness: a valid live ALIVE record but no source capability.
        heartbeat.alive_path(root).write_text(json.dumps({
            "schema": heartbeat.ALIVE_SCHEMA, "at_utc": time.time(),
            "pid": OBSERVER["pid"], "fingerprint": OBSERVER["fingerprint"],
            "cmdline_sha": OBSERVER["cmdline_sha"], "graphroot": GRAPHROOT}))
        self.refuse(root)

    def test_capability_from_other_live_observer_refuses_before_claim(self):
        root = self.root()
        install_observer(root)
        row = json.loads(permit.capability_path(root).read_bytes())
        row["controller"] = {"pid": 112, "fingerprint": [212, PID_NS],
                             "cmdline_sha": "f"*64}
        permit.capability_path(root).write_text(json.dumps(row))
        self.refuse(root)


    def live_pair(self, root):
        install_observer(root)
        other = {"pid": 112, "fingerprint": [212, PID_NS], "cmdline_sha": "f"*64}
        table = {**observer_table(), **observer_table(other)}
        row = json.loads(permit.capability_path(root).read_bytes())
        row["controller"] = other
        permit.capability_path(root).write_text(json.dumps(row))
        return other, lambda: table

    def test_distinct_individually_live_observers_refused(self):
        root = self.root()
        other, snapshot = self.live_pair(root)
        self.assertEqual(heartbeat.read_alive(root, snapshot=snapshot)["pid"], OBSERVER["pid"])
        pin = permit.require_capability(root, recovery.digest(root/"storage.conf"),
                                       GRAPHROOT, snapshot=snapshot, controller_pid_ns=PID_NS)
        self.assertEqual(pin, recovery.digest(permit.capability_path(root)))
        self.assertNotEqual(other["pid"], OBSERVER["pid"])
        with self.assertRaisesRegex(GuardExceeded, "parallel_spawn_authority_unavailable"):
            permit.require_live_capability(root, snapshot=snapshot, controller_pid_ns=PID_NS)

    def test_capability_replacement_after_verification_refused(self):
        root = self.root()
        _, snapshot = self.live_pair(root)
        verify = permit.require_capability

        def swapped(*args, **kwargs):
            result = verify(*args, **kwargs)
            # The previously verified capability named the OTHER live
            # observer. The subsequent read must not authenticate this one.
            install_observer(root)
            self.assertNotEqual(result, recovery.digest(permit.capability_path(root)))
            return result

        with patch.object(permit, "require_capability", side_effect=swapped):
            with self.assertRaisesRegex(GuardExceeded, "parallel_spawn_authority_unavailable"):
                permit.require_live_capability(root, snapshot=snapshot, controller_pid_ns=PID_NS)

    def test_readiness_withdrawn_during_capability_verification_refused(self):
        root = self.root()
        install_observer(root)
        verify = permit.require_capability

        def withdrawn(*args, **kwargs):
            result = verify(*args, **kwargs)
            heartbeat.withdraw(root, reason="fixture")
            return result

        with patch.object(permit, "require_capability", side_effect=withdrawn):
            with self.assertRaises(GuardExceeded):
                permit.require_live_capability(root, snapshot=observer_table, controller_pid_ns=PID_NS)



    def test_same_observer_readiness_refresh_is_allowed(self):
        root = self.root()
        install_observer(root)
        verify = permit.require_capability

        def refreshed(*args, **kwargs):
            result = verify(*args, **kwargs)
            alive = heartbeat.read_alive(root, snapshot=observer_table)
            alive["at_utc"] = time.time()
            heartbeat._write(heartbeat.alive_path(root), alive)
            return result

        with patch.object(permit, "require_capability", side_effect=refreshed):
            self.assertEqual(permit.require_live_capability(
                root, snapshot=observer_table, controller_pid_ns=PID_NS),
                recovery.digest(permit.capability_path(root)))


class P1ReservationRecoveryTests(unittest.TestCase):
    """Exact new P1 reservations; no scan or cleanup of unrelated peers."""

    def setUp(self):
        from fail_closed_guard import parallel_p1_reservation as reservation
        self.reservation = reservation
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.conf = self.root/"storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        self.stop_token = "a"*24
        self.ident = "p1-owner-"+self.stop_token
        install_observer(self.root)
        self.slot = resource_pool.Slot(self.root,
            Request("core:p1", 1, ResourceProfile(10, 4*GIB, False)),
            self.ident, "owner", readiness=ready, spawn_permit=True,
            p1_stop_token=self.stop_token, snapshot=observer_table)
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            self.slot.__enter__()
        self.claim = self.slot.target
        self.row = self.slot.record
        self.names = reservation.paths(self.root, self.row)
        self.inspect = Mock(return_value=False)
        self.args = dict(ident=self.ident, claim_sha=recovery.digest(self.claim),
            storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
            snapshot=observer_table, probe=lambda pid: True, inspect=self.inspect,
            namespace=lambda env, graphroot: graphroot, wall=lambda: 2000, env={})
        self.addCleanup(self.crash)

    def crash(self):
        if self.slot.claim_guard is not None:
            self.slot.claim_guard.__exit__(None, None, None)
            self.slot.claim_guard = None
            self.slot.barrier.__exit__(None, None, None)

    def arm(self):
        from fail_closed_guard import stop
        stop.ensure_armed(self.names["stop"], "owner")

    def reserve(self):
        self.arm()
        self.assertEqual(self.reservation.reserve(self.root, self.row),
                         str(self.names["cidfile"]))

    def acquire(self):
        self.reserve()
        heartbeat.path(self.root, self.ident).write_text(json.dumps({
            "schema": heartbeat.SCHEMA, "lease": self.ident, "cid": None,
            "at_utc": 1000, "at_monotonic": 900, **OWNER}))
        lease.acquire(self.root, self.ident, "pilot", owner="owner",
                      cidfile=self.names["cidfile"])

    def recover(self):
        self.crash()
        return recovery.recover(self.root, **self.args)

    def report(self, archive):
        return json.loads((archive/"recovery.json").read_bytes())

    def refuse(self):
        claim = self.claim.read_bytes()
        history = lease.events(self.root)
        with self.assertRaises(GuardExceeded):
            self.recover()
        self.assertEqual(self.claim.read_bytes(), claim)
        self.assertEqual(lease.events(self.root), history)
        self.inspect.assert_not_called()

    def test_claim_before_any_reservation(self):
        archive = self.recover()
        observed = self.report(archive)["p1_reservations"]
        self.assertIsNone(observed["stop"])
        self.assertIsNone(observed["pinned"])
        self.assertTrue(observed["cidfile_absent"])
        self.assertFalse(self.claim.exists())
        self.assertNotIn(self.ident, lease.latest(lease.events(self.root)))

    def test_stop_before_pin_archives_only_owned_stop(self):
        self.arm()
        peer = self.root/("STOP."+"b"*24)
        peer.write_bytes(b"peer\n")
        archive = self.recover()
        self.assertEqual((archive/self.names["stop"].name).read_bytes(), b"owner\n")
        self.assertFalse(self.names["stop"].exists())
        self.assertEqual(peer.read_bytes(), b"peer\n")
        self.assertIsNone(self.report(archive)["p1_reservations"]["pinned"])

    def exit_slot(self):
        result = self.slot.__exit__(None, None, None)
        self.slot.claim_guard = None
        self.slot.barrier = None
        return result

    def test_retired_never_leased_claim_archives_owned_stop(self):
        self.arm()
        peer = self.root/("STOP."+"b"*24)
        peer.write_bytes(b"peer\n")
        raw = self.names["stop"].read_bytes()
        self.assertFalse(self.exit_slot())
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.names["stop"].exists())
        self.assertEqual(peer.read_bytes(), b"peer\n")
        base = self.root/"state"/"parallel-pre-spawn-stop-retirement"
        [archive] = list(base.iterdir())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["schema"], self.reservation.UNBOUND_STOP_SCHEMA)
        self.assertTrue(record["lease_absent"])
        self.assertEqual(record["stop"]["sha256"],
                         hashlib.sha256(raw).hexdigest())
        self.assertEqual((archive/self.names["stop"].name).read_bytes(), raw)

    def test_retired_never_leased_claim_keeps_foreign_stop(self):
        self.names["stop"].write_bytes(b"foreign\n")
        self.assertFalse(self.exit_slot())
        self.assertFalse(self.claim.exists())
        self.assertEqual(self.names["stop"].read_bytes(), b"foreign\n")
        self.assertFalse(
            (self.root/"state"/"parallel-pre-spawn-stop-retirement").exists())

    def test_unbound_stop_retirement_failure_keeps_claim_for_retry(self):
        self.arm()
        raw = self.names["stop"].read_bytes()
        with patch.object(self.reservation, "retire_unbound_stop",
                          side_effect=OSError("fixture archive failure")):
            self.assertFalse(self.exit_slot())
        # The claim is the only durable handle a later exact sweep can use to
        # retry the sentinel; it must not be dropped before the sentinel moves.
        self.assertTrue(self.claim.exists())
        self.assertEqual(self.names["stop"].read_bytes(), raw)
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.names["stop"].exists())
        self.assertEqual((archive/self.names["stop"].name).read_bytes(), raw)

    def test_unreadable_stop_is_quarantined_before_claim_retirement(self):
        if os.geteuid() == 0:
            self.skipTest("root can read a mode-000 sentinel")
        self.arm()
        raw = self.names["stop"].read_bytes()
        info = self.names["stop"].lstat()
        os.chmod(self.names["stop"], 0)
        self.assertFalse(self.exit_slot())
        # The sentinel has no lease identity, so an unlinked claim would leave
        # it unreachable forever. Its exact identity is preserved instead.
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.names["stop"].exists())
        base = self.root/"state"/"parallel-pre-spawn-stop-retirement"
        [archive] = list(base.iterdir())
        record = json.loads((archive/"retirement.json").read_bytes())
        self.assertEqual(record["schema"],
                         self.reservation.UNREADABLE_STOP_SCHEMA)
        self.assertTrue(record["lease_absent"])
        self.assertEqual(record["stop"]["content"], "unreadable")
        self.assertEqual((record["stop"]["device"], record["stop"]["inode"]),
                         (info.st_dev, info.st_ino))
        moved = archive/self.names["stop"].name
        os.chmod(moved, 0o600)
        self.assertEqual(moved.read_bytes(), raw)

    def test_crashed_controller_unreadable_stop_quarantined_on_recovery(self):
        if os.geteuid() == 0:
            self.skipTest("root can read a mode-000 sentinel")
        self.arm()
        raw = self.names["stop"].read_bytes()
        info = self.names["stop"].lstat()
        os.chmod(self.names["stop"], 0)
        # A crashed controller never runs the clean-exit quarantine above.
        # Exact claim recovery holds the claim lock with spawn authority
        # absent, so it must quarantine the unreadable sentinel instead of
        # refusing forever and leaving the dead claim blocking admission.
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        self.assertFalse(self.names["stop"].exists())
        self.assertIsNone(self.report(archive)["p1_reservations"]["stop"])
        self.assertNotIn(self.ident, lease.latest(lease.events(self.root)))
        base = self.root/"state"/"parallel-pre-spawn-stop-retirement"
        [quarantine] = list(base.iterdir())
        record = json.loads((quarantine/"retirement.json").read_bytes())
        self.assertEqual(record["schema"],
                         self.reservation.UNREADABLE_STOP_SCHEMA)
        self.assertTrue(record["lease_absent"])
        self.assertEqual(record["stop"]["content"], "unreadable")
        self.assertEqual((record["stop"]["device"], record["stop"]["inode"]),
                         (info.st_dev, info.st_ino))
        moved = quarantine/self.names["stop"].name
        os.chmod(moved, 0o600)
        self.assertEqual(moved.read_bytes(), raw)

    def test_unreadable_stop_quarantine_failure_keeps_claim(self):
        self.arm()
        raw = self.names["stop"].read_bytes()
        original = self.reservation.read_exact

        def unreadable(path):
            if Path(path) == self.names["stop"]:
                raise GuardExceeded("fixture unreadable")
            return original(path)

        with patch.object(self.reservation, "read_exact",
                          side_effect=unreadable), \
                patch.object(self.reservation, "quarantine_unreadable_stop",
                             side_effect=OSError("fixture archive failure"),
                             create=True):
            self.assertFalse(self.exit_slot())
        self.assertTrue(self.claim.exists())
        self.assertEqual(self.names["stop"].read_bytes(), raw)

    def test_foreign_symlink_stop_stays_and_claim_retires(self):
        target = self.root/"foreign-stop"
        target.write_bytes(b"foreign\n")
        self.names["stop"].symlink_to(target)
        self.assertFalse(self.exit_slot())
        self.assertFalse(self.claim.exists())
        self.assertTrue(self.names["stop"].is_symlink())
        self.assertEqual(target.read_bytes(), b"foreign\n")
        self.assertFalse(
            (self.root/"state"/"parallel-pre-spawn-stop-retirement").exists())

    def test_active_lease_keeps_claim_and_stop(self):
        self.arm()
        self.acquire()
        self.assertFalse(self.slot.__exit__(None, None, None))
        self.assertTrue(self.claim.exists())
        self.assertTrue(self.names["stop"].exists())

    def test_pin_before_lease_keeps_tombstone_and_archives_bytes(self):
        self.reserve()
        raw = self.names["pinned"].read_bytes()
        peer = self.names["pinned"].parent/("b"*32+".pinned")
        peer.write_bytes(b"peer")
        archive = self.recover()
        record = self.report(archive)["p1_reservations"]
        import base64
        self.assertEqual(base64.b64decode(record["pinned"]["bytes_base64"]), raw)
        self.assertEqual(self.names["pinned"].read_bytes(), raw)
        self.assertEqual(peer.read_bytes(), b"peer")
        self.assertFalse(self.names["stop"].exists())
        self.assertFalse(self.claim.exists())
        self.assertNotIn(self.ident, lease.latest(lease.events(self.root)))

    def test_acquired_lease_archives_and_remains_neutral(self):
        self.acquire()
        archive = self.recover()
        record = self.report(archive)
        self.assertFalse(record["scientific_attempt"])
        self.assertTrue(record["p1_reservations"]["cidfile_absent"])
        self.assertEqual((archive/self.names["stop"].name).read_bytes(), b"owner\n")
        self.assertTrue(self.names["pinned"].is_file())
        self.assertTrue(permit.released_proof(self.root, self.ident,
            storage_sha=self.args["storage_sha"], graphroot=GRAPHROOT))
        self.names["pinned"].write_text("{}")
        self.assertFalse(permit.released_proof(self.root, self.ident,
            storage_sha=self.args["storage_sha"], graphroot=GRAPHROOT))

    def test_foreign_stop_refused(self):
        self.reserve()
        self.names["stop"].write_text("foreign\n")
        self.refuse()
        self.assertEqual(self.names["stop"].read_text(), "foreign\n")

    def test_missing_or_foreign_pin_after_acquire_refused(self):
        self.acquire()
        self.names["pinned"].unlink()
        self.refuse()
        self.names["pinned"].write_text("{}")
        self.refuse()

    def test_late_cid_or_symlink_refused(self):
        self.reserve()
        self.names["cidfile"].write_text(CID+"\n")
        self.refuse()
        self.names["cidfile"].unlink()
        target = self.root/"foreign-pin"
        target.write_bytes(self.names["pinned"].read_bytes())
        self.names["pinned"].unlink()
        self.names["pinned"].symlink_to(target)
        self.refuse()
        self.assertTrue(self.names["pinned"].is_symlink())

    def test_same_bytes_new_inode_during_proof_refused(self):
        self.acquire()
        pin = self.names["pinned"]
        original = pin.stat().st_ino
        raw = pin.read_bytes()
        original_namespace = self.args["namespace"]
        calls = 0

        def changed_namespace(env, graphroot):
            nonlocal calls
            calls += 1
            if calls == 2:
                prior = pin.with_suffix(".prior")
                pin.rename(prior)
                pin.write_bytes(raw)
                self.assertNotEqual(pin.stat().st_ino, original)
            return original_namespace(env, graphroot)

        self.args["namespace"] = changed_namespace
        self.refuse()
        self.assertEqual(pin.read_bytes(), raw)

    def test_interruption_after_stop_archive_is_recoverable(self):
        self.acquire()
        rename = os.rename

        def fail_claim(src, dst, *args, **kwargs):
            if Path(src) == self.claim:
                raise OSError("fixture interruption after STOP")
            return rename(src, dst, *args, **kwargs)

        with patch.object(recovery.os, "rename", side_effect=fail_claim):
            with self.assertRaisesRegex(OSError, "fixture interruption"):
                self.recover()
        self.assertTrue(self.claim.exists())
        self.assertFalse(self.names["stop"].exists())
        prior = lease.events(self.root)
        self.assertEqual(lease.latest(prior)[self.ident]["state"], "reconciled")
        self.assertTrue(permit.released_proof(self.root, self.ident,
            storage_sha=self.args["storage_sha"], graphroot=GRAPHROOT))
        archive = self.recover()
        self.assertFalse(self.claim.exists())
        self.assertEqual(lease.events(self.root), prior)
        self.assertIsNone(self.report(archive)["p1_reservations"]["stop"])
        self.assertTrue(self.names["pinned"].is_file())


class ActualObserverRestartTests(unittest.TestCase):
    """Actual CLI processes and /proc; a disposable store command stub only."""

    def test_restart_and_legacy_readiness_do_not_reuse_dead_capability(self):
        from fail_closed_guard import proc, watchdog_contract

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            graphroot = str(root/"store")
            conf = root/"storage.conf"
            conf.write_text('[storage]\ngraphroot = '+json.dumps(graphroot)+'\n')
            bin_dir = root/"bin"
            bin_dir.mkdir()
            # Refuse every command except the exact namespace query. In
            # particular no real Podman, container or shared store is used.
            stub = bin_dir/"podman"
            stub.write_text("#!/bin/sh\n"
                            "if [ \"$#\" = 3 ] && [ \"$1\" = info ] && "
                            "[ \"$2\" = --format ] && "
                            "[ \"$3\" = '{{.Store.GraphRoot}}' ]; then\n"
                            "  printf '%s\\n' \"$FIXTURE_GRAPHROOT\"; exit 0\n"
                            "fi\nexit 91\n")
            stub.chmod(0o700)
            repo = Path(__file__).resolve().parents[1]
            env = dict(os.environ, PATH=str(bin_dir)+os.pathsep+os.environ["PATH"],
                       PYTHONDONTWRITEBYTECODE="1",
                       PYTHONPATH=os.pathsep.join((str(repo), str(repo/"benchmarks"))),
                       FIXTURE_GRAPHROOT=graphroot)
            sha = recovery.digest(conf)
            capability = permit.capability_path(root)
            alive = heartbeat.alive_path(root)

            def wait_for(process, path, identity_key):
                deadline = time.monotonic()+15
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        self.fail("observer exited: "+str(process.communicate()[1]))
                    try:
                        row = json.loads(path.read_bytes())
                        observed = row if identity_key is None else row[identity_key]
                        if observed["pid"] == process.pid:
                            return row
                    except (OSError, ValueError, KeyError):
                        pass
                    time.sleep(.05)
                self.fail("observer did not publish exact live PID: "+str(path))

            def launch(legacy=False):
                if legacy:
                    program = """
import os, sys, time
from pathlib import Path
from fail_closed_guard import heartbeat
root, conf, graphroot = sys.argv[1:]
heartbeat.advertise(Path(root), storage_conf=conf, graphroot=graphroot, env=os.environ.copy())
time.sleep(60)
"""
                    argv = [sys.executable, "-c", program, str(root), str(conf), graphroot]
                else:
                    argv = [sys.executable, "-m", "fail_closed_guard.watchdog_cli",
                            "--root", str(root), "--storage-conf", str(conf),
                            "--graphroot", graphroot, "--interval", ".05"]
                return subprocess.Popen(argv, cwd=root, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

            def stop_process(process):
                if process.poll() is None:
                    process.terminate()
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate(timeout=5)

            def require():
                return permit.require_capability(root, sha, graphroot,
                    snapshot=proc.snapshot,
                    controller_pid_ns=Path("/proc/self/ns/pid").stat().st_ino)

            first = launch()
            try:
                one = wait_for(first, capability, "controller")
                wait_for(first, alive, None)
                original = require()
                self.assertEqual(original, recovery.digest(capability))
            finally:
                stop_process(first)
            # The stale capability bytes are retained, not rewritten into
            # false evidence of a new observer.
            self.assertEqual(recovery.digest(capability), original)
            with self.assertRaises(GuardExceeded):
                require()

            old = launch(legacy=True)
            try:
                wait_for(old, alive, None)
                self.assertTrue(watchdog_contract.require_watchdog_readiness(
                    alive, graphroot=graphroot, snapshot=proc.snapshot)["ready"])
                self.assertEqual(recovery.digest(capability), original)
                with self.assertRaises(GuardExceeded):
                    require()
            finally:
                stop_process(old)

            second = launch()
            try:
                two = wait_for(second, capability, "controller")
                wait_for(second, alive, None)
                self.assertNotEqual(two["controller"], one["controller"])
                self.assertNotEqual(require(), original)
            finally:
                stop_process(second)
            with self.assertRaises(GuardExceeded):
                require()


class SpawnOrderingTests(unittest.TestCase):
    def setup_root(self, root):
        (root/"storage.conf").write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        install_observer(root, owner=heartbeat.identity(os.getpid()))

    def assert_authorized(self, root):
        paths = list(resource_pool._directory(root).glob("*.json"))
        self.assertEqual(len(paths), 1)
        claim = json.loads(paths[0].read_bytes())
        marker = permit.directory(root)/(claim["spawn_permit"]["permit_key"]+".json")
        raw = marker.read_bytes()
        record = json.loads(raw)
        self.assertEqual(record["claim_sha256"], recovery.digest(paths[0]))
        history = permit.scoped(lease.events(root), claim["lease_id"])
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["state"], "active")
        self.assertEqual(history[1]["event"], "parallel_spawn_authorized")
        self.assertEqual(history[1]["permit_sha256"], permit.digest(raw))
        if "p1_reservation" in claim["spawn_permit"]:
            from fail_closed_guard import parallel_p1_reservation
            reservation = parallel_p1_reservation.observe(root, claim, history[0], require_stop=True)
            self.assertEqual(record["p1_reservations"], reservation)
            self.assertEqual(reservation["cidfile"], history[0]["cidfile"])
            self.assertTrue(reservation["cidfile_absent"])
            self.assertIsNotNone(reservation["pinned"])
            self.assertIsNotNone(reservation["stop"])
        else:
            self.assertNotIn("p1_reservations", record)

    def test_real_p1_parallel_harness_authorizes_before_spawn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.setup_root(root)
            request = Request("core:case", 1, ResourceProfile(10, 4*GIB, False))

            def spawn(cidfile, env, **kwargs):
                self.assert_authorized(root)
                raise ProfileUnavailable("fixture no Popen")

            with self.assertRaisesRegex(GuardExceeded, "resource_profile_unavailable"):
                p1_harness.run_prospective(owner="owner", lease_root=root,
                    stop_path=root/"STOP", disk_path=str(root), spawn=spawn,
                    env={}, watchdog_ready=ready, running=lambda: True, measure=lambda: True,
                    parallel_request=request)
            self.assertFalse(list(resource_pool._directory(root).iterdir()))
            self.assertEqual(len(list(permit.directory(root).glob("*.json"))), 2)
            self.assertEqual([r["state"] for r in lease.latest(lease.events(root)).values()], ["released"])

    def test_heartbeat_is_fresh_when_a_slow_acquisition_makes_the_lease_visible(self):
        # Dec 29: acquiring the lease reread the whole evidence journal on a
        # busy disk for over 30 s, so the heartbeat written before it was
        # already stale when the watchdog first saw the lease. Simulate that
        # delay inside acquisition and read the heartbeat at the instant the
        # active line is written, as the watchdog would.
        from fail_closed_guard import journal_append, watchdog_frontier
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp).resolve()
            self.setup_root(root)
            request = Request("core:case", 1, ResourceProfile(10, 4*GIB, False))
            real_mono, offset, seen = time.monotonic, [0.0], []
            stack.enter_context(patch("time.monotonic", lambda: real_mono() + offset[0]))
            real_cursor = watchdog_frontier._cursor

            def slow_cursor(*args, **kwargs):
                offset[0] += 2 * heartbeat.ALIVE_MAX_AGE
                return real_cursor(*args, **kwargs)

            real_append = journal_append.append

            def observed_append(target, payload):
                event = json.loads(payload)
                if event.get("state") == "active" and Path(target) == lease.path(root):
                    seen.append(watchdog.read_heartbeat(
                        heartbeat.path(root, event["lease"]), worker=event["lease"])["age_seconds"])
                return real_append(target, payload)

            stack.enter_context(patch.object(watchdog_frontier, "_cursor", slow_cursor))
            stack.enter_context(patch.object(journal_append, "append", observed_append))

            def spawn(cidfile, env, **kwargs):
                self.assert_authorized(root)
                raise ProfileUnavailable("fixture no Popen")

            with self.assertRaisesRegex(GuardExceeded, "resource_profile_unavailable"):
                p1_harness.run_prospective(owner="owner", lease_root=root,
                    stop_path=root/"STOP", disk_path=str(root), spawn=spawn,
                    env={}, watchdog_ready=ready, running=lambda: True, measure=lambda: True,
                    parallel_request=request)
            self.assertEqual(len(seen), 1)
            self.assertLess(seen[0], 1.0)

    def test_pre_lease_heartbeat_failure_archives_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.setup_root(root)
            request = Request("core:case", 1, ResourceProfile(10, 4*GIB, False))
            spawn = Mock()
            with patch.object(heartbeat.Emitter, "before_spawn",
                              side_effect=OSError("fixture heartbeat")):
                with self.assertRaisesRegex(GuardExceeded, "heartbeat_unavailable"):
                    p1_harness.run_prospective(
                        owner="owner", lease_root=root, stop_path=root/"STOP",
                        disk_path=str(root), spawn=spawn, env={},
                        watchdog_ready=ready, running=lambda: True,
                        measure=lambda: True, parallel_request=request)
            spawn.assert_not_called()
            self.assertFalse(list(resource_pool._directory(root).iterdir()))
            self.assertEqual(list(root.glob("STOP.*")), [])
            base = root/"state"/"parallel-pre-spawn-stop-retirement"
            self.assertEqual(len(list(base.iterdir())), 1)

    def test_real_px_parallel_launcher_authorizes_before_spawn(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp).resolve()
            self.setup_root(root)
            argv = ["podman", "run", "--cpus=10", "image"]
            request = Request("px:case", 3, ResourceProfile(10, 4*GIB, True))
            stack.enter_context(patch.dict(os.environ, {"WATCHDOG_ARMED": "1"}))
            stack.enter_context(patch.object(launch, "prepare", return_value=(
                root, {"image_store": str(root/"images")}, {}, {})))
            stack.enter_context(patch.object(launch, "bind_pilot", return_value=(argv, root/"pilot.cid")))
            stack.enter_context(patch.object(launch.job_temp, "job_temp_dir", return_value=root/"tmp"))
            stack.enter_context(patch.object(launch.watchdog_contract, "require_watchdog_readiness",
                                             return_value=ready()))

            def spawn(*args, **kwargs):
                self.assert_authorized(root)
                raise ProfileUnavailable("fixture no Popen")

            stack.enter_context(patch.object(launch, "measured_spawn", side_effect=spawn))
            with self.assertRaisesRegex(GuardExceeded, "resource_profile_unavailable"):
                launch.operate(None, None, "fixture", "pilot", argv, 0, parallel_request=request)
            self.assertFalse(list(resource_pool._directory(root).iterdir()))
            self.assertEqual(len(list(permit.directory(root).glob("*.json"))), 2)

    def px_spawn_failure(self, *, references, cid_written=False):
        """An authorized PX spawn that raises (e.g. ENOSPC) before any child."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.setup_root(root)
        argv = ["podman", "run", "--cpus=10", "image"]
        request = Request("px:case", 3, ResourceProfile(10, 4*GIB, True))
        cidfile = root/"pilot.cid"
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {"WATCHDOG_ARMED": "1"}))
            stack.enter_context(patch.object(launch, "prepare", return_value=(
                root, {"image_store": str(root/"images")}, {}, {})))
            stack.enter_context(patch.object(launch, "bind_pilot", return_value=(argv, cidfile)))
            stack.enter_context(patch.object(launch.job_temp, "job_temp_dir", return_value=root/"tmp"))
            stack.enter_context(patch.object(launch.watchdog_contract, "require_watchdog_readiness",
                                             return_value=ready()))
            from fail_closed_guard import parallel_retirement
            stack.enter_context(patch.object(parallel_retirement, "process_references",
                                             return_value=references))

            def spawn(*args, **kwargs):
                self.assert_authorized(root)
                if cid_written:
                    cidfile.write_text("0"*64)
                raise OSError(errno.ENOSPC, "fixture full")

            stack.enter_context(patch.object(launch, "measured_spawn", side_effect=spawn))
            with self.assertRaises(OSError):
                launch.operate(None, None, "fixture", "pilot", argv, 0, parallel_request=request)
        return root

    def test_px_spawn_failure_releases_lease_and_retires_claim(self):
        # Regression: an ENOSPC inside the spawn call after authorization once
        # stranded an active CID-null lease and its claim, which blocked every
        # later admission in the shared pool.
        root = self.px_spawn_failure(references=[])
        self.assertFalse(list(resource_pool._directory(root).iterdir()))
        (closed,) = lease.latest(lease.events(root)).values()
        self.assertEqual(closed["state"], "released")
        self.assertIsNone(closed["cid"])
        self.assertEqual(closed["proof"], {"method": "pre_spawn_abort", "reason": "spawn_failed",
                                           "stopped": True, "kernel_enforcement": False})

    def test_px_spawn_failure_keeps_lease_on_any_doubt(self):
        for kwargs in ({"references": [1234]}, {"references": [], "cid_written": True}):
            with self.subTest(**kwargs):
                root = self.px_spawn_failure(**kwargs)
                (current,) = lease.latest(lease.events(root)).values()
                self.assertEqual(current["state"], "active")
                self.assertEqual(len(list(resource_pool._directory(root).iterdir())), 1)

    def test_permit_write_failure_never_invokes_spawn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.setup_root(root)
            request = Request("core:case", 1, ResourceProfile(10, 4*GIB, False))
            original = resource_pool._create
            def create(path, row):
                if row.get("schema") == permit.SCHEMA:
                    raise OSError(errno.ENOSPC, "fixture full")
                return original(path, row)
            spawn = Mock()
            with patch.object(resource_pool, "_create", side_effect=create):
                with self.assertRaises(OSError):
                    p1_harness.run_prospective(owner="owner", lease_root=root,
                        stop_path=root/"STOP", disk_path=str(root), spawn=spawn,
                        env={}, watchdog_ready=ready, running=lambda: True,
                        measure=lambda: True, parallel_request=request)
            spawn.assert_not_called()
            self.assertEqual(len(list(resource_pool._directory(root).iterdir())), 1)
            self.assertEqual(len(list(permit.directory(root).glob("*.json"))), 1)
            self.assertEqual([r["state"] for r in lease.latest(lease.events(root)).values()], ["active"])


if __name__ == "__main__":
    unittest.main()
