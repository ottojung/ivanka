"""End-to-end fake-subprocess tests for production remap dispatch wiring."""
import dataclasses
import hashlib
import json
import tempfile
import time
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_execution
from assembler_bench import px_remap_dispatch as dispatch
from assembler_bench import remap_pilot_cli as cli
from assembler_bench import remap_pilot_controller as ctl
from assembler_bench import remap_runner
from fail_closed_guard import heartbeat

OPERATOR = "px-integration-test-owner"
GRAPH_ROOT_NOTE = "fake graphroot"


class FakeProbes:
    def __init__(self, *, stop_armed=True):
        self.stop_armed = stop_armed

    def disk_free(self, path, *, reserve_bytes=None):
        return 100 * 1024 ** 3

    def lock_free(self, path):
        return True

    def stop(self, path):
        return {"armed": self.stop_armed,
                "owner": OPERATOR if self.stop_armed else None}

    def watchdog(self, path, graphroot, snapshot=None):
        return {"ready": True}


class RemapDispatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.guard = self.root / "guard"
        self.guard.mkdir()
        graphroot = self.root / "store"
        runroot = self.root / "runroot"
        graphroot.mkdir()
        runroot.mkdir()
        self.storage_conf = self.root / "storage.conf"
        self.storage_conf.write_text(
            '[storage]\ngraphroot = "%s"\nrunroot = "%s"\n' % (graphroot, runroot))
        self.config = dataclasses.replace(
            cli.ReadinessConfig(), guard_root=self.guard,
            watchdog_path=self.guard / ".watchdog-alive.json",
            storage_conf=self.storage_conf,
            lock_path=self.root / ".global-worker.lock",
            stop_path=self.root / ".remap-pilot.STOP",
            manifest_path=self.root / "readback.json",
            manifest_sha256="a" * 64)
        now = time.time()
        self.alive = {"schema": heartbeat.ALIVE_SCHEMA, "at_utc": now,
                      "pid": 4242, "fingerprint": [12345, 4026532737],
                      "graphroot": str(graphroot)}
        (self.guard / ".watchdog-alive.json").write_text(json.dumps(self.alive))
        self.r1 = self.root / "R1.fastq.gz"
        self.r2 = self.root / "R2.fastq.gz"
        self.r1.write_bytes(b"@r1\nACGT\n+\n!!!!\n")
        self.r2.write_bytes(b"@r2\nTGCA\n+\n!!!!\n")
        self.hashes = {"R1": hashlib.sha256(self.r1.read_bytes()).hexdigest(),
                       "R2": hashlib.sha256(self.r2.read_bytes()).hexdigest()}
        self.panel = self.root / "panel.json"
        self.panel.write_bytes(b"fake-posthoc-panel")
        self.grant_path = self.root / "remap-grant.json"
        self.grant = {"schema": dispatch.GRANT_SCHEMA,
                      "issue": cli.ISSUE_ID, "operator": OPERATOR,
                      "aliases": ["R001"], "panel_path": str(self.panel),
                      "panel_sha256": remap_runner.PANEL_SHA256,
                      "expires_at_utc": time.time() + 3600,
                      "acceptance_effect": "none"}
        self.grant_path.write_text(json.dumps(self.grant))
        self.arm = {"tool_id": sched.REMAP_TOOL_ID, "cohort": "physical",
                    "alias": "R001", "input_sha256": dict(self.hashes),
                    "manifest_sha256": "d" * 64,
                    "image_sha256": remap_runner.IMAGE_ID,
                    "source_commit": remap_runner.SOURCE_COMMIT}
        self.case = SimpleNamespace(
            alias="R001", cohort="physical", r1=self.r1, r2=self.r2,
            input_hashes=lambda: dict(self.hashes))

    def _patches(self, admitted=True):
        """Fake only the host probes and the guarded subprocess boundary."""
        def readiness(*, alias, reads_dir, attempt_dir, cidfile, stamp, token,
                      config=None, probes=None, snapshot=None):
            reads = sorted(Path(reads_dir).iterdir())
            hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest()
                      for name, path in zip(("R1", "R2"), reads)
                      if path.is_file()}
            plan = {
                "schema": remap_runner.PLAN_SCHEMA, "tool_id": remap_runner.TOOL_ID,
                "label": remap_runner.LABEL, "method_kind": remap_runner.METHOD_KIND,
                "de_novo": False, "executed": False,
                "qualification_claim": "NONE",
                "run_id": f"remap-real-{stamp.lower()}-{token}",
                "cohort": "real", "alias": alias,
                "attempt_id": f"remap-{alias}-{stamp}-{token}",
                "argv": ["micall", "analyze", "sample", "--all_projects"],
                "argv_sha256": "b" * 64,
                "guard": dict(remap_runner.GUARD),
                "source": {"commit": remap_runner.SOURCE_COMMIT,
                           "tree": remap_runner.SOURCE_TREE,
                           "sample_py_sha256": remap_runner.SAMPLE_PY_SHA256,
                           "projects_json_sha256": remap_runner.PROJECTS_JSON_SHA256},
                "image": {"id": remap_runner.IMAGE_ID,
                          "digest": remap_runner.IMAGE_DIGEST,
                          "reuse": "frozen-clinical-base", "rebuilt": False},
                "reference": {"panel_sha256": remap_runner.PANEL_SHA256,
                              "panel_role": "post_hoc_scoring_panel_only_never_mounted",
                              "reconstruction_assets": "packaged-projects.json-in-frozen-base",
                              "reconstruction_assets_sha256": remap_runner.PROJECTS_JSON_SHA256,
                              "truth_mounted": False,
                              "synthetic_truth_mounted": False,
                              "scoring_panel_mounted": False},
                "inputs": {"canonical_manifest_sha256": "d" * 64,
                           "paired_input_sha256": "c" * 64,
                           "read_sha256": hashes,
                           "read_basenames": [p.name for p in reads],
                           "read_mount_entries": [p.name for p in reads]},
                "outputs": {"unstitched_contigs": "not-applicable"}}
            if not admitted:
                return {"admitted": False, "blockers": ["stop_not_armed"],
                        "plan": plan, "inputs": {}, "shared_guard": {}}
            return {"admitted": True, "blockers": [], "plan": plan,
                    "preflight": {"admitted": True, "reasons": []},
                    "inputs": {"cohort": "real", "read_sha256": hashes,
                               "read_basenames": [p.name for p in reads]},
                    "shared_guard": {"stop": {"armed": True,
                                              "owner": OPERATOR}}}

        def checker(path, *, config, graphroot, snapshot=None, clock=None):
            def verify():
                record = json.loads(Path(path).read_bytes())
                if record.get("schema") != cli.WATCHDOG_CHECKER_SCHEMA:
                    raise ValueError("fake_checker_schema")
                return record
            return verify

        calls = []

        def execute(pilot_case, *, plan, preflight_result, output_dir,
                    attempt_dir, operator_owner, stop_path, watchdog_ready,
                    guard_root):
            # Stand-in for the guarded subprocess: validate the freshly
            # generated, case-bound gate records before allowing execution.
            token = plan["run_id"].split("-", 3)[3]
            cli._load_authorization(
                Path(attempt_dir) / "authorization.json",
                operator=operator_owner, alias=plan["alias"],
                run_id=plan["run_id"], token=token,
                graphroot=str(self.root / "store"))
            watchdog_ready()
            calls.append(plan["alias"])
            receipt = remap_runner.build_receipt(
                plan, status="failed", failure_reason="fake_subprocess_exit")
            ctl.retain_case_artifacts(attempt_dir=Path(attempt_dir),
                                      receipt=receipt)
            return receipt

        return (
            patch.object(cli, "build_readiness_report", side_effect=readiness),
            patch.object(cli, "_watchdog_checker", side_effect=checker),
            patch.object(cli, "digest_file",
                         return_value=remap_runner.PANEL_SHA256),
            (calls, execute))

    def test_fresh_gates_and_immutable_receipt_are_produced(self):
        patches = self._patches(admitted=True)
        with patches[0], patches[1], patches[2]:
            dispatcher = dispatch.RemapDispatch(
                self.root, grant_path=self.grant_path, config=self.config,
                probes=FakeProbes())
            # Inject the fake guarded subprocess at the controller boundary.
            dispatcher.execute = patches[3][1]
            report = dispatcher(self.arm, self.case)

        self.assertEqual(report["outcome"], "failure")
        self.assertEqual(report["failure_reason"], "fake_subprocess_exit")
        self.assertEqual(patches[3][0], ["R001"])
        receipt = sched.verify_remap_receipt(self.root, self.arm)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt["status"], "failed")
        self.assertFalse((self.root / "receipts" / "micall-remap-physical-R001.json").exists())

    def test_blocked_readiness_defers_without_receipt(self):
        patches = self._patches(admitted=False)
        with patches[0], patches[1], patches[2]:
            dispatcher = dispatch.RemapDispatch(
                self.root, grant_path=self.grant_path, config=self.config,
                probes=FakeProbes(stop_armed=False))
            dispatcher.execute = patches[3][1]
            report = dispatcher(self.arm, self.case)
        self.assertEqual(report["outcome"], "deferred")
        self.assertIn("remap_stop_not_armed_by_owner", report["blockers"])
        self.assertFalse(
            (self.root / sched.REMAP_RECEIPT_DIR / "R001.json").exists())
        self.assertEqual(patches[3][0], [])


