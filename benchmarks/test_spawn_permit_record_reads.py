"""Durable spawn-authority records are bounded, current and guard-classified.

Admission reads three small records besides the budget and claim roster: the
spawn-permit namespace, the watchdog capability and the controller heartbeat.
Each is republished by an atomic replace (the capability on every advertise),
so a reader that opened a superseded inode must never report its stale bytes
afterwards. A foreign special file, an oversized record or damaged JSON must
also become one guard refusal instead of a blocking open, an unbounded
allocation or a raw JSONDecodeError/KeyError escaping from whichever caller
read it first.
"""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fail_closed_guard import heartbeat, parallel_spawn_permit as permit
from fail_closed_guard import resource_pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, GIB, Request
from benchmarks.kernel_accounting.profile import ResourceProfile


def canonical(row):
    return json.dumps(row, sort_keys=True).encode()


class RecordReadTests(unittest.TestCase):
    """The one bounded reader shared by namespace, capability and heartbeat."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def test_oversized_record_is_refused(self):
        path = self.root / "record.json"
        path.write_bytes(b"{" + b" " * permit.RECORD_LIMIT)
        with self.assertRaises(GuardExceeded):
            permit._read_record(path)

    def test_special_record_is_refused_without_blocking(self):
        path = self.root / "record.json"
        os.mkfifo(path)
        with self.assertRaises(GuardExceeded):
            permit._read_record(path)

    def test_missing_record_is_one_guard_refusal(self):
        with self.assertRaises(GuardExceeded):
            permit._read_record(self.root / "absent.json")

    def test_replacement_during_read_returns_the_current_inode(self):
        path = self.root / "record.json"
        first, second = b'{"version": 1}\n', b'{"version": 2}\n'
        path.write_bytes(first)
        original = os.pread
        calls = {"count": 0}

        def replacing(fd, length, offset):
            raw = original(fd, length, offset)
            if calls["count"] == 0:
                calls["count"] += 1
                staging = self.root / "record.next"
                staging.write_bytes(second)
                os.replace(staging, path)
            return raw

        with mock.patch.object(permit.os, "pread", side_effect=replacing):
            self.assertEqual(permit._read_record(path), second)

    def test_never_stable_path_fails_closed(self):
        path = self.root / "record.json"
        path.write_bytes(b'{"version": 0}\n')
        original = os.pread
        calls = {"count": 0}

        def replacing(fd, length, offset):
            raw = original(fd, length, offset)
            calls["count"] += 1
            staging = self.root / "record.next"
            staging.write_bytes(b'{"version": %d}\n' % calls["count"])
            os.replace(staging, path)
            return raw

        with mock.patch.object(permit.os, "pread", side_effect=replacing):
            with self.assertRaises(GuardExceeded):
                permit._read_record(path)
        self.assertEqual(calls["count"], permit.REPLACE_RETRIES + 1)


class NamespaceRecordTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.base = permit.directory(self.root)
        self.base.mkdir(parents=True)
        os.chmod(self.base, 0o700)

    def namespace(self, raw):
        (self.base / "namespace.json").write_bytes(raw)

    def test_damaged_namespace_json_is_one_guard_refusal(self):
        self.namespace(b"{not json")
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root)

    def test_namespace_must_be_a_mapping(self):
        self.namespace(b"[1, 2]")
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root)

    def test_oversized_namespace_is_refused(self):
        self.namespace(b"{" + b" " * permit.RECORD_LIMIT)
        with self.assertRaises(GuardExceeded):
            permit._namespace(self.root)

    def test_valid_namespace_is_read_back_exactly(self):
        raw = canonical({"schema": permit.NAMESPACE, "nonce": "a" * 32})
        self.namespace(raw)
        identity = permit._namespace(self.root)
        info = self.base.stat()
        self.assertEqual(identity, {"device": info.st_dev, "inode": info.st_ino,
                                    "identity_sha256": hashlib.sha256(raw).hexdigest()})


class CapabilityRecordTests(unittest.TestCase):
    OWNER = {"pid": 7, "fingerprint": [111, 222], "cmdline_sha": "c" * 64}
    GRAPHROOT = "/fixture/store"
    STORAGE = "0" * 64

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def table(self):
        return {self.OWNER["pid"]: {"starttime": self.OWNER["fingerprint"][0],
                                   "pid_ns": self.OWNER["fingerprint"][1],
                                   "cmdline_sha": self.OWNER["cmdline_sha"]}}

    def capability(self, raw):
        permit.capability_path(self.root).write_bytes(raw)

    def valid_row(self):
        return {"schema": permit.CAPABILITY, "controller": self.OWNER,
                "graphroot": self.GRAPHROOT, "storage_sha256": self.STORAGE,
                "sources": permit._source_identity()}

    def read(self):
        return permit.require_capability(
            self.root, self.STORAGE, self.GRAPHROOT, snapshot=self.table)

    def test_damaged_capability_json_is_one_guard_refusal(self):
        self.capability(b"[1, 2")
        with self.assertRaises(GuardExceeded):
            self.read()

    def test_capability_must_be_a_mapping(self):
        self.capability(b"[1, 2]")
        with self.assertRaises(GuardExceeded):
            self.read()

    def test_capability_without_controller_is_refused(self):
        row = self.valid_row()
        del row["controller"]
        self.capability(canonical(row))
        with self.assertRaises(GuardExceeded):
            self.read()

    def test_capability_with_damaged_controller_is_refused(self):
        row = self.valid_row()
        row["controller"] = {"pid": "not-an-int", "fingerprint": [111],
                             "cmdline_sha": self.OWNER["cmdline_sha"]}
        self.capability(canonical(row))
        with self.assertRaises(GuardExceeded):
            self.read()

    def test_oversized_capability_is_refused(self):
        self.capability(b"{" + b" " * permit.RECORD_LIMIT)
        with self.assertRaises(GuardExceeded):
            self.read()

    def test_valid_capability_is_still_accepted(self):
        raw = canonical(self.valid_row())
        self.capability(raw)
        self.assertEqual(self.read(), hashlib.sha256(raw).hexdigest())


class HeartbeatRecordTests(unittest.TestCase):
    CLAIM = {"lease_id": "lease-x", "controller":
             {"pid": 10, "fingerprint": [100, 20], "cmdline_sha": "a" * 64}}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.path = heartbeat.path(self.root, self.CLAIM["lease_id"])

    def test_damaged_heartbeat_json_is_one_guard_refusal(self):
        self.path.write_bytes(b"{broken")
        with self.assertRaises(GuardExceeded):
            permit.unbound_heartbeat(self.root, self.CLAIM, required=True)

    def test_heartbeat_must_be_a_mapping(self):
        self.path.write_bytes(b"[1, 2]")
        with self.assertRaises(GuardExceeded):
            permit.unbound_heartbeat(self.root, self.CLAIM, required=True)

    def test_oversized_heartbeat_is_refused(self):
        self.path.write_bytes(b"{" + b" " * permit.RECORD_LIMIT)
        with self.assertRaises(GuardExceeded):
            permit.unbound_heartbeat(self.root, self.CLAIM, required=True)

    def test_valid_heartbeat_is_still_accepted(self):
        row = {"schema": heartbeat.SCHEMA, "lease": self.CLAIM["lease_id"],
               "cid": None, **self.CLAIM["controller"]}
        raw = canonical(row)
        self.path.write_bytes(raw)
        self.assertEqual(
            permit.unbound_heartbeat(self.root, self.CLAIM, required=True),
            hashlib.sha256(raw).hexdigest())


class AdmissionRecordTests(unittest.TestCase):
    """The authoritative Slot path refuses a damaged record before a claim."""

    BUDGET = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 4 * GIB)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        resource_pool.initialize(self.root, self.BUDGET)

    def request(self):
        return Request("core:opaque", 1, ResourceProfile(10, 4 * GIB, False))

    def test_slot_refuses_damaged_namespace_before_publishing_a_claim(self):
        base = permit.directory(self.root)
        base.mkdir(parents=True, exist_ok=True)
        os.chmod(base, 0o700)
        (base / "namespace.json").write_bytes(b"{not json")
        with mock.patch.object(permit, "require_live_capability",
                               return_value="0" * 64):
            with self.assertRaises(GuardExceeded):
                with resource_pool.Slot(
                        self.root, self.request(), "lease-opaque", "owner-opaque",
                        readiness=lambda: {"ready": True, "identity_bound": True},
                        spawn_permit=True):
                    self.fail("admission accepted a damaged namespace record")
        self.assertFalse(any(resource_pool._directory(self.root).iterdir()))


if __name__ == "__main__":
    unittest.main()
