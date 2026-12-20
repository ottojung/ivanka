"""Failed executions have inspectable resource use, never comparable scores."""
import copy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from assembler_bench import px_cohort_scheduler as sched, px_cohort_ingest as ingest
from assembler_bench import px_failed_accounting as failed, px_measured_public as history
from test_kernel_accounting import record


class FailedAccountingTests(unittest.TestCase):
    def test_actual_receipt_and_additive_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arm = dict(tool_id="savage-denovo", cohort="physical", alias="PX-R001",
                       source_commit="a"*40, adapter_commit="b"*40, image_sha256="c"*64,
                       input_sha256={"R1": "d"*64, "R2": "e"*64})
            receipt = sched.record_outcome(root, arm, None, "failure",
                failure_reason="wall_limit", runner_attestation={"kernel_accounting": record()})
            sched.write_resource(root, arm, receipt)
            path = sched.receipt_path(root, arm)
            original = path.read_bytes()
            case = ingest._failed_case(root, sched.receipt_id(arm), receipt, arm, "real", "R001")
            data = case[failed.KEY]
            self.assertEqual(data["values"]["kernel_instructions_total"], 10)
            self.assertNotIn("kernel_instructions_total", case["diagnostics"])
            old = {k: v for k, v in case.items() if k != failed.KEY}
            preserved = copy.deepcopy(old)
            self.assertEqual(history.check_case(old, case), case)
            self.assertEqual(old, preserved)
            self.assertTrue(ingest.reconcile_case([old], case, root, receipt))
            self.assertEqual(old, case)
            self.assertFalse(ingest.reconcile_case([old], case, root, receipt))
            self.assertEqual(path.read_bytes(), original)
            tampered = copy.deepcopy(case)
            tampered[failed.KEY]["values"]["kernel_instructions_total"] = 1
            with self.assertRaisesRegex(ValueError, "observation changed"):
                ingest.reconcile_case([old], tampered, root, receipt)

    def test_no_invented_or_incomplete_values(self):
        self.assertIsNone(failed.observation({"outcome": "failure"}))
        self.assertIsNone(failed.observation({"outcome": "success", "kernel_accounting": record()}))
        incomplete = dict(record(), status="incomplete")
        self.assertIsNone(failed.observation({"outcome": "failure", "kernel_accounting": incomplete}))
        value = failed.observation({"outcome": "failure", "kernel_accounting": record()})
        with self.assertRaises(ValueError):
            failed.validate(value, "success")
        bad = copy.deepcopy(value)
        bad["values"]["alignment"] = 999
        with self.assertRaises(ValueError):
            failed.validate(bad, "failure")
        old = {"outcome": "failure", "score": None, "image_sha256": "a"*64}
        with self.assertRaisesRegex(ValueError, "differs from published"):
            failed.extend(old, dict(old, image_sha256="b"*64, **{failed.KEY: value}))
        # A later failed attempt of the same published arm leaves it unchanged.
        later = dict(old, attempt=3, failure_reason="identity_lost", **{failed.KEY: value})
        published = copy.deepcopy(old)
        self.assertFalse(failed.extend(old, later))
        self.assertEqual(old, published)
        self.assertNotIn(failed.KEY, old)

    def test_sample_modal_and_rankings_separate(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node unavailable")
        views = Path(__file__).resolve().parents[1] / "site/bench/compare_views.js"
        script = """
const assert=require('node:assert/strict'),V=require(process.argv[1]),R=require(process.argv[2]);
const key='kernel_instructions_total',tool='savage-denovo';
const snapshot={metric_catalog:{[key]:{label:'Retired CPU instructions',unit:'instructions',
 stage:'Kernel',description:'Hardware',denominator:'Attempt',suggested_direction:'lower'}}};
const run={cohort:'real',tools:[tool],samples:[
 {alias:'R001',failures:[tool],score:{[tool]:null},diagnostics:{[tool]:{}},
  measurement_evidence:{[tool]:{failed_attempt_kernel:{schema:'ivanka.px.failed-attempt-kernel.v1',
    values:{[key]:128300000000000}}}}},
 {alias:'R002',failures:[],score:{[tool]:10},diagnostics:{[tool]:{[key]:10230000000000}}}]};
const html=V.sampleTable(run,snapshot,'R001',tool,null);
assert(html.includes('resources consumed by failed attempt'));
assert(html.includes('128,300,000,000,000'));
assert(html.includes('excluded from comparisons and rankings'));
assert.deepEqual(R.measurements(run,snapshot,key,tool).map(x=>x.id),['R002']);
assert(!V.sampleTable(run,snapshot,'R002',tool,null).includes('failed attempt'));
"""
        result = subprocess.run([node, "-e", script, str(views),
            str(views.with_name("rankings.js"))], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
