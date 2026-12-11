"""A third failed attempt is preserved beside the published failure, not over it."""
import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_cohort_ingest as ingest
from assembler_bench import px_retry_authorization as auth
from assembler_bench import px_failed_accounting as failed
from test_kernel_accounting import record


def arm(alias="PX-R001"):
    return {"tool_id": "minia", "cohort": "physical", "alias": alias,
            "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
            "source_commit": "c" * 40, "adapter_commit": "d" * 40,
            "image_sha256": "e" * 64}


def kernel(peak_mib):
    measured = record()
    measured["cgroup"]["memory.peak"] = str(int(peak_mib * 1048576))
    return measured


class FailedAttemptHistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.arm = arm()
        for _ in range(2):
            sched.record_outcome(self.root, self.arm, None, "failure",
                                 failure_reason="identity_lost",
                                 runner_attestation={"kernel_accounting": kernel(1)})
        self.second = sched.verify_receipt(self.root, self.arm)
        sched.write_resource(self.root, self.arm, self.second)
        self.previous = ingest._failed_case(
            self.root, sched.receipt_id(self.arm), self.second, self.arm, "real", "R001")
        guard = {auth.guard_source.RESERVE_SOURCE: "1" * 64}
        with patch.object(auth.guard_source, "verify", return_value=guard):
            auth.authorize(self.root, self.arm)
            auth.claim(self.root, self.arm)
        self.third = sched.record_outcome(
            self.root, self.arm, None, "failure", failure_reason="wall_limit",
            runner_attestation={"kernel_accounting": kernel(2)})
        sched.write_resource(self.root, self.arm, self.third)
        self.candidate = ingest._failed_case(
            self.root, sched.receipt_id(self.arm), self.third, self.arm, "real", "R001")
        self.canonical_sha = hashlib.sha256(
            sched.receipt_path(self.root, self.arm).read_bytes()).hexdigest()

    def published(self):
        cases = [copy.deepcopy(self.previous)]
        self.assertTrue(ingest.reconcile_case(
            cases, self.candidate, self.root, self.third))
        return cases[0]

    def test_third_failure_is_appended_without_replacing_the_first(self):
        cases = [copy.deepcopy(self.previous)]
        self.assertTrue(ingest.reconcile_case(
            cases, self.candidate, self.root, self.third))
        case = cases[0]
        from assembler_bench import px_failed_history as history
        self.assertEqual({k: case[k] for k in self.previous}, self.previous)
        self.assertEqual(case[failed.KEY], self.previous[failed.KEY])
        entries = case[history.KEY]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["case"], self.candidate)
        self.assertEqual(entries[0]["receipt_sha256"], self.canonical_sha)
        self.assertNotEqual(entries[0]["case"][failed.KEY], case[failed.KEY])
        self.assertEqual(history.latest(case), self.candidate)
        self.assertEqual(history.validate(case), entries)

    def test_repeat_reconciliation_is_idempotent(self):
        case = self.published()
        self.assertEqual(case, self.published())
        self.assertFalse(ingest.reconcile_case(
            [case], self.candidate, self.root, self.third))
        self.assertEqual(case, self.published())

    def test_changed_or_unbound_history_is_rejected(self):
        from assembler_bench import px_failed_history as history
        case = self.published()
        changed = copy.deepcopy(case)
        changed[history.KEY][0]["case"][failed.KEY]["values"][
            "kernel_instructions_total"] = 1
        with self.assertRaises(ValueError):
            ingest.reconcile_case([changed], self.candidate, self.root, self.third)
        preserved = sched.attempt_path(self.root, self.arm, 2)
        original = preserved.read_bytes()
        try:
            preserved.write_bytes(original + b"\n")
            with self.assertRaises(ValueError):
                ingest.reconcile_case([case], self.candidate, self.root, self.third)
        finally:
            preserved.write_bytes(original)

    def test_archive_and_readback_use_the_latest_attempt(self):
        from assembler_bench import px_failed_history as history
        from assembler_bench import px_measured_public as measured
        from assembler_bench import px_public_versions as versions
        from assembler_bench import px_history_validation as validation
        case = self.published()
        self.assertEqual(measured.check_case(case, self.candidate), case)
        identifier = sched.receipt_id(self.arm)
        entries = {identifier: self.canonical_sha}
        versions._archived_failure(
            self.root, self.arm["tool_id"], case, self.arm["image_sha256"], entries)
        version = {"image_sha256": case["image_sha256"],
                   "source_commit": case["source_commit"],
                   "adapter_commit": case["adapter_commit"],
                   "measured_cases_sha256": "a" * 64, "cases": [case]}
        validation.check_version(version)
        broken = copy.deepcopy(version)
        broken["cases"][0][history.KEY][0]["case"]["outcome"] = "success"
        with self.assertRaises(ValueError):
            validation.check_version(broken)

    def test_failed_attempt_history_is_rendered(self):
        node = subprocess.run(["which", "node"], capture_output=True, text=True)
        if node.returncode:
            self.skipTest("Node unavailable")
        views = Path(__file__).resolve().parents[1] / "site/bench/compare_views.js"
        ranks = views.with_name("rankings.js")
        case = self.published()
        from assembler_bench import px_failed_history as history
        evidence = {
            "attempt": case["attempt"],
            "failed_attempt_kernel": {
                "schema": failed.SCHEMA,
                "values": {"kernel_instructions_total": 222}},
            history.KEY: [{
                "schema": history.SCHEMA, "receipt_sha256": "a" * 64,
                "case": {
                    "attempt": case[history.KEY][0]["case"]["attempt"],
                    "failed_attempt_kernel": {
                        "schema": failed.SCHEMA,
                        "values": {"kernel_instructions_total": 111}}}}]}
        script = """
const assert=require("node:assert/strict"),V=require(process.argv[1]);
const key="kernel_instructions_total",tool="minia";
const snapshot={metric_catalog:{[key]:{label:"Kernel instructions",unit:"instructions",
 stage:"Kernel",description:"Test",denominator:"Attempt",suggested_direction:"lower"}}};
const evidence=%s;
const run={cohort:"real",tools:[tool],samples:[{alias:"R001",failures:[tool],
 score:{[tool]:null},diagnostics:{[tool]:{}},measurement_evidence:{[tool]:evidence}}]};
const html=V.sampleTable(run,snapshot,"R001",tool,null);
assert(html.includes("failed attempt 2"));
assert(html.includes("failed attempt 3"));
assert(html.includes("111"));
assert(html.includes("222"));
""" % json.dumps(evidence)
        result = subprocess.run([node.stdout.strip(), "-e", script,
                                 str(views), str(ranks)],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
