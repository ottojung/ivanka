"""Fresh release planning preserves the immutable selection and grant history."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import p0_p1_fresh_release_plan as f


class FreshPlan(unittest.TestCase):
    def fixture(self, root):
        def file(name):
            path = root / name
            path.write_text(name)
            return str(path), f.core.sha(path)
        runner, runner_pin = file("candidate-runner")
        rival, rival_pin = file("rival-runner")
        receipt, receipt_pin = file("candidate-receipt")
        rival_receipt, rival_receipt_pin = file("rival-receipt")
        plan, plan_pin = file("calibration-plan")
        inv = {"schema": f.queue.selected.SCHEMA, "all_witnessed": True,
               "cohort_adopted": False, "qualification_claim": False,
               "original_candidate_cases": [f"family-s{i:03d}" for i in range(462)],
               "unresolved_parents": [],
               "replacement_candidate_cases": [
                   {"case": f"family-s{i:03d}-bg180", "parent": f"family-s{i:03d}",
                    "plan_path": plan, "plan_sha256": plan_pin}
                   for i in (462, 463)],
               "replacement_rival_pending_groups": []}
        for tool, char in (("iva", "c"), ("spades", "d")):
            inv["replacement_rival_pending_groups"].append({
                "tool": tool, "source": char*40, "image": char*64,
                "receipt_path": rival_receipt, "receipt_sha256": rival_receipt_pin,
                "plan_path": plan, "plan_sha256": plan_pin,
                "cases": [r["case"] for r in inv["replacement_candidate_cases"]]})
        contract = {"tool": "ivanka", "source": "a"*40, "image": "b"*64,
                    "runner_path": runner, "runner_sha256": runner_pin,
                    "receipt_path": receipt, "receipt_sha256": receipt_pin}
        path = root / "inventory.json"
        path.write_text(json.dumps(inv))
        options = {"inventory_path": path, "inventory_pin": f.core.sha(path),
                   "owner": "release", "rival_runner": rival,
                   "rival_runner_pin": rival_pin, "grants": []}
        return inv, contract, options

    def grant(self, case, tool="iva", char="c"):
        return ("e"*64, "f"*64, {
            "cases_sha256": hashlib.sha256(json.dumps([case], sort_keys=True).encode()).hexdigest(),
            "calibration_rival": {"tool": tool}, "image": char*64, "source_commit": char*40})

    def test_fresh_plan_all_candidate_attempts_and_no_reissue(self):
        with tempfile.TemporaryDirectory() as tmp:
            inv, contract, options = self.fixture(Path(tmp))
            case = inv["replacement_candidate_cases"][0]["case"]
            options["grants"] = [self.grant(case)]
            options["priority_original"] = ["family-s461"]
            lanes, blocked, counts = f.create_lanes(inv, contract, **options)
            self.assertEqual(counts, {"candidate_original":462, "candidate_replacement":2,
                                      "rival_fresh_review":3, "rival_prior_issuance":1, "physical":198})
            self.assertEqual(blocked[0]["case"], case)
            self.assertEqual(blocked[0]["tool"], "iva")
            self.assertEqual(lanes["original"]["batches"][0]["cases"][0], "family-s461")
            self.assertEqual(lanes["rival-iva"]["batches"][0]["cases"], ["family-s463-bg180"])
            lane = lanes["rival-iva"]
            command = f.queue.command(lane, lane["batches"][0], Path(tmp)/"batch", Path(tmp), 0)
            self.assertIn("--register-calibration-version", command)
            self.assertIn("--pregrant-wait-seconds", command)
            self.assertNotIn("--admission-wait-seconds", command)
            lane = lanes["replacement"]
            command = f.queue.command(lane, lane["batches"][0], Path(tmp)/"batch", Path(tmp), 0)
            self.assertIn("--admission-wait-seconds", command)
            self.assertNotIn("--register-calibration-version", command)
            # Historical lane flags remain unchanged.
            lane = {**lanes["rival-iva"], "require_novel_frozen_grants": False}
            command = f.queue.command(lane, lane["batches"][0], Path(tmp)/"batch", Path(tmp), 0)
            self.assertIn("--admission-wait-seconds", command)
            self.assertNotIn("--register-calibration-version", command)

    def test_incomplete_or_duplicate_selection_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            inv, contract, options = self.fixture(Path(tmp))
            inv["all_witnessed"] = False
            with self.assertRaisesRegex(ValueError, "complete verified selection"):
                f.create_lanes(inv, contract, **options)
            inv["all_witnessed"] = True
            inv["original_candidate_cases"][-1] = "family-s462"
            with self.assertRaisesRegex(ValueError, "incomplete or duplicate"):
                f.create_lanes(inv, contract, **options)

    def test_prior_grant_matches_image_or_source_even_without_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            inv, contract, options = self.fixture(Path(tmp))
            case = inv["replacement_candidate_cases"][0]["case"]
            key, pin, record = self.grant(case)
            record.pop("calibration_rival")
            _, blocked = f.screen_rivals(inv, [(key, pin, record)])
            self.assertEqual([(r["tool"], r["case"]) for r in blocked], [("iva", case)])

    def test_prepare_refuses_before_writes_when_witnesses_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "not-created"
            with patch.object(f.qualification, "verified_inventory",
                              side_effect=ValueError("incomplete selection")):
                with self.assertRaisesRegex(ValueError, "incomplete selection"):
                    f.prepare(selection_path=root/"sel", selection_pin="a"*64,
                        inventory_path=root/"inv", inventory_pin="b"*64,
                        original_registry=root/"orig", plan_paths={},
                        receipt_path=root/"receipt", receipt_pin="c"*64,
                        out=out, owner="release", grant_directory=root/"grants",
                        runner_path=root/"runner", rival_runner=root/"rival")
            self.assertFalse(out.exists())

    def test_prepare_persists_complete_plan_without_launching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inv, contract, options = self.fixture(root)
            spec = {"cases": {f"physical-canary-R{i:03d}":
                    {"r1_sha256": f"{i:064x}", "r2_sha256": f"{i+198:064x}"}
                    for i in range(1,199)}}
            out = root/"prepared"
            with patch.object(f.qualification, "verified_inventory", return_value=({}, inv, {})), \
                    patch.object(f.qualification, "witness_identity"), \
                    patch.object(f, "candidate_contract", return_value=contract), \
                    patch.object(f.runner, "SLOT_AUTH_ROOT", root), \
                    patch.object(f.runner, "load_pinned_json", return_value=(spec, "f"*64)), \
                    patch.object(f.core, "historical_grants", return_value=[]):
                report = f.prepare(selection_path=root/"sel", selection_pin="a"*64,
                    inventory_path=options["inventory_path"], inventory_pin=options["inventory_pin"],
                    original_registry=root/"orig", plan_paths={}, receipt_path=contract["receipt_path"],
                    receipt_pin=contract["receipt_sha256"], out=out, owner="release",
                    grant_directory=root/"parallel-grants", runner_path=contract["runner_path"],
                    rival_runner=options["rival_runner"])
            self.assertFalse(report["launch_authority"])
            self.assertEqual(len(report["physical"]["cases"]), 198)
            self.assertEqual(report["physical"]["image"], contract["image"])
            self.assertEqual(report["physical"]["priority"], 0)
            self.assertFalse(Path(report["physical"]["out"]).exists())
            self.assertEqual(report["counts"]["candidate_original"]+
                             report["counts"]["candidate_replacement"], 464)
            rb=f.queue.pinned(report["readback_spec"]["path"],report["readback_spec"]["sha256"])
            self.assertEqual(rb["candidate_image"],contract["image"])
            for lane in rb["lanes"]:
                self.assertFalse(Path(lane["out"]).exists())
                f.queue.pinned(lane["plan_path"],lane["plan_sha256"])
