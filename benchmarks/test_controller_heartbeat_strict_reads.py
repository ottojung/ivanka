"""Every controller-heartbeat consumer parses the same strict UTF-8 record.

The watchdog reads the controller heartbeat as one bounded, inode-current,
strict UTF-8 JSON record: ``heartbeat.emit`` writes exactly that through an
atomic replace. The retirement/recovery transactions that archive a dead
controller's claim instead digested the path and then re-read it with
``json.loads(bytes)``, which auto-detects UTF-16/32 and UTF-8-sig BOMs. The
same heartbeat bytes were therefore refused by the watchdog as
``heartbeat_unreadable`` yet accepted as the stale-age proof that frees pool
capacity, and the recorded digest could name bytes that were never the ones
parsed. The spawn-permit record parser shared the BOM leniency. These tests
drive the same bytes through each reader and require one refusal.
"""
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from fail_closed_guard import heartbeat, lease, resource_pool, watchdog
from fail_closed_guard import parallel_recovery as recovery
from fail_closed_guard import parallel_retirement as retirement
from fail_closed_guard import parallel_spawn_permit as permit
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import GIB, Budget, Request

from benchmarks.kernel_accounting.profile import ResourceProfile

GRAPHROOT = "/fixture/store"
LEASE = "idba-ud-1796595043641028443"
TOKEN = "a" * 32
RECORDS = ("utf-16-le+bom", "utf-32-be+bom", "utf-8-sig")


def encode(row, encoding):
    text = json.dumps(row, sort_keys=True)
    if encoding == "utf-16-le+bom":
        return b"\xff\xfe" + text.encode("utf-16-le")
    if encoding == "utf-32-be+bom":
        return b"\x00\x00\xfe\xff" + text.encode("utf-32-be")
    return b"\xef\xbb\xbf" + text.encode("utf-8")


class SpawnPermitRecordParserTests(unittest.TestCase):
    """The bounded record parser must not sniff BOMs the journal readers refuse."""

    def test_bom_encodings_are_refused(self):
        for encoding in RECORDS:
            with self.subTest(encoding=encoding):
                with self.assertRaises(GuardExceeded):
                    permit._parse_record(encode({"schema": "example"}, encoding))

    def test_plain_utf8_record_is_accepted(self):
        self.assertEqual(permit._parse_record(b'{"schema": "example"}'),
                         {"schema": "example"})