class LiveCLIIntegrationTests(unittest.TestCase):
    def test_supervise_cli_wires_default_remap_dispatch(self):
        """The armed live CLI, not a caller, supplies the production adapter."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root / "registry.json"
            registry.write_text("{}")
            panel = root / "panel.json"
            panel.write_text("{}")
            argv = ["px_execution", "--registry", str(registry),
                    "--root", str(root), "--supervise", "--armed",
                    "--remap-grant", str(panel)]
            captured = {}

            class FakeSupervisor:
                def __init__(self, *args, **kwargs):
                    captured.update(kwargs)

                def start(self, *, armed=False):
                    return {"status": "test"}

            with (patch("sys.argv", argv),
                  patch.object(px_execution.exploratory_policy, "checked",
                               return_value={"storage_baseline_sha256": "a" * 64,
                                             "policy": {}}),
                  patch.object(px_execution, "checked_baseline",
                               return_value=root / "baseline.json"),
                  patch.object(px_execution.sup, "BackgroundSupervisor",
                               FakeSupervisor)):
                px_execution.main()
            runner = captured.get("remap_runner")
            self.assertIsInstance(runner, dispatch.RemapDispatch)
            self.assertEqual(runner.grant_path, panel)


if __name__ == "__main__":
    unittest.main()
