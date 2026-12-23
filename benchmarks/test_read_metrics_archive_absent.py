"""A pinned remap proof stays valid when its receipt is not on this machine."""
from types import SimpleNamespace

from benchmarks.assembler_bench import read_metrics_archive_publication as pub


def _archive(root):
    return SimpleNamespace(remap_root=root)


def test_absent_remap_receipt_is_detected(tmp_path):
    src = {"tool": pub.REMAP, "alias": "H001"}
    assert pub.remap_source_absent(src, _archive(tmp_path))
    (tmp_path / "remap" / "receipts").mkdir(parents=True)
    (tmp_path / "remap" / "receipts" / "H001.json").write_text("{}")
    assert not pub.remap_source_absent(src, _archive(tmp_path))


def test_other_tools_and_unconfigured_root_are_verified(tmp_path):
    assert not pub.remap_source_absent({"tool": "megahit", "alias": "H001"},
                                       _archive(tmp_path))
    assert not pub.remap_source_absent({"tool": pub.REMAP, "alias": "H001"},
                                       _archive(None))
