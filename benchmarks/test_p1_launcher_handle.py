"""The actual case callback must return its launcher to the shared guard."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, sentinel

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from fail_closed_guard.errors import GuardExceeded


class LauncherHandleTests(unittest.TestCase):
    def test_case_spawn_forwards_exact_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = root / "case"
            case.mkdir()
            hashes = {"reads/R1.fastq.gz": "a" * 64,
                      "reads/R2.fastq.gz": "b" * 64,
                      "hidden-truth/haplotypes.fasta": "c" * 64}
            (case / "manifest.json").write_text(json.dumps({
                "sha256": hashes, "score_model_revision": 2,
                "hidden_truth_file": "hidden-truth/haplotypes.fasta"}))
            handles = []

            def guard(**kwargs):
                handles.append(kwargs["spawn"](root / "cid", {}))
                raise GuardExceeded("fixture_finished")

            with (patch.object(runner, "verify_case_hashes", return_value=hashes),
                  patch.object(runner, "candidate_source_hashes", return_value={}),
                  patch.object(runner, "assert_reference_blind"),
                  patch.object(runner, "_public_diagnostics", return_value={}),
                  patch.object(runner.guard_stop, "arm"),
                  patch.object(runner.CaseExecution, "spawn", return_value=sentinel.launcher),
                  patch.object(runner.p1_harness, "run_prospective", side_effect=guard)):
                runner.run_case(case_id="fixture", role="residual", case_dir=case,
                    destination=root / "out", image="b" * 64, commit="c" * 40,
                    timer=root / "timer.py", env={}, owner="fixture-owner",
                    lock_path=root / "lock", stop_path=root / "STOP", lease_root=root,
                    disk_path=root, watchdog_path=root / "alive", watchdog_graphroot=root)
            self.assertEqual(handles, [sentinel.launcher])
