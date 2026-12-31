"""The physical-mate digest cache saves rereads but never trusts a changed file."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from assembler_bench import px_cohort_ingest as ingest


class DigestCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "S1_R1_001.fastq.gz"
        self.source.write_bytes(b"original bytes")
        self.cache = self.root / "cache" / "digests.json"
        patcher = patch.object(ingest, "DIGEST_CACHE", self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)

    def binding(self):
        return ingest._PhysicalBindings(self.root)

    def test_unchanged_file_is_not_reread(self):
        digest = self.binding()._hash(self.source)
        fresh = self.binding()
        with patch.object(ingest.hashlib, "file_digest", side_effect=AssertionError("reread")):
            self.assertEqual(fresh._hash(self.source), digest)
        self.assertEqual(fresh.files[self.source][1], digest)
        fresh.verify_unchanged()

    def test_changed_bytes_with_restored_mtime_are_rehashed(self):
        old_digest = self.binding()._hash(self.source)
        old = self.source.stat()
        time.sleep(0.02)  # Cross the filesystem ctime tick.
        self.source.write_bytes(b"modified bytes")
        os.utime(self.source, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual(self.source.stat().st_size, old.st_size)
        new_digest = self.binding()._hash(self.source)
        self.assertNotEqual(new_digest, old_digest)

    def test_link_change_is_rehashed(self):
        self.binding()._hash(self.source)
        time.sleep(0.02)
        os.link(self.source, self.root / "staged")
        with patch.object(ingest.hashlib, "file_digest", wraps=ingest.hashlib.file_digest) as h:
            self.binding()._hash(self.source)
            h.assert_called_once()

    def test_old_entry_is_rehashed(self):
        self.binding()._hash(self.source)
        data = json.loads(self.cache.read_bytes())
        data["entries"][str(self.source)]["hashed_at"] -= (
            ingest.DIGEST_RECHECK_SECONDS + ingest.DIGEST_SPREAD_SECONDS)
        self.cache.write_text(json.dumps(data))
        with patch.object(ingest.hashlib, "file_digest", wraps=ingest.hashlib.file_digest) as h:
            self.binding()._hash(self.source)
            h.assert_called_once()

    def test_unreadable_cache_is_ignored(self):
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text("{not json")
        digest = self.binding()._hash(self.source)
        self.assertEqual(len(digest), 64)
        self.assertEqual(json.loads(self.cache.read_bytes())["entries"][str(self.source)]["sha256"], digest)

    def test_disabled_without_a_path(self):
        with patch.object(ingest, "DIGEST_CACHE", None):
            self.assertIsNone(self.binding().cache)
            self.binding()._hash(self.source)
        self.assertFalse(self.cache.exists())


if __name__ == "__main__":
    unittest.main()
