"""The actual case callback must return its launcher to the shared guard."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, sentinel

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from fail_closed_guard.errors import GuardExceeded


class LauncherHandleTests(unittest.TestCase):
    def test_planned_commands_check_existing_mount_contract(self):
        from types import SimpleNamespace
        args = SimpleNamespace(out=Path("/work/run"), data=Path("/work/cohort"),
                               timer=Path("/work/timer.py"), image="b"*64,
                               lease_root=Path("/work/leases"))
        case = "physical-canary-R152"
        runner.verify_planned_commands(args, [case], {case: {}}, None)
        runner.verify_planned_commands(args, ["synthetic-s000"], {}, None)
        runner.verify_planned_commands(args, ["replacement-s000"], {},
                                       {"candidate_root": "/work/replacement"})
        args.out = Path("/work/physical-panel-armed")
        with self.assertRaisesRegex(ValueError, "reference or truth reached"):
            runner.verify_planned_commands(args, [case], {case: {}}, None)
        args.out = Path("relative-output")
        with self.assertRaisesRegex(ValueError, "bind sources must be absolute"):
            runner.verify_planned_commands(args, [case], {case: {}}, None)
        args.out = Path("/work/run")
        with self.assertRaisesRegex(ValueError, "reference or truth reached"):
            runner.verify_planned_commands(args, ["replacement-s000"], {},
                                           {"candidate_root": "/work/hidden-truth"})

    def test_prepare_refuses_bad_planned_mount_before_manifest(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = "physical-canary-R152"
            args = SimpleNamespace(out=root / "physical-panel-armed", data=root / "data",
                                   timer=root / "timer.py", image="b"*64,
                                   cases=case, lease_root=root / "leases")
            with (patch.object(runner, "request_case_manifest", return_value=({}, "pin")),
                  patch.object(runner, "load_image_manifest", return_value=({}, "pin")),
                  patch.object(runner, "explicit_cases", return_value=(case,)),
                  patch.object(runner, "physical_case_specs", return_value={case: {}}),
                  patch.object(runner, "atomic_json") as write):
                with self.assertRaisesRegex(ValueError, "reference or truth reached"):
                    runner.prepare(args)
                write.assert_not_called()
            self.assertFalse(args.out.exists())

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

    def test_physical_staging_leaves_result_destination_unused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "reads"
            source.mkdir()
            spec = {"reads_dir": str(source), "r1": "a.gz", "r2": "b.gz"}
            for key, name in (("r1_sha256", "a.gz"), ("r2_sha256", "b.gz")):
                path = source / name
                path.write_bytes(name.encode())
                spec[key] = runner.sha256(path)
            out = root / "out"
            case_id = "physical-canary-R042"
            inputs, hashes = runner.stage_physical_canary(out, case_id, {"r042": spec})
            self.assertFalse((out / case_id).exists())
            self.assertEqual(runner._prepare_case_dir(out / case_id), out / case_id)
            self.assertEqual(runner.sha256(inputs / "reads/R1.fastq.gz"),
                             hashes["reads/R1.fastq.gz"])
            self.assertTrue((inputs / "manifest.json").is_file())

    def test_only_completed_positive_container_tree_is_comparable_ram(self):
        from benchmarks.expanded.p1_physical_score import completed_ram_origin
        record = {"status": "completed", "result": {
            "rss_sample_scope": "whole_container_process_tree", "peak_rss": 1024}}
        self.assertEqual(completed_ram_origin(record), "whole_container_sampled_rss_bytes")
        for bad in (None, 0, -1, True, 1.5):
            self.assertIsNone(completed_ram_origin({
                **record, "result": {**record["result"], "peak_rss": bad}}))
        self.assertIsNone(completed_ram_origin({**record, "status": "fail_closed"}))
        self.assertIsNone(completed_ram_origin({
            **record, "result": {**record["result"], "rss_sample_scope": "launcher"}}))

    def test_physical_final_max_scored_after_panel_validation(self):
        from benchmarks.expanded import p1_physical_score as scorer
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            projects = root / "projects.json"
            projects.write_text("{}")
            fasta = root / "hxb2.fasta"
            fasta.write_text(">test\nACGT\n")
            output = root / "conseq.csv"
            output.write_text("consensus-percent-cutoff,sequence\nMAX,ACGT\n0.1,AAAA\n")
            with (patch.object(scorer, "build_reference_panel", return_value=(("fixture", "ACGT"),)),
                  patch.object(scorer, "panel_sha256", return_value=scorer.PANEL),
                  patch.object(scorer, "best_panel_alignment", return_value={"score": 4}) as align):
                score, digest = scorer.score_final_max(root, projects=projects, hxb2=fasta)
                self.assertEqual(score, 4)
                self.assertEqual(digest, runner.sha256(output))
                align.assert_called_once_with(["ACGT"], (("fixture", "ACGT"),))
            with (patch.object(scorer, "build_reference_panel", return_value=()),
                  self.assertRaisesRegex(ValueError, "panel drift")):
                scorer.score_final_max(root, projects=projects, hxb2=fasta)

    def test_exact_physical_cohort_roster_and_subset_eligibility(self):
        ids = [f"physical-canary-R{i:03d}" for i in range(1, 199)]
        manifest = {"residual_cases": [], "control_cases": [], "physical_cohort": {
            "case_ids": ids, "spec_path": "fixture.json", "spec_sha256": "a" * 64}}
        self.assertEqual(runner.explicit_cases(manifest), tuple(ids))
        self.assertEqual(runner.physical_case_specs(manifest)[ids[41]]["case_id"], ids[41])
        for roster in (ids[:-1], ids[:-1] + [ids[0]], ids[:-1] + ["other"]):
            with self.assertRaisesRegex(ValueError, "exactly R001"):
                runner.explicit_cases({**manifest, "physical_cohort": {
                    **manifest["physical_cohort"], "case_ids": roster}})
        with self.assertRaisesRegex(ValueError, "cannot be mixed"):
            runner.explicit_cases({**manifest, "physical_canary": {"case_id": ids[0]}})
        with self.assertRaisesRegex(ValueError, "cannot include synthetic"):
            runner.explicit_cases({**manifest, "control_cases": ["synthetic"]})

    def test_physical_cohort_r042_uses_exact_alias_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "reads"
            source.mkdir()
            spec = {"reads_dir": str(source), "r1": "a.gz", "r2": "b.gz"}
            for key, name in (("r1_sha256", "a.gz"), ("r2_sha256", "b.gz")):
                path = source / name
                path.write_bytes(name.encode())
                spec[key] = runner.sha256(path)
            cid = "physical-canary-R042"
            inputs, hashes = runner.stage_physical_canary(root / "out", cid, {
                "cases": {cid: spec}})
            self.assertEqual(hashes["reads/R1.fastq.gz"], spec["r1_sha256"])
            self.assertEqual(json.loads((inputs / "manifest.json").read_text())["id"], cid)
