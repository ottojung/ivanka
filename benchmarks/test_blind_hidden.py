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
            for outcome, status in (("assembler_failure", "failed"),
                                    ("infrastructure_unavailable", "missing")):
                (arm / "case.json").write_text(json.dumps({"outcome": outcome}))
                self.assertEqual(hidden_export.arm_metrics(Path(root), "iva", None, None, {}),
                                 {"status": status, "metrics": {}})

    def test_panel_names_samples_by_number_and_parses(self):
        def fake(sample_dir, arm, aligner, scratch, missing):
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

    def test_a_candidate_failure_fails_the_open_p0_gate(self):
        ok = {"status": "success", "metrics": {"covered_alignment": "10"}}
        panel = {"physical": ["H0001"], "synthetic": [], "rows": [
            {"id": "H0001", "arms": {"ivanka": {"status": "failed", "metrics": {}}, "iva": ok}}]}
        report = hidden_export.verdicts(panel)
        self.assertFalse(report["gates"]["P0"]["done"])
        panel["rows"][0]["arms"]["ivanka"] = {"status": "success",
                                              "metrics": {"covered_alignment": "11"}}
        self.assertTrue(hidden_export.verdicts(panel)["gates"]["P0"]["checks"][0]["done"])


class OutcomeClassTest(unittest.TestCase):
    def events(self, oom_kill, status="complete"):
        return {"kernel_accounting": {"status": status, "cgroup": {
            "memory.events": f"oom 0\noom_kill {oom_kill}\n"}}}

    def test_intent_025_classes(self):
        cls = hidden_run.outcome_class
        self.assertEqual(cls({"status": "success"}), "measured")
        self.assertEqual(cls({"status": "failed", "error": "observed_rss_limit"}), "assembler_failure")
        self.assertEqual(cls({"status": "failed", "error": "wall_limit"}), "assembler_failure")
        self.assertEqual(cls({"status": "failed", "exit_code": 137, **self.events(1)}),
                         "assembler_failure")
        self.assertEqual(cls({"status": "failed", "exit_code": 137, **self.events(0)}),
                         "harness_fault")
        # Without complete accounting a SIGKILL is not proven external.
        self.assertEqual(cls({"status": "failed", "exit_code": 137,
                              **self.events(0, status="partial")}), "assembler_failure")
        self.assertEqual(cls({"status": "failed", "exit_code": 1, "error": "ValueError: x"}),
                         "assembler_failure")
        self.assertEqual(cls({"status": "failed", "exit_code": 1, "error": "identity_lost",
                              "guard_error": "identity_lost"}), "harness_fault")
        self.assertEqual(cls({"status": "failed", "exit_code": 125, "error": "spawn_failed",
                              "guard_error": "spawn_failed"}), "harness_fault")
        self.assertEqual(cls({"status": "failed", "exit_code": 0, "error": "ValueError: no conseq"}),
                         "harness_fault")
        self.assertEqual(cls({"status": "failed", "exit_code": None,
                              "error": "identity_lost", "guard_error": "identity_lost"}),
                         "harness_fault")
        self.assertEqual(cls({"status": "failed", "exit_code": 0,
                              "error": "post_score_input_drift"}), "harness_fault")

    def grants(self, outcomes, calls):
        seen = iter(outcomes)

        def grant(case_dir, dest, arm, image, timer, env, guard, hashes):
            outcome = next(seen)
            calls.append(Path(dest).name)
            Path(dest).mkdir(parents=True)
            record = {"arm": arm, "image": image, "status": "failed", "outcome": outcome}
            (Path(dest) / "grant.json").write_text(json.dumps(record))
            return record
        return grant

    def test_a_harness_fault_stops_the_run_and_resumes_at_the_next_grant(self):
        calls = []
        with tempfile.TemporaryDirectory() as root:
            run = lambda outcomes: hidden_run.run_arm(  # noqa: E731
                None, root, "iva", "img", None, None, None, None, grant=self.grants(outcomes, calls))
            with self.assertRaises(hidden_run.HarnessFault):
                run(["harness_fault"])
            case = run(["assembler_failure"])
            self.assertEqual((case["outcome"], case["counted_grant"]), ("assembler_failure", 2))
            self.assertEqual(run([]), {**case})  # counted: no further grant
        self.assertEqual(calls, ["grant-1", "grant-2"])

    def test_five_harness_faults_leave_the_arm_unavailable(self):
        calls = []
        with tempfile.TemporaryDirectory() as root:
            grant = self.grants(["harness_fault"] * 5, calls)
            for _ in range(5):
                with self.assertRaises(hidden_run.HarnessFault):
                    hidden_run.run_arm(None, root, "iva", "img", None, None, None, None, grant=grant)
            case = hidden_run.run_arm(None, root, "iva", "img", None, None, None, None, grant=grant)
        self.assertEqual(case["outcome"], "infrastructure_unavailable")
        self.assertEqual(len(case["grants"]), 5)


