"""Candidate runs on calibrated replacement inputs (intent 024 cohort).

The candidate's sealed terminals on a pinned calibration plan publish as
input variants of the parent alias, exactly like frozen rival calibration.
Nothing here launches, grants, or invents a score.
"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import version_publication as v
from benchmarks.expanded import calibration_readback as rb


class CoreCalibrationPublicationTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.campaign = self.root / "campaign.json"
        self.plan = self.root / "plan.json"
        self.plan.write_text("{}")
        self.plan_sha = v.digest(self.plan.read_bytes())
        self.doc = {"schema": "ivanka.core.parallel-campaign.v1", "armed": True,
                    "calibration_rival": None, "candidate_source_commit": "a" * 40,
                    "candidate_image": "b" * 64, "calibration_plan_sha256": self.plan_sha,
                    "receipt_sha256": "c" * 64, "explicit_case_list": ["fixture-s001-bg180"]}
        self.campaign.write_bytes(v.encode(self.doc))
        self.spec = {"schema": v.CORE_CALIBRATION, "campaign_path": str(self.campaign),
                     "campaign_sha256": v.digest(self.campaign.read_bytes()),
                     "plan_path": str(self.plan), "plan_sha256": self.plan_sha}

    def register(self, **kw):
        return v.register_core_calibration(self.root, self.plan, self.plan_sha,
                                           registry=self.root, **kw)

    def test_registration_binds_campaign_plan_and_measured_image(self):
        with patch.object(rb.execution, "load_plan") as load, patch.object(
                v, "_ivanka_image_published", return_value=True):
            request = self.register()
        self.assertEqual(load.call_args.args[-1], self.doc["explicit_case_list"])
        req = json.loads((self.root / "requests" / (request + ".json")).read_bytes())
        self.assertEqual(req["kind"], "core-calibration")
        self.assertFalse(req["preferred"])
        self.assertEqual(v.pinned(req["path"], req["sha256"]), self.spec)
        with self.assertRaisesRegex(ValueError, "automatic default"):
            v.register("core-calibration", Path(req["path"]), req["sha256"],
                       registry=self.root, preferred=True)

    def test_registration_accepts_verified_new_image(self):
        from benchmarks.expanded import p1_bounded_pilot_runner as runner
        receipt = self.root / "receipt.json"
        with patch.object(rb.execution, "load_plan"), patch.object(
                runner, "require_portable_image_identity_verified") as verify:
            self.register(portable_receipt=receipt)
        verify.assert_called_once_with("a" * 40, "b" * 64, postbuild_receipt=receipt,
                                       postbuild_receipt_sha256="c" * 64)

    def test_no_registration_of_rival_unarmed_unmeasured_or_changed_plan(self):
        for bad in ({"armed": False}, {"calibration_rival": "haploflow"},
                    {"calibration_plan_sha256": "d" * 64}, {"explicit_case_list": []}):
            self.campaign.write_bytes(v.encode({**self.doc, **bad}))
            with patch.object(rb.execution, "load_plan"), patch.object(
                    v, "_ivanka_image_published", return_value=True), \
                    self.assertRaises(ValueError, msg=json.dumps(bad)):
                self.register()
        self.campaign.write_bytes(v.encode(self.doc))
        with patch.object(rb.execution, "load_plan"), patch.object(
                v, "_ivanka_image_published", return_value=False), \
                self.assertRaisesRegex(ValueError, "no published measurement"):
            self.register()
        self.plan.write_text('{"changed":true}')
        with patch.object(v, "_ivanka_image_published", return_value=True), \
                self.assertRaisesRegex(ValueError, "digest"):
            self.register()
        self.assertFalse((self.root / "requests").exists())

    def test_pending_and_deferred_are_not_measurements(self):
        with patch.object(rb, "collect", return_value={"records": [], "pending": ["fixture"],
                                                       "deferred": [{}]}) as collect:
            self.assertEqual(v.core_calibration_versions({"preferred": False}, self.spec), [])
        self.assertEqual(collect.call_args.kwargs["tool"], "ivanka")
        self.assertEqual(collect.call_args.kwargs["receipt_sha"], "c" * 64)
        with self.assertRaisesRegex(ValueError, "invalid core calibration source"):
            v.core_calibration_versions({"preferred": False}, {**self.spec, "schema": v.CALIBRATION})

    def test_terminal_failure_has_variant_identity_and_no_numeric_metrics(self):
        hashes = {"reads/R1.fastq.gz": "d" * 64, "reads/R2.fastq.gz": "e" * 64}
        folder = self.root / "result" / "fixture-s001-bg180"
        folder.mkdir(parents=True)
        row = folder / "case.json"
        row.write_text("{}")
        seal = folder / "terminal_evidence.json"
        seal.write_text("{}")
        record = {"tool": "ivanka", "source_commit": "a" * 40, "image": "b" * 64,
                  "plan_sha256": self.plan_sha, "case": folder.name, "parent": "fixture-s001",
                  "candidate_sha256": hashes, "status": "failed", "evidence_root": str(folder),
                  "case_sha256": v.digest(row.read_bytes()),
                  "terminal_sha256": v.digest(seal.read_bytes())}
        plan = {"candidate_root": str(self.root),
                "cases": {folder.name: {"parent_id": "fixture-s001", "candidate_sha256": hashes}}}
        with patch.object(rb, "collect", return_value={"records": [record]}), patch.object(
                rb.execution, "load_plan", return_value=plan), patch.object(
                rb.historical, "verify_row", return_value={"status": "failed"}), patch.object(
                v, "canonical", return_value={"fixture-s001": ("H001", "f" * 64, "fixture")}):
            result = v.core_calibration_versions({"preferred": False}, self.spec)
            v.validate(result)
            self.assertEqual(result[0]["tool"], "ivanka")
            arm = result[0]["cases"][0]
            self.assertTrue(arm["canonical_alias"].startswith("H001-"))
            self.assertEqual(arm["input_variant"], arm["input_sha256"])
            self.assertEqual(arm["outcome"], "failure")
            self.assertIsNone(arm["covered_score"])
            row.write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, "digest"):
                v.core_calibration_versions({"preferred": False}, self.spec)


    def test_host_interruption_is_left_pending_for_its_rerun(self):
        hashes = {"reads/R1.fastq.gz": "d" * 64, "reads/R2.fastq.gz": "e" * 64}
        folder = self.root / "result" / "fixture-s001-bg180"
        folder.mkdir(parents=True)
        (folder / "case.json").write_text("{}")
        (folder / "terminal_evidence.json").write_text("{}")
        record = {"tool": "ivanka", "source_commit": "a" * 40, "image": "b" * 64,
                  "plan_sha256": self.plan_sha, "case": folder.name, "parent": "fixture-s001",
                  "candidate_sha256": hashes, "status": "failed", "evidence_root": str(folder),
                  "case_sha256": v.digest(b"{}"), "terminal_sha256": v.digest(b"{}")}
        plan = {"candidate_root": str(self.root),
                "cases": {folder.name: {"parent_id": "fixture-s001", "candidate_sha256": hashes}}}
        for arm in ({"status": "failed", "error": "watchdog_failed", "exit_code": None},
                    {"status": "failed", "error": "heartbeat_stale", "exit_code": None,
                     "score": None},
                    dict(KILLED)):
            guard = {"guard": {"status": "fail_closed"}} if arm["error"] == "heartbeat_stale" else {}
            (folder / "case.json").write_text(json.dumps(guard))
            record["case_sha256"] = v.digest((folder / "case.json").read_bytes())
            with patch.object(rb, "collect", return_value={"records": [record]}), patch.object(
                    rb.execution, "load_plan", return_value=plan), patch.object(
                    rb.historical, "verify_row", return_value=arm), patch.object(
                    v, "canonical", return_value={"fixture-s001": ("H001", "f" * 64, "fixture")}):
                self.assertEqual(v.core_calibration_versions({"preferred": False}, self.spec), [])

    def test_external_kill_needs_sigkill_and_a_clean_kernel_record(self):
        self.assertTrue(v.external_kill(KILLED))
        self.assertTrue(v.infrastructure_interruption(KILLED, {"status": "completed"}))
        oom = dict(KILLED, kernel_accounting={"status": "complete", "cgroup": {
            "memory.events": EVENTS.replace("oom_kill 0", "oom_kill 1")}})
        for arm in (oom, dict(KILLED, exit_code=1), dict(KILLED, error="memory_limit"),
                    dict(KILLED, kernel_accounting={"status": "partial", "cgroup": {
                        "memory.events": EVENTS}}),
                    dict(KILLED, kernel_accounting={}), dict(KILLED, score=1.0)):
            self.assertFalse(v.external_kill(arm), arm)
            self.assertFalse(v.infrastructure_interruption(arm, {"status": "completed"}), arm)


EVENTS = "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0"
# A container SIGKILLed from outside mid-run: no timing file, no OOM in its own accounting.
KILLED = {"status": "failed", "exit_code": 137, "score": None,
          "error": "FileNotFoundError: [Errno 2] No such file or directory: '.../timing.json'",
          "kernel_accounting": {"status": "complete", "cgroup": {"memory.events": EVENTS}}}


if __name__ == "__main__":
    unittest.main()