class WatchdogHeartbeatReadTests(unittest.TestCase):
    """The watchdog's own reader is bounded like every sibling record reader."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.path = self.root / "heartbeat.json"

    def beat(self, **overrides):
        row = {"schema": heartbeat.SCHEMA, "lease": LEASE, "pid": 101,
               "fingerprint": [200, 300], "cmdline_sha": "c" * 64,
               "cid": None, "at_monotonic": 900.0, "at_utc": 1000.0}
        return row | overrides

    def test_oversized_heartbeat_is_refused(self):
        payload = b" " * (heartbeat.RECORD_LIMIT + 1)
        self.path.write_bytes(payload + json.dumps(self.beat()).encode() + b"\n")
        with self.assertRaises(GuardExceeded) as caught:
            watchdog.read_heartbeat(self.path, monotonic=lambda: 900.0,
                                    worker=LEASE)
        self.assertEqual(caught.exception.reason, "heartbeat_unreadable")

    def test_bom_heartbeat_is_refused(self):
        for encoding in RECORDS:
            with self.subTest(encoding=encoding):
                self.path.write_bytes(encode(self.beat(), encoding))
                with self.assertRaises(GuardExceeded):
                    watchdog.read_heartbeat(self.path, monotonic=lambda: 900.0,
                                            worker=LEASE)

    def test_valid_heartbeat_is_accepted(self):
        self.path.write_text(json.dumps(self.beat()))
        beat = watchdog.read_heartbeat(self.path, monotonic=lambda: 900.0,
                                       worker=LEASE)
        self.assertEqual(beat["pid"], 101)
        self.assertEqual(beat["age_seconds"], 0.0)

    def test_missing_heartbeat_keeps_its_reason(self):
        with self.assertRaises(GuardExceeded) as caught:
            watchdog.read_heartbeat(self.path, monotonic=lambda: 900.0)
        self.assertEqual(caught.exception.reason, "heartbeat_missing")


class RetirementHeartbeatEncodingTests(unittest.TestCase):
    """A released claim retires only on the strict heartbeat, never a BOM one."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.conf = self.root / "storage.conf"
        self.conf.write_text('[storage]\ngraphroot = "/fixture/store"\n')
        resource_pool.initialize(
            self.root, Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB))
        _, self.budget = resource_pool.read_budget(self.root)
        owner = dict(pid=101, fingerprint=[200, 300], cmdline_sha="c" * 64)
        request = Request("px:" + LEASE + "-synthetic-PX-H289", 3,
                          ResourceProfile(10, 4 * GIB, True))
        self.claim = resource_pool._path(self.root, request.key)
        resource_pool._create(self.claim, dict(
            schema=resource_pool.SCHEMA, budget_sha256=self.budget,
            request=asdict(request), token=TOKEN, lease_id=LEASE,
            lease_owner=LEASE, controller=owner))
        lease.acquire(self.root, LEASE, "pilot",
                      cidfile=self.root / ("pilot-" + LEASE + ".cid"))
        self.beat_path = heartbeat.path(self.root, LEASE)
        self.beat_path.write_text(json.dumps(dict(
            schema=heartbeat.SCHEMA, lease=LEASE, cid=None, at_utc=1000,
            at_monotonic=900, **owner)))
        lease.release(self.root, LEASE, owner=LEASE, proof={
            "actor": "operator",
            "reason": "provably_unbound_stale_pilot_lease",
            "checked": {"cid": None, "pid": None, "cidfile_exists": False,
                        "ps_lease_match": False,
                        "podman_graphroot_match": False,
                        "reconcile_reason": "ambiguous_or_missing_cid"}})
        self.kw = dict(
            ident=LEASE, claim_sha=recovery.digest(self.claim),
            storage_sha=recovery.digest(self.conf), graphroot=GRAPHROOT,
            snapshot=lambda: {}, probe=lambda pid: True,
            namespace=lambda env, graphroot: graphroot,
            list_containers=lambda env: [], references=lambda needles: [],
            describe=lambda env, ids: [
                dict(id=cid, cidfile=str(self.root / ("pilot-" + LEASE + ".cid")),
                     name="arm", argv=["podman", "run"]) for cid in ids],
            wall=lambda: 2000, env={"CONTAINERS_CONF": "/foreign"})

    def reencode_beat(self, encoding):
        row = json.loads(self.beat_path.read_bytes())
        self.beat_path.write_bytes(encode(row, encoding))

    def refuse(self):
        with self.assertRaises(GuardExceeded):
            retirement.retire_released(self.root, **self.kw)
        self.assertTrue(self.claim.exists())

    def test_plain_utf8_heartbeat_still_retires(self):
        archive = retirement.retire_released(self.root, **self.kw)
        self.assertFalse(self.claim.exists())
        record = json.loads((archive / "retirement.json").read_bytes())
        self.assertEqual(record["heartbeat_sha256"],
                         recovery.digest(self.beat_path))

    def test_bom_heartbeats_are_refused(self):
        for encoding in RECORDS:
            with self.subTest(encoding=encoding):
                self.reencode_beat(encoding)
                self.refuse()

    def test_symlinked_heartbeat_is_refused(self):
        target = self.root / "elsewhere.json"
        target.write_bytes(self.beat_path.read_bytes())
        self.beat_path.unlink()
        self.beat_path.symlink_to(target)
        self.refuse()


if __name__ == "__main__":
    unittest.main()
