"""Only the no-replace link publishes a claim; crashes never grant admission."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fail_closed_guard import resource_pool as pool
from fail_closed_guard.errors import GuardExceeded
from fail_closed_guard.resource_budget import Budget, GIB, Request
from benchmarks.kernel_accounting.profile import ResourceProfile


class ClaimStagingCrashTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        pool.initialize(self.root, Budget(30, 30*GIB, 5*GIB, 2, 10, 4*GIB))
        _, self.digest = pool.read_budget(self.root)
        request = Request("core:fixture", 0, ResourceProfile(10, 4*GIB, False))
        self.path = pool._path(self.root, request.key)
        self.staging = self.path.parent.parent/".parallel-claim-staging"
        self.row = dict(schema=pool.SCHEMA, budget_sha256=self.digest,
                        request=asdict(request), token="fixture", lease_id="fixture",
                        lease_owner="fixture", controller=dict(pid=42,
                        fingerprint=[1, 2], cmdline_sha="c"*64))

    def crash_at_link(self, *, after):
        real_link = os.link
        def crash(*args, **kwargs):
            if after:
                real_link(*args, **kwargs)
            os._exit(73)
        pid = os.fork()
        if pid == 0:
            with patch.object(pool.os, "link", side_effect=crash):
                pool._create(self.path, self.row)
            os._exit(99)
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 73)

    def test_crash_before_link_does_not_pollute_claim_roster(self):
        self.crash_at_link(after=False)
        self.assertEqual(list(self.path.parent.iterdir()), [])
        pending, = self.staging.iterdir()
        self.assertEqual(json.loads(pending.read_bytes()), self.row)
        self.assertEqual(pool.active_claims(self.root, self.digest, snapshot=lambda: {}), [])
        pool._create(self.path, self.row)
        self.assertEqual(self.path.read_bytes(), pool.canonical(self.row))

    def test_crash_after_link_preserves_authoritative_claim(self):
        self.crash_at_link(after=True)
        self.assertEqual(json.loads(self.path.read_bytes()), self.row)
        pending, = self.staging.iterdir()
        self.assertEqual(pending.stat().st_ino, self.path.stat().st_ino)
        # Unproven/dead controller must still block admission.
        with self.assertRaises(GuardExceeded):
            pool.active_claims(self.root, self.digest, snapshot=lambda: {})
        with self.assertRaises(FileExistsError):
            pool._create(self.path, {"different": True})
        self.assertEqual(json.loads(self.path.read_bytes()), self.row)

    def test_unknown_canonical_entry_is_not_ignored(self):
        (self.path.parent/".unknown.pending").write_text("{}")
        with self.assertRaises(GuardExceeded):
            pool.active_claims(self.root, self.digest, snapshot=lambda: {})

    def test_symlink_staging_is_refused(self):
        self.staging.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(GuardExceeded):
            pool._create(self.path, self.row)
        self.assertFalse(self.path.exists())
