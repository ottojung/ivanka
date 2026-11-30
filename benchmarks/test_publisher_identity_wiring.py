"""Read-only identity inventory and live active-arm observation."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from assembler_bench import px_identity_inventory as inventory
from assembler_bench import workload_activity as activity

ROOT = Path(__file__).resolve().parents[1]
BOUND = "c" * 64
LOCAL = "d" * 64
SOURCE, ADAPTER = "1" * 40, "2" * 40


def evidence(root):
    receipts = Path(root) / "receipts"
    receipts.mkdir()
    path = receipts / "image-penguin.json"
    path.write_text(json.dumps({
        "schema": "ivanka.exploratory.image.receipt.v1",
        "tool_id": "penguin", "image_sha256": BOUND,
        "source_commit": SOURCE, "adapter_commit": ADAPTER,
        "native_binary_sha256": "a" * 64,
        "pilot": False, "benchmark": False, "qualifying": False}))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    registry = Path(root) / "registry.json"
    registry.write_text(json.dumps({
        "schema": "ivanka.exploratory.assemblers.v1",
        "adapter_branch_commits": {"penguin": ADAPTER},
        "candidates": [
            {"id": "penguin", "status": "pilot", "image_sha256": BOUND,
             "source_commit": SOURCE, "adapter_commit": None,
             "image_evidence": {"path": str(path), "sha256": sha}},
            {"id": "savage-denovo", "status": "source-pinned",
             "image_sha256": None, "source_commit": SOURCE,
             "adapter_commit": None, "image_evidence": None}]}))
    conf = Path(root) / "storage.conf"
    conf.write_text('[storage]\ndriver = "overlay"\n'
                    'graphroot = "/store/root"\nrunroot = "/store/run"\n')
    return registry, conf, receipts, path


class PublisherIdentityWiringTests(unittest.TestCase):
    def test_inventory_uses_verified_receipt_and_pinned_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, conf, receipts, path = evidence(tmp)
            store = [(LOCAL, frozenset({"localhost/ivanka-exploratory-penguin@"
                                        "sha256:" + BOUND}))]
            with patch.object(inventory.px_execution,
                              "_pinned_image_inventory", return_value=store):
                report = inventory.build(registry, conf, receipts)
            self.assertEqual(report["schema"], inventory.SCHEMA)
            self.assertTrue(report["ok"])
            self.assertEqual(report["storage"]["driver"], "overlay")
            self.assertEqual(report["images"]["penguin"],
                             {"bound": BOUND, "local_id": LOCAL})
            self.assertNotIn("savage-denovo", report["images"])
            data = json.loads(path.read_text())
            data["native_binary_sha256"] = "f" * 64
            path.write_text(json.dumps(data))
            with patch.object(inventory.px_execution,
                              "_pinned_image_inventory", return_value=store):
                with self.assertRaises(ValueError):
                    inventory.build(registry, conf, receipts)

    def test_px_arm_observed_without_tool_specific_name(self):
        images = {"penguin": LOCAL}
        mounts = [{"Destination": "/reads",
                   "Source": "/workspace/ivanka-synthetic-abundance15-464-20261117/x"}]
        ps = type("Run", (), {"stdout":
                  "px-penguin-abc123\t" + LOCAL[:12] + "\n"})()
        inspect = type("Run", (), {"stdout": json.dumps(mounts)})()
        with patch.object(activity.subprocess, "run",
                          side_effect=[ps, inspect]):
            observed = activity.running(images, storage_conf="/pinned/storage.conf",
                cohort_roots={"synthetic": "/workspace/ivanka-synthetic-abundance15-464-20261117",
                              "real": "/workspace/denovo-example-io-1"}, px=True)
        self.assertEqual(observed, {"real": [], "synthetic": ["penguin"]})

    def test_snapshot_combines_stores_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            synth, real = Path(tmp) / "synth", Path(tmp) / "real"
            for root in (synth, real):
                root.mkdir()
                (root / "run_manifest.json").write_text(
                    json.dumps({"images": {"iva": LOCAL}}))
            images, px = {"iva": LOCAL}, {"penguin": BOUND}
            frozen = type("Run", (), {"stdout": ""})()
            pinned = type("Run", (), {"stdout":
                          "px-penguin-x\t" + BOUND[:12] + "\n"})()
            mounts = type("Run", (), {"stdout": json.dumps([
                {"Destination": "/reads", "Source": str(synth / "case")}])} )()
            with patch.object(activity.subprocess, "run",
                              side_effect=[frozen, pinned, mounts]):
                record = activity.snapshot(synth, real, images,
                    storage_conf="/pinned/conf",
                    cohort_roots={"synthetic": synth, "real": real},
                    px_images=px)
            self.assertEqual(record["status"], "observed")
            self.assertEqual(record["running"]["synthetic"], ["penguin"])
            with patch.object(activity.subprocess, "run",
                              side_effect=[frozen, pinned, mounts]):
                unknown = activity.snapshot(synth, real, images,
                    storage_conf="/pinned/conf",
                    cohort_roots={"synthetic": synth, "real": real},
                    px_images={})
            self.assertEqual(unknown["status"], "unavailable")
            self.assertEqual(unknown["running"], {"real": [], "synthetic": []})

    def test_service_preserves_remap_hook_after_identity_wiring(self):
        text = (ROOT / "scripts/neutral_bench_publish_service.sh").read_text()
        self.assertIn("REMAP_PUBLICATION_REGISTRY", text)
        self.assertIn("remap_cohort_publication", text)
        self.assertIn("px_identity_inventory", text)
        self.assertIn("site/bench/data/container-image-ids.json", text)
        self.assertLess(text.index("current_publish"),
                        text.index("remap_cohort_publication"))

    def test_service_script_syntax_and_optional_identity(self):
        script = ROOT / "scripts/neutral_bench_publish_service.sh"
        done = subprocess.run(["sh", "-n", str(script)], capture_output=True,
                              text=True, timeout=10)
        self.assertEqual(done.returncode, 0, done.stderr)
        text = script.read_text()
        self.assertIn("if PYTHONPATH=", text)
        self.assertIn("PX_IDENTITY_ARGS=\"\"", text)


if __name__ == "__main__":
    unittest.main()
