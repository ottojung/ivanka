"""Slot-accounting invariants across the durable parallel pool's lifecycle.

The pool's unit of capacity is one durable claim, never an assembler name.
These tests state the accounting invariants once and check them after every
transition of a scenario that drives the real guard transactions over a
temporary root (only process and container observation is faked):

I1 no double booking: a lease identity has at most one claim, a claim lives
   only at the exact path of its request key, and the live core/background
   counts never exceed the configured capacity.
I2 exact release: a successful retirement removes exactly one claim, the
   exact archived bytes are the ones that were live, one owner closes the
   lease at most once, and a peer is never disturbed.
I3 revalidated binding: archived evidence names the digest of the claims,
   leases and sentinels it was built from, and a value read from disk is
   re-proved under the pool lock before it is used for a mutation.

The scenarios cover admission and ordinary exit, pre-spawn crash recovery
with a P1 STOP/CID reservation, and released-claim retirement. They are
hermetic: no Podman, benchmark, live pool or frozen artifact is touched.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from dataclasses import asdict
from unittest.mock import patch

from fail_closed_guard import (heartbeat, lease, parallel_recovery as recovery,
                               parallel_retirement as retirement, resource_pool)
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget, Request
from benchmarks.kernel_accounting.profile import ResourceProfile

from test_parallel_spawn_permit import (GRAPHROOT, OWNER, install_observer,
                                        observer_identity, observer_table,
                                        ready)

BUDGET = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB)


def snapshot(root):
    """Durable slot state: claims by lease, journal, and boundary sentinels.

    Claims use the same strict parser as admission, so a damaged roster entry
    is a guard refusal here instead of a permissive ad-hoc JSON read.
    """
    _, digest = resource_pool.read_budget(root)
    directory = resource_pool._directory(root)
    claims = {}
    for path in sorted(directory.iterdir()):
        row, _ = resource_pool._parse(path, digest)
        claims.setdefault(row["lease_id"], []).append((path, row))
    events = lease.events(root)
    return {"claims": claims, "events": events,
            "latest": lease.latest(events),
            "stops": sorted(path.name for path in Path(root).glob("STOP.*"))}


ARCHIVES = ("parallel-claim-retirement", "parallel-claim-recovery",
            "parallel-interrupted-retirement", "parallel-operator-retirement",
            "parallel-pre-spawn-stop-retirement",
            "parallel-stale-stop-retirement")


def archived_files(root):
    """Every file preserved by one of the durable archive transactions."""
    files = []
    for name in ARCHIVES:
        base = Path(root) / "state" / name
        if base.is_dir() and not base.is_symlink():
            files.extend(path for path in base.rglob("*") if path.is_file())
    return files


def assert_slot_invariants(test, root):
    """Check I1 and the durable half of I2 on one quiescent observation."""
    state = snapshot(root)
    budget, digest = resource_pool.read_budget(root)
    for ident, rows in state["claims"].items():
        test.assertEqual(len(rows), 1, f"two claims share lease {ident}")
        path, row = rows[0]
        test.assertEqual(path.name,
                         hashlib.sha256(row["request"]["key"].encode()).hexdigest()
                         + ".json", "claim path does not match its request key")
        test.assertEqual(row["lease_id"], ident)
        test.assertEqual(row["budget_sha256"], digest,
                         "claim names a different budget record")
        event = state["latest"].get(ident)
        if event is not None and event.get("state") not in lease.CLOSED:
            test.assertEqual(lease._owner_of(event), row["lease_owner"],
                             "open lease is owned by someone else than its claim")
    core = sum(row["request"]["priority"] in (0, 1, 2)
               for rows in state["claims"].values() for _, row in rows)
    background = sum(len(rows) for rows in state["claims"].values()) - core
    test.assertLessEqual(core, budget.core_slots, "core slots double-booked")
    test.assertLessEqual(background, budget.background_slots,
                         "background slots double-booked")
    # One lease is either live in the roster or archived, never both: that
    # would be a double release of the same reservation. A later admission may
    # reuse the request-key file name, so compare the lease identity recorded
    # in the archived bytes instead of the name alone.
    archived = {}
    for path in archived_files(root):
        try:
            row = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if isinstance(row, dict) and row.get("lease_id") is not None:
            archived.setdefault(row["lease_id"], []).append(path)
    for ident, rows in state["claims"].items():
        test.assertNotIn(ident, archived,
                         f"lease {ident} is both live and archived")
    # One owner closes a lease at most once, however often a transaction is
    # retried. Foreign closes remain append-only evidence and are ignored by
    # lease.latest, so only the matching owner close is required unique.
    closes = {}
    for event in state["events"]:
        ident = event.get("lease")
        if ident is None or event.get("state") not in lease.CLOSED:
            continue
        key = (ident, lease._owner_of(event))
        closes[key] = closes.get(key, 0) + 1
    for (ident, owner), count in closes.items():
        test.assertEqual(count, 1,
                         f"lease {ident} of {owner} closed {count} times")
    return state


class AdmissionAccountingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        (self.root / "storage.conf").write_text(
            '[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, BUDGET)

    def request(self, key, priority=1):
        return Request(key, priority,
                       ResourceProfile(10, 4 * GIB, priority == 3))

    def slot(self, key, ident, priority=1):
        return resource_pool.Slot(self.root, self.request(key, priority), ident,
                                  "owner-" + ident, readiness=ready)

    def test_admission_and_ordinary_exit_account_exactly_one_slot(self):
        before = assert_slot_invariants(self, self.root)
        self.assertEqual(before["claims"], {})
        slot = self.slot("core:one", "lease-one")
        slot.__enter__()
        try:
            during = assert_slot_invariants(self, self.root)
            self.assertEqual(set(during["claims"]), {"lease-one"})
        finally:
            slot.__exit__(None, None, None)
        after = assert_slot_invariants(self, self.root)
        self.assertEqual(after["claims"], {})
        self.assertEqual(after["events"], [])

    def test_concurrent_admissions_never_double_book_a_core_slot(self):
        """I1 under real interleaving: capacity is serialized, not raced."""
        admitted, refused, other = [], [], []
        hold = threading.Event()

        def admit(index):
            try:
                with self.slot(f"core:{index}", f"lease-{index}"):
                    admitted.append(index)
                    hold.wait(10)
            except GuardExceeded as exc:
                if exc.reason == "parallel_capacity_unavailable":
                    refused.append(index)
                else:
                    other.append((index, exc.reason))
            except BaseException as exc:  # recorded, never swallowed silently
                other.append((index, repr(exc)))

        workers = [threading.Thread(target=admit, args=(index,))
                   for index in range(8)]
        for worker in workers:
            worker.start()
        # The admitted arms keep their slots until every other thread has
        # been refused, so the durable roster must stay at exact capacity.
        deadline = time.monotonic() + 10
        while (len(admitted) < BUDGET.core_slots
               and not other and time.monotonic() < deadline):
            time.sleep(0.01)
        held = assert_slot_invariants(self, self.root)
        self.assertEqual(len(held["claims"]), BUDGET.core_slots)
        # Release the slots only once every other thread has been refused:
        # a thread still on its way in would otherwise take a freed slot.
        while (len(refused) < 8 - BUDGET.core_slots
               and not other and time.monotonic() < deadline):
            time.sleep(0.01)
        hold.set()
        for worker in workers:
            worker.join(30)
            self.assertFalse(worker.is_alive())
        self.assertEqual(other, [])
        self.assertEqual(len(set(admitted)), BUDGET.core_slots)
        self.assertEqual(len(refused), 8 - BUDGET.core_slots)
        self.assertEqual(assert_slot_invariants(self, self.root)["claims"], {})


class AdmissionPublicationAtomicityTests(unittest.TestCase):
    """A refused admission owns no durable claim afterwards.

    Admission publishes the claim before it owns the claim lock, because the
    lock is what makes later authority and retirement exact. A failure in that
    window used to leave a claim with no lease identity behind: every later
    admission counted it as live capacity, no retirement transaction could
    name it, and a retry of the same request failed on the existing file.
    """

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        (self.root / "storage.conf").write_text(
            '[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, BUDGET)
        install_observer(self.root)

    def slot(self, lease="rollback"):
        return resource_pool.Slot(
            self.root, Request("core:rollback", 1,
                               ResourceProfile(10, 4 * GIB, False)),
            lease, "owner", readiness=ready, spawn_permit=True,
            snapshot=observer_table)

    def test_claim_lock_conflict_rolls_back_the_published_claim(self):
        real_create = resource_pool._create
        held = []

        def create_and_hold(path, row):
            real_create(path, row)
            if Path(path).parent.name != "parallel-claims":
                return
            fd = os.open(path, os.O_RDONLY)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held.append(fd)

        try:
            with patch.object(resource_pool, "_create", create_and_hold), \
                    patch.object(heartbeat, "identity",
                                 side_effect=observer_identity):
                with self.assertRaises(GuardExceeded) as raised:
                    with self.slot():
                        self.fail("a locked claim was admitted")
        finally:
            for fd in held:
                os.close(fd)
        self.assertEqual(raised.exception.reason,
                         "parallel_claim_controller_locked")
        # No unusable reservation: the exact request is admissible again.
        self.assertEqual(assert_slot_invariants(self, self.root)["claims"], {})
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            with self.slot("retry") as slot:
                self.assertTrue(slot.target.is_file())
        self.assertEqual(assert_slot_invariants(self, self.root)["claims"], {})


class PreSpawnRecoveryAccountingTests(unittest.TestCase):
    """A crashed P1 arm's claim, lease and STOP are released exactly once."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.conf = self.root / "storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, BUDGET)
        install_observer(self.root)
        self.stop_token = "a" * 24
        self.ident = "p1-owner-" + self.stop_token
        self.slot = resource_pool.Slot(
            self.root, Request("core:p1", 1, ResourceProfile(10, 4 * GIB, False)),
            self.ident, "owner", readiness=ready, spawn_permit=True,
            p1_stop_token=self.stop_token, snapshot=observer_table)
        with patch.object(heartbeat, "identity", side_effect=observer_identity):
            self.slot.__enter__()
        self.claim = self.slot.target
        self.row = self.slot.record
        from fail_closed_guard import parallel_p1_reservation as reservation
        self.reservation = reservation
        self.names = reservation.paths(self.root, self.row)
        self.args = dict(
            ident=self.ident, claim_sha=recovery.digest(self.claim),
            storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
            snapshot=observer_table, probe=lambda pid: True,
            inspect=lambda env, cid: False,
            namespace=lambda env, graphroot: graphroot,
            wall=lambda: 2000, env={})
        self.addCleanup(self.crash)

    def crash(self):
        if self.slot.claim_guard is not None:
            self.slot.claim_guard.__exit__(None, None, None)
            self.slot.claim_guard = None
            self.slot.barrier.__exit__(None, None, None)

    def reserve(self):
        from fail_closed_guard import stop
        stop.ensure_armed(self.names["stop"], "owner")
        self.assertEqual(self.reservation.reserve(self.root, self.row),
                         str(self.names["cidfile"]))
        heartbeat.path(self.root, self.ident).write_text(json.dumps({
            "schema": heartbeat.SCHEMA, "lease": self.ident, "cid": None,
            "at_utc": 1000, "at_monotonic": 900, **OWNER}))
        lease.acquire(self.root, self.ident, "pilot", owner="owner",
                      cidfile=self.names["cidfile"])

    def test_crashed_arm_is_recovered_and_released_exactly_once(self):
        self.reserve()
        pinned = self.names["pinned"]
        pinned_bytes = pinned.read_bytes()
        stop_bytes = self.names["stop"].read_bytes()
        claim_bytes = self.claim.read_bytes()
        self.crash()

        archive = recovery.recover(self.root, **self.args)

        state = assert_slot_invariants(self, self.root)
        self.assertEqual(state["claims"], {})
        self.assertEqual(state["stops"], [])
        self.assertEqual(state["latest"][self.ident]["state"], "reconciled")
        # I2: the exact live bytes moved once, and only the arm's own STOP.
        self.assertEqual((archive / self.claim.name).read_bytes(), claim_bytes)
        self.assertEqual((archive / self.names["stop"].name).read_bytes(),
                         stop_bytes)
        self.assertEqual(pinned.read_bytes(), pinned_bytes,
                         "the pinned reservation tombstone must be retained")
        self.assertFalse(self.names["cidfile"].exists())
        # I3: the archive binds the digest of the claim it retired.
        record = json.loads((archive / "recovery.json").read_bytes())
        self.assertEqual(record["claim_sha256"],
                         hashlib.sha256(claim_bytes).hexdigest())
        self.assertEqual(record["claim"], self.row)
        # A second recovery has nothing to act on and changes no evidence.
        events = lease.events(self.root)
        with self.assertRaises(GuardExceeded):
            recovery.recover(self.root, **self.args)
        self.assertEqual(lease.events(self.root), events)


