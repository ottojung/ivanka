"""Hard-link staging cannot masquerade as an input content change."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from assembler_bench.px_cohort_ingest import _PhysicalBindings


class PhysicalBindingCtime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "original.fastq.gz"
        self.source.write_bytes(b"original bytes")
        self.binding = _PhysicalBindings(self.root)
        self.binding.manifest.write_text("manifest")
        from assembler_bench.px_cohort_ingest import _file_identity
        self.binding.manifest_id = _file_identity(self.binding.manifest.stat())
        self.binding.aliases = {}
        self.digest = self.binding._hash(self.source)

    def test_link_creation_and_removal_rehash_same_bytes(self):
        target = self.root / "staged.fastq.gz"
        original = self.binding.files[self.source]
        time.sleep(0.02)  # Cross the filesystem ctime tick.
        os.link(self.source, target)
        self.assertNotEqual(original[0][-1], self.source.stat().st_ctime_ns)
        with patch.object(self.binding, "_hash", wraps=self.binding._hash) as h:
            self.binding.verify_unchanged()
            h.assert_called_once_with(self.source, expected=self.digest, original=original[0])
        self.assertEqual(self.binding.files[self.source][1], self.digest)
        time.sleep(0.02)
        target.unlink()
        self.binding.verify_unchanged()

    def test_content_change_with_restored_mtime_refuses(self):
        old = self.source.stat()
        time.sleep(0.02)
        self.source.write_bytes(b"modified bytes")
        os.utime(self.source, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual(self.source.stat().st_size, old.st_size)
        with self.assertRaisesRegex(ValueError, "identity changed during ingest"):
            self.binding.verify_unchanged()

    def test_identical_bytes_replaced_inode_refuses(self):
        new = self.root / "replacement"
        new.write_bytes(self.source.read_bytes())
        old = self.source.stat()
        os.utime(new, ns=(old.st_atime_ns, old.st_mtime_ns))
        new.replace(self.source)
        with self.assertRaisesRegex(ValueError, "identity changed during ingest"):
            self.binding.verify_unchanged()

    def test_manifest_drift_refuses_even_if_bytes_unchanged(self):
        time.sleep(0.02)
        os.link(self.binding.manifest, self.root / "manifest-link")
        with self.assertRaisesRegex(ValueError, "identity changed during ingest"):
            self.binding.verify_unchanged()

    def test_symlink_refused(self):
        target = self.root / "same-bytes"
        self.source.rename(target)
        self.source.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "identity changed during ingest"):
            self.binding.verify_unchanged()

    def test_stable_snapshot_needs_no_second_hash(self):
        with patch.object(self.binding, "_hash", wraps=self.binding._hash) as h:
            self.binding.verify_unchanged()
            h.assert_not_called()
