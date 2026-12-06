"""Immutable records may be absent on failure, but never partially published."""
from concurrent.futures import ThreadPoolExecutor
import errno
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fail_closed_guard import resource_pool


class AtomicTerminalRecordTests(unittest.TestCase):
    def test_file_sync_failure_leaves_no_record(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(resource_pool.os, "fsync",
                              side_effect=OSError(errno.ENOSPC, "full")):
                with self.assertRaises(OSError):
                    resource_pool._create(root/"receipt.json", {"case": "a"})
            self.assertEqual(list(root.iterdir()), [])

    def test_link_failure_leaves_no_record(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(resource_pool.os, "link",
                              side_effect=OSError(errno.ENOSPC, "full")):
                with self.assertRaises(OSError):
                    resource_pool._create(root/"receipt.json", {"case": "a"})
            self.assertEqual(list(root.iterdir()), [])

    def test_concurrent_creation_never_replaces_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"receipt.json"
            def write(i):
                row = {"writer": i, "payload": "a" * 10000}
                try:
                    resource_pool._create(path, row)
                except FileExistsError:
                    return None
                return row
            with ThreadPoolExecutor(max_workers=4) as pool:
                winners = [r for r in pool.map(write, range(8)) if r is not None]
            self.assertEqual(len(winners), 1)
            self.assertEqual(path.read_bytes(), resource_pool.canonical(winners[0]))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_dangling_symlink_not_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root/"receipt.json"
            path.symlink_to(root/"absent")
            with self.assertRaises(FileExistsError):
                resource_pool._create(path, {"case": "a"})
            self.assertTrue(path.is_symlink())
            self.assertFalse((root/"absent").exists())
