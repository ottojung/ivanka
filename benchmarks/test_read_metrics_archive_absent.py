"""A pinned remap proof stays valid when its receipt is not on this machine."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from benchmarks.assembler_bench import read_metrics_archive_publication as pub


class AbsentRemapReceiptTest(unittest.TestCase):
    def test_absent_remap_receipt_is_detected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = {"tool": pub.REMAP, "alias": "H001"}
            self.assertTrue(pub.remap_source_absent(src, SimpleNamespace(remap_root=root)))
            (root / "remap" / "receipts").mkdir(parents=True)
            (root / "remap" / "receipts" / "H001.json").write_text("{}")
            self.assertFalse(pub.remap_source_absent(src, SimpleNamespace(remap_root=root)))

    def test_other_tools_and_unconfigured_root_are_verified(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(pub.remap_source_absent(
                {"tool": "megahit", "alias": "H001"}, SimpleNamespace(remap_root=Path(d))))
        self.assertFalse(pub.remap_source_absent(
            {"tool": pub.REMAP, "alias": "H001"}, SimpleNamespace(remap_root=None)))


if __name__ == "__main__":
    unittest.main()
