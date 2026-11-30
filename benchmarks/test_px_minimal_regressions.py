"""Small, hermetic PX regressions: scheduling, binding, resume and Intent 018."""
import tempfile
import unittest
from pathlib import Path

from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_disk_retry_admission as admission
from assembler_bench import px_remap_dispatch, px_supervisor as sup, remap_guarded_exec as gexec
from assembler_bench import remap_runner


def arm(tool, cohort, alias="R001", image="b" * 64):
    return {"tool_id": tool, "cohort": cohort, "alias": alias,
            "source_commit": "a" * 40, "adapter_commit": "c" * 40,
            "image_sha256": image, "input_sha256": "d" * 64}


class PxMinimalRegressions(unittest.TestCase):
    def test_aggregate_catchup_serves_laggard_first(self):
        plan = {"tools": ["minia", "skesa"],
                "expected_counts": {"physical": 2, "synthetic": 2}}
        pending = ([arm("skesa", c, str(i)) for c in sched.COHORTS for i in range(2)]
                   + [arm("minia", c, str(i)) for c in sched.COHORTS for i in range(1)])
        order = list(sup.balanced_pending(plan, pending))
        self.assertEqual(len(order), len(pending))
        self.assertEqual({x["tool_id"] for x in order}, {"minia", "skesa"})
        self.assertEqual(order[0]["tool_id"], "skesa")

    def test_replacement_catchup_does_not_starve_next_laggard(self):
        plan = {"tools": ["savage-denovo", "micall-remap", "skesa"],
                "expected_counts": {"physical": 10, "synthetic": 10}}
        pending = []
        for tool, already in (("savage-denovo", 0), ("micall-remap", 3), ("skesa", 8)):
            for cohort in sched.COHORTS:
                pending.extend(arm(tool, cohort, str(i)) for i in range(already, 10))
        first = list(sup.balanced_pending(plan, pending))[:4]
        self.assertEqual(sum(a["tool_id"] == "savage-denovo" for a in first), 3)
        self.assertEqual(sum(a["tool_id"] == "micall-remap" for a in first), 1)
        self.assertNotIn("skesa", {a["tool_id"] for a in first})

    def test_deferred_peer_does_not_block_other_tools(self):
        pending = sup._Pending([arm("skesa", "physical", "R001"),
                                arm("micall-remap", "physical", "R001",
                                    sched.REMAP_TOOL_ID)])
        pending.remap_state = {
            "feedback": (pending[1], "deferred"),
            "deferred_aliases": set(), "remap_requeued": [],
            "remap_boundary_blocked": False, "boundary_retries": 0,
        }
        served = list(sup.balanced_pending({"tools": ["skesa"]}, pending))
        self.assertEqual(served[0]["tool_id"], "skesa")
        self.assertIn("micall-remap", [x["tool_id"] for x in served])

    def test_per_case_remap_binding_rejects_wrong_alias(self):
        case = arm(sched.REMAP_TOOL_ID, "physical", "R002", remap_runner.IMAGE_ID)
        case.update(manifest_sha256="e" * 64)
        inputs = {
            "canonical_manifest_sha256": case["manifest_sha256"],
            "read_sha256": case["input_sha256"],
            "original_input_binding": {
                "alias": "R002", "cohort": "real", "source_verified": True,
                "original_manifest_sha256": gexec.ORIGINAL_MANIFEST_SHA256,
                "read_sha256": case["input_sha256"],
            },
        }
        receipt = {
            "schema": remap_runner.RECEIPT_SCHEMA, "alias": "R002",
            "cohort": "real", "status": "measured",
            "qualification_claim": "NONE", "de_novo": False,
            "inputs": inputs,
            "image": {"id": remap_runner.IMAGE_ID,
                      "digest": remap_runner.IMAGE_DIGEST},
            "source": {"commit": case["source_commit"]},
        }
        receipt["receipt_sha256"] = remap_runner.digest(receipt)
        self.assertIsNotNone(sched.verify_remap_receipt_data(receipt, case))
        inputs["original_input_binding"]["alias"] = "H001"
        receipt["receipt_sha256"] = remap_runner.digest(receipt)
        self.assertIsNone(sched.verify_remap_receipt_data(receipt, case))

    def test_terminal_receipt_is_not_resumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("minia", "physical", "R001")
            sched.record_outcome(root, case, None, "failure",
                                 failure_reason="no_contigs")
            plan = {"pending": [case], "remap_arms": []}
            self.assertEqual(sched.resume(plan, root), [])

    def test_no_free_space_gate_or_real_sleep(self):
        from unittest.mock import patch
        def exploding_available(_path):
            raise OSError("statvfs unavailable")
        with patch.object(sched, "admit_arm", return_value={
                "free_bytes": None, "admitted_reservation_bytes": 1024}):
            decision = admission.evaluate({}, {}, Path("/tmp"), 1024,
                                          available=exploding_available)
        self.assertEqual(decision["action"], "retry")
        self.assertEqual(decision["reason"], "disk_space_gate_removed")
        self.assertIsNone(decision["free_bytes"])
        stamp, token, run_id = px_remap_dispatch._run_identity("R002", 1796025000)
        self.assertIsNotNone(remap_runner.RUN_ID.fullmatch(run_id))
        self.assertIn("r002", token)


if __name__ == "__main__":
    unittest.main()