class ReleasedRetirementAccountingTests(unittest.TestCase):
    """A released, never-bound claim is retired once and frees its slot."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.conf = self.root / "storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(self.root, BUDGET)
        _, self.budget_sha = resource_pool.read_budget(self.root)
        self.ident = "idba-ud-1796595043641028443"
        self.owner = dict(pid=101, fingerprint=[200, 300], cmdline_sha="c" * 64)
        request = Request("px:" + self.ident + "-synthetic", 3,
                          ResourceProfile(10, 4 * GIB, True))
        self.claim = resource_pool._path(self.root, request.key)
        resource_pool._create(self.claim, dict(
            schema=resource_pool.SCHEMA, budget_sha256=self.budget_sha,
            request=asdict(request), token="a" * 32, lease_id=self.ident,
            lease_owner=self.ident, controller=self.owner))
        self.cidfile = self.root / ("pilot-" + self.ident + ".cid")
        lease.acquire(self.root, self.ident, "pilot", cidfile=self.cidfile)
        heartbeat.path(self.root, self.ident).write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=self.ident, cid=None, at_utc=1000,
            at_monotonic=900, **self.owner)))
        lease.release(self.root, self.ident, owner=self.ident, proof={
            "actor": "operator", "reason": "provably_unbound_stale_pilot_lease",
            "checked": {"cid": None, "pid": None, "cidfile_exists": False,
                        "ps_lease_match": False,
                        "podman_graphroot_match": False,
                        "reconcile_reason": "ambiguous_or_missing_cid"}})
        self.kw = dict(
            ident=self.ident, claim_sha=recovery.digest(self.claim),
            storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
            snapshot=lambda: {}, probe=lambda pid: True,
            namespace=lambda env, graphroot: graphroot,
            list_containers=lambda env: [], describe=lambda env, ids: [],
            references=lambda needles: [], wall=lambda: 2000,
            env={"CONTAINERS_CONF": "/foreign"})

    def test_retirement_releases_exactly_one_claim_without_double_release(self):
        claim_bytes = self.claim.read_bytes()
        before = assert_slot_invariants(self, self.root)
        self.assertEqual(len(before["claims"]), 1)
        archive = retirement.retire_released(self.root, **self.kw)

        after = assert_slot_invariants(self, self.root)
        self.assertEqual(after["claims"], {})
        self.assertEqual(after["events"], before["events"],
                         "released retirement must not rewrite the journal")
        self.assertEqual((archive / self.claim.name).read_bytes(), claim_bytes)
        record = json.loads((archive / "retirement.json").read_bytes())
        self.assertEqual(record["claim_sha256"],
                         hashlib.sha256(claim_bytes).hexdigest())
        self.assertEqual(record["release"]["state"], "released")
        # No second release: there is no claim left to name.
        with self.assertRaises(GuardExceeded):
            retirement.retire_released(self.root, **self.kw)
        self.assertEqual(assert_slot_invariants(self, self.root)["claims"], {})


if __name__ == "__main__":
    unittest.main()
