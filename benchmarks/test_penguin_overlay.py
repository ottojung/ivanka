"""The reviewed PenguiN overlay stays parent-bound and nonqualifying."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from assembler_bench import exploratory_policy
from exploratory_builds import penguin_overlay as overlay

REPO = Path(__file__).resolve().parent.parent


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True) + "\n")
    return path


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _parent_receipt(pins):
    return {
        "schema": overlay.RECEIPT_SCHEMA,
        "tool_id": "penguin",
        "image_sha256": overlay.PARENT_IMAGE_SHA256,
        "source_commit": pins["source_commit"],
        "source_repo": pins["source_repo"],
        "source_license": pins["source_license"],
        "adapter_commit": pins["adapter_commit"],
        "adapter_commands_sha256": pins["adapter_commands_sha256"],
        "denovo_bridge_sha256": pins["adapter_denovo_sha256"],
        "native_binary_sha256": pins["native_binary_sha256"],
        "frozen_parent_image": overlay.FROZEN_PARENT_IMAGE,
        "frozen_seven_manifest_sha256": overlay.FROZEN_MANIFEST_SHA256,
        "frozen_upstream_master": overlay.FROZEN_UPSTREAM_MASTER,
        "qualifying": False,
    }


def _parent_registry(pins, receipt_path, receipt_sha):
    return {
        "candidates": [{
            "id": "penguin", "status": "pilot",
            "image_sha256": overlay.PARENT_IMAGE_SHA256,
            "source_commit": pins["source_commit"],
            "image_evidence": {"path": str(receipt_path),
                               "sha256": receipt_sha},
        }],
        "adapter_branch_commits": {"penguin": pins["adapter_commit"]},
        "adapter_baseline_commit": overlay.FROZEN_UPSTREAM_MASTER,
    }


def _observation(pins):
    return {
        "schema": overlay.OBSERVATION_SCHEMA,
        "image_sha256": "1" * 64,
        "manifest_digest": "sha256:" + "2" * 64,
        "parent_image_sha256": overlay.PARENT_IMAGE_SHA256,
        "parent_manifest_digest": overlay.PARENT_MANIFEST_DIGEST,
        "labels": overlay.expected_labels(pins),
        "in_image": {
            "penguin": {"path": "/usr/local/bin/penguin",
                        "sha256": pins["native_binary_sha256"]},
            "adapter_commands": {
                "path": "/opt/venv/lib/python3.12/site-packages/micall/"
                        "core/benchmark_assembler.py",
                "sha256": pins["adapter_commands_sha256"]},
            "adapter_denovo": {
                "path": "/opt/venv/lib/python3.12/site-packages/micall/"
                        "core/denovo.py",
                "sha256": pins["adapter_denovo_sha256"]},
        },
        "elf_embeds_source_commit": True,
        "launcher": {"run_receipt_sha256": "3" * 64,
                     "argv_sha256": "4" * 64,
                     "status": "finished", "exit_code": 0},
        "at_utc": "2026-12-22T20:00:00Z",
    }


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.pins = overlay.load_pins()

    def test_committed_plan_is_byte_identical_to_generation(self):
        self.assertEqual(overlay.COMMITTED_PLAN.read_text(),
                         overlay.dumps(overlay.generate()))

    def test_pins_agree_across_repository_records(self):
        self.assertEqual(self.pins["source_commit"],
                         "ac83d8fa2fd315738afe675609a3dea05837cfea")
        self.assertEqual(self.pins["adapter_commit"],
                         "8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257")
        self.assertEqual(self.pins["native_binary_sha256"],
                         "a175c7af8bed75b9add8229b30ee57380eaa4ffb"
                         "67e351a8f5e91e43584bec0a")
        self.assertEqual(self.pins["common_baseline_commit"],
                         overlay.FROZEN_UPSTREAM_MASTER)

    def test_parent_identity_is_the_active_pilot(self):
        plan = overlay.generate()
        self.assertEqual(plan["parent"]["image_sha256"],
                         "458ff3d095ecf7db1b3622b56dafb9eec0947f2c3"
                         "e567fcc3da3ea69f7dba924")
        self.assertEqual(plan["parent"]["image_receipt_sha256"],
                         "5ab7651c768aa29da9346cd5fa51a89d5d14ff75"
                         "7fbdff23e16eefbf6e7af7c1")
        self.assertEqual(overlay.parent_reference(plan),
                         overlay.PARENT_IMAGE_TAG + "@"
                         + overlay.PARENT_MANIFEST_DIGEST)

    def test_containerfile_is_attestation_only(self):
        text = overlay.CONTAINERFILE.read_text()
        self.assertIn("ARG PARENT_IMAGE\nFROM ${PARENT_IMAGE}", text)
        self.assertNotIn("COPY ", text)
        self.assertNotIn("ADD ", text)
        self.assertNotIn("micall:", text)
        self.assertNotIn("SOEDINGLAB", text.upper())
        self.assertIn('"$TOOL_BINARY_SHA256"', text)
        self.assertIn('"$ADAPTER_COMMANDS_SHA256"', text)
        self.assertIn('"$ADAPTER_DENOVO_SHA256"', text)

    def test_render_binds_every_pin_without_a_free_space_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            command = overlay.render(
                overlay.generate(),
                registry_path=temp / "exploratory_candidates.json",
                overlay_containerfile=overlay.CONTAINERFILE,
                build_context=temp)
        joined = " ".join(command)
        self.assertIn("--pull=never", command)
        self.assertIn("--network=none", command)
        self.assertNotIn("--reserve-bytes", command)
        self.assertIn("PARENT_IMAGE=" + overlay.parent_reference(), joined)
        self.assertIn(self.pins["adapter_commit"], joined)
        self.assertIn(self.pins["source_commit"], joined)
        self.assertIn(self.pins["native_binary_sha256"], joined)

    def test_render_requires_absolute_paths(self):
        with self.assertRaisesRegex(ValueError, "absolute"):
            overlay.render(overlay.generate(), registry_path="relative",
                           overlay_containerfile=overlay.CONTAINERFILE,
                           build_context="/tmp")

    def test_plan_validation_rejects_parent_source_or_guard_drift(self):
        plan = overlay.generate()
        for change in (
                {"parent": {**plan["parent"], "image_sha256": "0" * 64}},
                {"source": {**plan["source"], "commit": "0" * 40}},
                {"native_binary_sha256": "0" * 64}):
            with self.subTest(change=sorted(change)):
                with self.assertRaises(ValueError):
                    overlay.validate({**copy.deepcopy(plan), **change})
        command = list(plan["build"]["command_template"])
        command.insert(command.index("--mode"), "--reserve-bytes")
        command.insert(command.index("--reserve-bytes") + 1, "0")
        with self.assertRaises(ValueError):
            overlay.validate({**copy.deepcopy(plan),
                              "build": {**plan["build"],
                                        "command_template": command}})


class ParentTests(unittest.TestCase):
    def setUp(self):
        self.pins = overlay.load_pins()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.receipt = _write(self.root / "image-penguin.json",
                             _parent_receipt(self.pins))
        self.registry = _write(
            self.root / "registry.json",
            _parent_registry(self.pins, self.receipt, _sha(self.receipt)))

    def tearDown(self):
        self.temp.cleanup()

    def test_verify_parent_accepts_the_exact_shape(self):
        result = overlay.verify_parent(
            self.registry, self.receipt,
            registry_sha256=_sha(self.registry),
            receipt_sha256=_sha(self.receipt))
        self.assertEqual(result["parent_image_sha256"],
                         overlay.PARENT_IMAGE_SHA256)
        self.assertEqual(result["adapter_commit"],
                         self.pins["adapter_commit"])

    def test_verify_parent_rejects_registry_or_receipt_drift(self):
        with self.assertRaises(ValueError):
            overlay.verify_parent(
                self.registry, self.receipt,
                registry_sha256="0" * 64,
                receipt_sha256=_sha(self.receipt))
        with self.assertRaises(ValueError):
            overlay.verify_parent(
                self.registry, self.receipt,
                registry_sha256=_sha(self.registry),
                receipt_sha256="0" * 64)

    def test_verify_parent_rejects_image_adapter_or_row_drift(self):
        cases = []
        registry = json.loads(self.registry.read_text())
        changed = copy.deepcopy(registry)
        changed["candidates"][0]["image_sha256"] = "0" * 64
        cases.append(changed)
        changed = copy.deepcopy(registry)
        changed["candidates"][0]["status"] = "image-pinned"
        cases.append(changed)
        changed = copy.deepcopy(registry)
        changed["adapter_branch_commits"]["penguin"] = "0" * 40
        cases.append(changed)
        for index, document in enumerate(cases):
            with self.subTest(case=index):
                path = _write(self.root / ("drift-%d.json" % index), document)
                with self.assertRaises(ValueError):
                    overlay.verify_parent(
                        path, self.receipt, registry_sha256=_sha(path),
                        receipt_sha256=_sha(self.receipt))
        receipt = json.loads(self.receipt.read_text())
        receipt["native_binary_sha256"] = "0" * 64
        path = _write(self.root / "drift-receipt.json", receipt)
        with self.assertRaises(ValueError):
            overlay.verify_parent(
                self.registry, path, registry_sha256=_sha(self.registry),
                receipt_sha256=_sha(path))


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.pins = overlay.load_pins()
        self.plan = overlay.generate()

    def test_build_receipt_binds_parent_and_admission_fields(self):
        receipt = overlay.build_receipt(_observation(self.pins), self.plan)
        self.assertEqual(receipt["parent_image_sha256"],
                         overlay.PARENT_IMAGE_SHA256)
        self.assertEqual(receipt["parent_image_receipt_sha256"],
                         overlay.PARENT_IMAGE_RECEIPT_SHA256)
        self.assertEqual(receipt["source_commit"], self.pins["source_commit"])
        self.assertEqual(receipt["adapter_commit"],
                         self.pins["adapter_commit"])
        self.assertEqual(receipt["native_binary_sha256"],
                         self.pins["native_binary_sha256"])
        self.assertFalse(receipt["qualifying"])
        self.assertFalse(receipt["pilot"])
        self.assertFalse(receipt["benchmark"])
        with tempfile.TemporaryDirectory() as temp:
            path = _write(Path(temp) / "receipt.json", receipt)
            item = {"id": "penguin",
                    "source_commit": self.pins["source_commit"],
                    "adapter_commit": self.pins["adapter_commit"],
                    "image_sha256": receipt["image_sha256"]}
            self.assertTrue(exploratory_policy.verified_receipt(
                item, {"path": str(path), "sha256": _sha(path)}, "image",
                Path(temp)))

    def test_observation_requires_the_exact_parent(self):
        for key, value in (
                ("parent_image_sha256", "0" * 64),
                ("parent_manifest_digest", "sha256:" + "0" * 64),
                ("image_sha256", overlay.PARENT_IMAGE_SHA256)):
            with self.subTest(key=key):
                document = _observation(self.pins)
                document[key] = value
                with self.assertRaises(ValueError):
                    overlay.verify_observation(document, self.plan)

    def test_observation_requires_exact_inherited_hashes(self):
        for key in ("penguin", "adapter_commands", "adapter_denovo"):
            with self.subTest(key=key):
                document = _observation(self.pins)
                document["in_image"][key]["sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    overlay.verify_observation(document, self.plan)
        document = _observation(self.pins)
        document["elf_embeds_source_commit"] = False
        with self.assertRaises(ValueError):
            overlay.verify_observation(document, self.plan)
        document = _observation(self.pins)
        document["launcher"]["status"] = "failed"
        with self.assertRaises(ValueError):
            overlay.verify_observation(document, self.plan)

    def test_observation_rejects_unexpected_or_reference_fields(self):
        document = _observation(self.pins)
        document["hidden_truth"] = "x"
        with self.assertRaises(ValueError):
            overlay.verify_observation(document, self.plan)
        document = _observation(self.pins)
        document["labels"]["benchmark-panel"] = "HXB2"
        with self.assertRaises(ValueError):
            overlay.verify_observation(document, self.plan)

    def test_receipt_rejects_parent_receipt_drift_or_promotion(self):
        receipt = overlay.build_receipt(_observation(self.pins), self.plan)
        for key, value in (
                ("parent_image_receipt_sha256", "0" * 64),
                ("parent_image_sha256", "0" * 64),
                ("adapter_commit", "0" * 40),
                ("native_binary_sha256", "0" * 64),
                ("pilot", True)):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    overlay.validate_receipt({**receipt, key: value},
                                             self.plan)

    def test_rollback_preserves_parent_registry_and_grant(self):
        rollback = overlay.rollback_document()
        self.assertIn(overlay.PARENT_IMAGE_SHA256, rollback["parent_image"])
        self.assertIn(overlay.PARENT_IMAGE_RECEIPT_SHA256,
                      rollback["parent_receipt"])
        self.assertIn("never activates", rollback["active_registry"])
        self.assertIn("neither arms nor retires", rollback["grant"])
        self.assertEqual(rollback, self.plan["rollback"])


if __name__ == "__main__":
    unittest.main()
