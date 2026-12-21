import tempfile
import unittest
from pathlib import Path

from benchmarks import milestone198
from benchmarks.blind import run
from benchmarks.blind.patch_micall_dispatch import patch

DENOVO = '''
from pathlib import Path
from typing import Optional

def cached(key):
    return lambda f: f

@cached("denovo")
def run_subprocess(fastq1: Path, fastq2: Path, merged_contigs_csv: Optional[Path]) -> Path:
    return Path("iva")
'''


class BlindRunTest(unittest.TestCase):
    def test_panel_is_the_frozen_benchmark_panel(self):
        self.assertEqual(run.PANEL_SHA256, milestone198.PANEL_SHA256)

    def test_metrics_hold_only_numbers_digests_and_status_words(self):
        record = {"schema": run.SCHEMA, "sample": 0, "r1_sha256": "a" * 64,
                  "iva": {"status": "success", "score": 9001.0, "peak_rss_bytes": 5,
                          "exit_code": 0}}
        self.assertIs(run.metrics_only(record), record)
        for leak in ("ACGTACGT", "HIV1-B-FR", "sample-name_S1", "Traceback"):
            with self.assertRaises(ValueError):
                run.metrics_only({**record, "iva": {"status": leak}})
        with self.assertRaises(ValueError):
            run.metrics_only({**record, "sequences": ["A"]})

    def test_sample_folders_need_one_pair_and_may_name_a_project(self):
        with tempfile.TemporaryDirectory() as root:
            one = Path(root, "x")
            one.mkdir()
            (one / "x_R1_001.fastq.gz").write_bytes(b"")
            (one / "x_R2_001.fastq.gz").write_bytes(b"")
            (one / "project_code.txt").write_text("MidHCV\n")
            [(folder, r1, r2, project)] = run.samples(root)
            self.assertEqual((r1.name, r2.name, project),
                             ("x_R1_001.fastq.gz", "x_R2_001.fastq.gz", "MidHCV"))
            (one / "y_R1_001.fastq.gz").write_bytes(b"")
            with self.assertRaises(ValueError):
                run.samples(root)

    def test_dispatch_keeps_iva_and_selects_by_environment(self):
        import os
        source = patch(DENOVO)
        namespace = {}
        for key, value in (("WorkDir", None), ("shutil", None), ("mkdtemp", None),
                           ("subprocess", None), ("logger", None)):
            namespace[key] = value
        exec(compile(source, "denovo.py", "exec"), namespace)
        os.environ["IVANKA_BLIND_ARM"] = "iva"
        try:
            self.assertEqual(namespace["run_subprocess"](Path(), Path(), None), Path("iva"))
            os.environ["IVANKA_BLIND_ARM"] = "other"
            with self.assertRaises(RuntimeError):
                namespace["run_subprocess"](Path(), Path(), None)
        finally:
            del os.environ["IVANKA_BLIND_ARM"]
        self.assertIn('@cached("denovo")\ndef _blind_iva_run_subprocess(', source)
        self.assertIn('@cached("denovo[ivanka]")', source)


if __name__ == "__main__":
    unittest.main()
