"""Bounded no_final_max diagnostics: path state and caught OSError, no dumps."""
import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_execution as ex
from assembler_bench import px_timing_semantics as timing

TOOL = "skesa"
IMAGE = "b" * 64
LOG_SHA = "e" * 64


class FinalMaxDiagnostic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="px-final-max-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        reads = self.root / "reads"
        reads.mkdir()
        self.case = sched.CasePair("fixture", "PX-T001", "synthetic",
                                  reads / "R1.fastq.gz", reads / "R2.fastq.gz")
        self.case.r1.write_bytes(b"mate one")
        self.case.r2.write_bytes(b"mate two")
        self.arm = {"tool_id": TOOL, "cohort": "synthetic", "alias": "PX-T001",
                    "source_commit": "a" * 40, "adapter_commit": "c" * 40,
                    "image_sha256": IMAGE,
                    "input_sha256": self.case.input_hashes()}
        self.output = self.root / "outputs" / "skesa-PX-T001"

    def guarded(self, operate):
        return ex.run_guarded({}, {}, self.arm, self.case, self.output, operate)

    def finished(self, registry, baseline, tool, mode, argv, reserve, **extra):
        return {"status": "finished", "log_sha256": LOG_SHA}

    def test_absent_output_directory_is_recorded(self):
        diagnostic = ex._final_max_diagnostic(self.output)
        self.assertEqual(diagnostic["output_dir"], str(self.output))
        self.assertFalse(diagnostic["root"]["exists"])
        self.assertEqual(diagnostic["root"]["error"]["type"],
                         "FileNotFoundError")
        self.assertEqual(diagnostic["root"]["error"]["errno"], errno.ENOENT)
        for candidate in diagnostic["candidates"]:
            self.assertFalse(candidate["exists"])
            self.assertFalse(candidate["is_file"])
            self.assertFalse(candidate["is_symlink"])
            self.assertEqual(candidate["error"]["type"], "FileNotFoundError")
            self.assertEqual(candidate["error"]["errno"], errno.ENOENT)

    def test_present_but_unreadable_candidate_records_oserror(self):
        self.output.mkdir(parents=True)
        target = self.output / sched.MAX_ARTIFACT
        target.write_bytes(b"present but unreadable")
        real_lstat = os.lstat

        def denied(path, *args, **kwargs):
            if Path(path) == target:
                raise PermissionError(errno.EACCES, "Permission denied")
            return real_lstat(path, *args, **kwargs)

        with patch.object(ex.os, "lstat", denied):
            diagnostic = ex._final_max_diagnostic(self.output)
        self.assertTrue(diagnostic["root"]["exists"])
        record = diagnostic["candidates"][0]
        self.assertEqual(record["path"], str(target))
        self.assertFalse(record["exists"])
        self.assertFalse(record["is_file"])
        self.assertEqual(record["error"], {"type": "PermissionError",
                                           "errno": errno.EACCES,
                                           "message": "Permission denied"})

    def test_file_present_is_located_without_diagnostic(self):
        self.output.mkdir(parents=True)
        final = self.output / sched.MAX_ARTIFACT
        final.write_bytes(b"final MAX")
        self.assertEqual(ex.final_max(self.output), final)
        diagnostic = ex._final_max_diagnostic(self.output)
        record = diagnostic["candidates"][0]
        self.assertTrue(record["exists"])
        self.assertTrue(record["is_file"])
        self.assertFalse(record["is_symlink"])
        self.assertIsNone(record["error"])
        self.assertFalse(diagnostic["candidates"][1]["exists"])
        # The scratch candidate is the documented fallback, not a silent swap.
        final.unlink()
        scratch = self.output / "scratch" / sched.MAX_ARTIFACT
        scratch.parent.mkdir()
        scratch.write_bytes(b"scratch MAX")
        self.assertEqual(ex.final_max(self.output), scratch)

    def test_symlink_candidate_state(self):
        self.output.mkdir(parents=True)
        target = self.root / "elsewhere.csv"
        target.write_bytes(b"linked MAX")
        link = self.output / sched.MAX_ARTIFACT
        link.symlink_to(target)
        record = ex._final_max_diagnostic(self.output)["candidates"][0]
        self.assertTrue(record["is_symlink"])
        self.assertTrue(record["exists"])
        self.assertTrue(record["is_file"])
        self.assertIsNone(record["error"])
        target.unlink()
        record = ex._final_max_diagnostic(self.output)["candidates"][0]
        self.assertTrue(record["is_symlink"])
        self.assertFalse(record["exists"])
        self.assertFalse(record["is_file"])
        self.assertEqual(record["error"]["errno"], errno.ENOENT)

    def test_no_final_max_branch_attaches_bounded_diagnostic(self):
        with self.assertLogs(level="WARNING") as captured:
            report = self.guarded(self.finished)
        self.assertEqual(report["outcome"], "failure")
        self.assertEqual(report["failure_reason"], "no_final_max")
        diagnostic = report["final_max_diagnostic"]
        self.assertEqual(diagnostic["output_dir"], str(self.output))
        self.assertEqual(diagnostic["candidates"][0]["error"]["type"],
                         "FileNotFoundError")
        self.assertIn("no_final_max", "\n".join(captured.output))
        self.assertIn(str(self.output), "\n".join(captured.output))

    def test_successful_final_max_is_unchanged(self):
        self.output.mkdir(parents=True)
        final = self.output / sched.MAX_ARTIFACT
        final.write_bytes(b"final MAX")
        (self.output / "timing.json").write_text(
            '{"timing_origin": "%s", "exit_code": 0, "seconds": 1.25}'
            % timing.ORIGIN)
        report = self.guarded(self.finished)
        self.assertEqual(report["outcome"], "success")
        self.assertEqual(report["output_path"], final)
        self.assertEqual(report["seconds"], 1.25)
        self.assertNotIn("final_max_diagnostic", report)

    def test_paths_are_bounded(self):
        long_root = self.root / ("x" * 600)
        diagnostic = ex._final_max_diagnostic(long_root)
        self.assertLessEqual(len(diagnostic["output_dir"]),
                             ex.DIAGNOSTIC_PATH_LIMIT + len("...[truncated]"))
        self.assertTrue(diagnostic["output_dir"].endswith("...[truncated]"))
        for candidate in diagnostic["candidates"]:
            self.assertLessEqual(
                len(candidate["path"]),
                ex.DIAGNOSTIC_PATH_LIMIT + len("...[truncated]"))


if __name__ == "__main__":
    unittest.main()
