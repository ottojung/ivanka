import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmarks.assembler_bench import read_metrics_cache as cache


class PrefetchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        patcher = mock.patch.dict(cache._PREFETCHED, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_folder_is_read_once_and_new_entries_directly(self):
        for name in ("a", "b", "c"):
            (self.folder / (name * 64 + ".json")).write_bytes(name.encode())
        reads = []
        real_open = os.open
        with mock.patch.object(cache.os, "open", side_effect=lambda *a, **k: reads.append(a[0]) or real_open(*a, **k)):
            self.assertEqual(cache.read_entry(self.folder / ("b" * 64 + ".json")), b"b")
            self.assertEqual(cache.read_entry(self.folder / ("c" * 64 + ".json")), b"c")
        self.assertEqual(len(reads), 3)  # the whole folder, once
        (self.folder / ("d" * 64 + ".json")).write_bytes(b"d")
        self.assertEqual(cache.read_entry(self.folder / ("d" * 64 + ".json")), b"d")

    def test_links_are_not_prefetched(self):
        (self.folder / "target").write_bytes(b"x")
        (self.folder / ("e" * 64 + ".json")).symlink_to(self.folder / "target")
        self.assertEqual(cache._prefetch(self.folder), {})


if __name__ == "__main__":
    unittest.main()