class GuardRecoveryTest(unittest.TestCase):
    """A restart kills a run mid-grant; the next run of the same root resumes."""

    CID = "a" * 64

    def guard(self, root):
        guard = hidden_run.Guard.__new__(hidden_run.Guard)
        guard.root, guard.env, guard.controller, guard.process = Path(root), {}, None, None
        return guard

    def open_lease(self, root, name, cid):
        from benchmarks.fail_closed_guard import lease
        owner = "hidden-" + name
        lease.append(root, {"schema": lease.SCHEMA, "lease": "p1-" + owner + "-x", "owner": owner,
                            "state": "active", "mode": "pilot", "cid": cid, "cidfile": None,
                            "pid": None, "fingerprint": None, "at_utc": 1.0})
        hidden_run.guard_stop.arm(Path(root) / f"{name}.STOP", owner)
        return "p1-" + owner + "-x"

    def proof(self, env, cid):
        return {"cid": cid, "container_removed": False, "fresh_absence_check": True,
                "method": "exact_cid_inspect",
                "absence_proof": {"observed_absent": True, "inspected_before": False,
                                  "inspected_after": False, "checked_at_utc": "now"}}

    def test_a_dead_runs_lease_is_closed_with_a_teardown_proof(self):
        from benchmarks.fail_closed_guard import lease
        with tempfile.TemporaryDirectory() as root:
            ident = self.open_lease(root, "ivanka-hidden-0123", self.CID)
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid",
                                   side_effect=self.proof) as stop:
                self.assertEqual(self.guard(root).recover(), [ident])
            stop.assert_called_once_with({}, self.CID)
            self.assertEqual(lease.latest(lease.events(root))[ident]["state"], "released")
            self.assertFalse((Path(root) / "ivanka-hidden-0123.STOP").exists())
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid") as stop:
                self.assertEqual(self.guard(root).recover(), [])
            stop.assert_not_called()

    def test_a_startup_abort_without_a_cidfile_is_closed_from_the_guard_record(self):
        # identity_lost at startup: the guard tore the container down (which
        # removed its cidfile) and left the unbound lease active for its owner.
        from benchmarks.fail_closed_guard import lease
        with tempfile.TemporaryDirectory() as root:
            name = "ivanka-hidden-cdef"
            ident = self.open_lease(root, name, None)
            cidfile = str(Path(root) / "cidfiles" / "x.cid")
            journal = lease.events(root)
            journal[-1]["cidfile"] = cidfile
            Path(lease.path(root)).unlink()
            for line in journal:
                lease.append(root, line)
            abort = {"schema": lease.SCHEMA, "event": "startup_abort", "lease_id": ident,
                     "owner": "hidden-" + name, "cidfile": cidfile, "reason": "identity_lost",
                     "lease_state": "active_unreleased", "cid": self.CID,
                     "teardown": self.proof({}, self.CID), "teardown_result": "proven"}
            lease.append(root, abort)
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid",
                                   side_effect=self.proof) as stop:
                self.assertEqual(self.guard(root).recover(), [ident])
            stop.assert_called_once_with({}, self.CID)
            self.assertEqual(lease.latest(lease.events(root))[ident]["state"], "released")
            self.assertFalse((Path(root) / f"{name}.STOP").exists())

    def test_an_unproven_startup_abort_leaves_the_lease_open(self):
        from benchmarks.fail_closed_guard import lease
        with tempfile.TemporaryDirectory() as root:
            ident = self.open_lease(root, "ivanka-hidden-0f0f", None)
            lease.append(root, {"schema": lease.SCHEMA, "event": "startup_abort",
                                "lease_id": ident, "owner": "hidden-ivanka-hidden-0f0f",
                                "cidfile": None, "cid": self.CID,
                                "teardown_result": "unproven"})
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid") as stop:
                self.assertEqual(self.guard(root).recover(), [])
            stop.assert_not_called()

    def test_a_container_that_survives_keeps_the_lease_open(self):
        from benchmarks.fail_closed_guard import lease
        from benchmarks.fail_closed_guard.teardown import TeardownError
        with tempfile.TemporaryDirectory() as root:
            ident = self.open_lease(root, "ivanka-hidden-4567", self.CID)
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid",
                                   side_effect=TeardownError("container_survived")):
                with self.assertRaises(TeardownError):
                    self.guard(root).recover()
            self.assertEqual(lease.latest(lease.events(root))[ident]["state"], "active")
            self.assertTrue((Path(root) / "ivanka-hidden-4567.STOP").exists())

    def test_a_lease_without_a_cid_is_left_for_the_watchdog(self):
        with tempfile.TemporaryDirectory() as root:
            self.open_lease(root, "ivanka-hidden-89ab", None)
            with mock.patch.object(hidden_run.guard_teardown, "stop_verified_cid") as stop:
                self.assertEqual(self.guard(root).recover(), [])
            stop.assert_not_called()

    def test_two_runs_cannot_share_a_guard_root(self):
        from benchmarks.fail_closed_guard.errors import GuardExceeded
        with tempfile.TemporaryDirectory() as root:
            holder = hidden_run.p1_harness.ExclusiveLock(Path(root) / "controller.lock")
            with holder:
                with self.assertRaises(GuardExceeded) as caught:
                    self.guard(root).__enter__()
            self.assertEqual(caught.exception.reason, "guard_root_in_use")


class ResolutionTest(unittest.TestCase):
    def test_assembler_failures_and_double_refusals_resolve(self):
        with tempfile.TemporaryDirectory() as root:
            for arm, outcome in (("iva", "assembler_failure"), ("abyss", "infrastructure_unavailable")):
                folder = Path(root) / "0000" / arm
                folder.mkdir(parents=True)
                (folder / "case.json").write_text(json.dumps({"outcome": outcome}))
            missing = {"H0001": {"abyss": {"likelihood": "refused_at_both_budgets"}}}
            self.assertEqual(hidden_export.resolutions(root, missing), {
                ("H0001", "iva", "execution"): "irreducible_assembler_failure",
                ("H0001", "abyss", "likelihood"): "not_applicable"})


if __name__ == "__main__":
    unittest.main()
