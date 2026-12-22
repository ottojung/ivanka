import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmarks.blind import hidden_export, hidden_run
from benchmarks.qualification_dsl import METRIC_KEYS, Panel


def _sample(root, name, r1=("x_R1_001.fastq.gz",), r2=("x_R2_001.fastq.gz",)):
    folder = Path(root) / name
    folder.mkdir()
    for file in (*r1, *r2):
        (folder / file).write_bytes(file.encode())
    return folder


class HiddenRunTest(unittest.TestCase):
    def test_samples_are_numbered_in_name_order(self):
        with tempfile.TemporaryDirectory() as root:
            _sample(root, "b")
            _sample(root, "a")
            found = hidden_run.samples(root)
        self.assertEqual([i for i, _, _ in found], [0, 1])
        self.assertEqual([r1.parent.name for _, r1, _ in found], ["a", "b"])

    def test_a_sample_needs_exactly_one_pair(self):
        with tempfile.TemporaryDirectory() as root:
            _sample(root, "a", r1=("x_R1_001.fastq.gz", "y_R1_001.fastq.gz"))
            with self.assertRaises(ValueError):
                hidden_run.samples(root)

    def test_stage_copies_the_link_target_not_the_link(self):
        with tempfile.TemporaryDirectory() as root:
            source = _sample(root, "s")
            links = Path(root) / "links"
            links.mkdir()
            (links / "R1").symlink_to(source / "x_R1_001.fastq.gz")
            (links / "R2").symlink_to(source / "x_R2_001.fastq.gz")
            case = Path(root) / "case"
            hidden_run.stage(case, links / "R1", links / "R2")
            staged = case / "reads" / "R1.fastq.gz"
            self.assertFalse(staged.is_symlink())
            self.assertEqual(staged.read_bytes(), b"x_R1_001.fastq.gz")


class HiddenExportTest(unittest.TestCase):
    def test_every_stored_metric_is_a_panel_metric(self):
        tree = ast.parse(Path(hidden_export.__file__).read_text())
        written = {node.slice.value for node in ast.walk(tree)
                   if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                   and node.value.id in ("out", "metrics")
                   and isinstance(node.slice, ast.Constant) and isinstance(node.ctx, ast.Store)}
        self.assertTrue(written)
        self.assertLessEqual(written, METRIC_KEYS)

    def test_a_failed_arm_has_no_metrics(self):
        with tempfile.TemporaryDirectory() as root:
            arm = Path(root) / "iva"
            arm.mkdir()
            (arm / "case.json").write_text(json.dumps({"status": "failed"}))
            self.assertEqual(hidden_export.arm_metrics(Path(root), "iva", None, None),
                             {"status": "failed", "metrics": {}})

    def test_panel_names_samples_by_number_and_parses(self):
        def fake(sample_dir, arm, aligner, scratch):
            return {"status": "success",
                    "metrics": {"covered_alignment": "194", "peak_ram": 5}}
        with tempfile.TemporaryDirectory() as root:
            for index in ("0000", "0001"):
                for arm in ("ivanka", "iva"):
                    folder = Path(root) / index / arm
                    folder.mkdir(parents=True)
                    (folder / "case.json").write_text("{}")
            with mock.patch.object(hidden_export, "arm_metrics", fake):
                panel = hidden_export.build_panel(root, None, None)
        self.assertEqual(panel["physical"], ["H0001", "H0002"])
        self.assertEqual(panel["synthetic"], [])
        self.assertEqual(sorted(panel["rows"][0]["arms"]), ["iva", "ivanka"])
        Panel.parse(panel)


if __name__ == "__main__":
    unittest.main()
