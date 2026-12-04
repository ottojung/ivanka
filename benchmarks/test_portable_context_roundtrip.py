"""Generated COPY context and plan must satisfy the guard without editing."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from expanded import p1_bounded_pilot_runner as runner
from expanded import p1_portable_build_admission as admission
from fail_closed_guard import copy_overlay


class PortableContextRoundtrip(unittest.TestCase):
    def test_stage_plan_validates_without_manual_manifest_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "portable"
            artifact.write_bytes(b"test artifact only; never executed")
            storage = root / "storage.conf"
            storage.write_text("[storage]\n")
            row = {
                "source_commit": "a" * 40,
                "role": "test",
                "portable_binary_path": str(artifact),
                "portable_binary_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            }
            context = admission.stage_context(root / "stage", row)
            plan = admission.plan_for_row(
                row, context=context, storage_conf=storage,
                base_layers=["sha256:" + "b" * 64],
                graphroot=root / "graphroot")
            copy_overlay.validate_plan(
                plan, expected_base=runner.PARENT_IMAGE,
                expected_commit=row["source_commit"],
                expected_graphroot=root / "graphroot", root=root)
            self.assertEqual(
                (context / "Containerfile").read_text(),
                copy_overlay.CONTAINERFILE.format(base=runner.PARENT_IMAGE))
