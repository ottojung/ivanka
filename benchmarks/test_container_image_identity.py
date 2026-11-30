"""Tiny necessary container identity regressions for the canonical CI suite."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from assembler_bench import container_image_identity as ident

LEGACY, MANIFEST, LOCAL, UNKNOWN = "b" * 64, "c" * 64, "d" * 64, "e" * 64
SOURCE, ADAPTER = "1" * 40, "2" * 40


def document():
    return {
        "schema": ident.SCHEMA,
        "source": {"schema": ident.SOURCE_SCHEMA,
                   "kind": "pinned-podman-store-inventory",
                   "inventory_sha256": "f" * 64,
                   "images": {
                       "legacy": {"bound": LEGACY, "container_image_id": LEGACY},
                       "example": {"bound": MANIFEST, "container_image_id": LOCAL}}},
        "identities": {
            LEGACY: {"container_image_id": LEGACY, "status": "verified",
                     "method": ident.LOCAL_ID, "evidence": "pinned-store"},
            MANIFEST: {"container_image_id": LOCAL, "status": "verified",
                       "method": ident.REPO_DIGEST, "evidence": "pinned-store"}},
        "builds": {}}


def build_evidence(root, *, tool="fresh", bound=UNKNOWN, local_id=LOCAL):
    """Write a genuine receipt, registry candidate and read-only ID inventory."""
    receipts = Path(root) / "receipts"
    receipts.mkdir(parents=True, exist_ok=True)
    path = receipts / ("image-" + tool + ".json")
    path.write_text(json.dumps({
        "schema": ident.RECEIPT_SCHEMA, "tool_id": tool,
        "image_sha256": bound, "source_commit": SOURCE,
        "adapter_commit": ADAPTER, "adapter_branch": "bench/assembler-" + tool,
        "native_binary_sha256": "a" * 64, "pilot": False,
        "benchmark": False, "qualifying": False}))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    registry = {"schema": "ivanka.exploratory.assemblers.v1", "candidates": [{
        "id": tool, "status": "image-pinned", "image_sha256": bound,
        "source_commit": SOURCE, "adapter_commit": None,
        "image_evidence": {"path": str(path), "sha256": sha}}],
        "adapter_branch_commits": {tool: ADAPTER}}
    preflight = {"schema": ident.PREFLIGHT_SCHEMA, "ok": True,
                 "storage": {"driver": "overlay", "graphroot": "/store/root",
                             "runroot": "/store/run"},
                 "images": {tool: {"bound": bound, "local_id": local_id}}}
    source = Path(root) / "preflight.json"
    source.write_text(json.dumps(preflight, sort_keys=True))
    return receipts, registry, preflight, hashlib.sha256(
        source.read_bytes()).hexdigest(), path


class ContainerImageIdentityTests(unittest.TestCase):
    def test_measured_legacy_receipt_without_branch_does_not_block(self):
        doc = document()
        with tempfile.TemporaryDirectory() as tmp:
            receipts, registry, preflight, sha, path = build_evidence(
                tmp, tool="fermi-lite")
            receipt = json.loads(path.read_text())
            receipt.pop("adapter_branch")
            path.write_text(json.dumps(receipt))
            receipt_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            registry["candidates"][0]["image_evidence"]["sha256"] = receipt_sha
            updated = ident.refresh(doc, preflight=preflight,
                                    inventory_sha256=sha, registry=registry,
                                    receipts=receipts,
                                    measured=("fermi-lite",))
            self.assertEqual(updated["identities"][UNKNOWN][
                "container_image_id"], LOCAL)
            self.assertNotIn("fermi-lite", updated["builds"])

    def test_unmeasured_candidate_with_branch_keeps_build_provenance(self):
        doc = document()
        with tempfile.TemporaryDirectory() as tmp:
            receipts, registry, preflight, sha, _ = build_evidence(tmp)
            updated = ident.refresh(doc, preflight=preflight,
                                    inventory_sha256=sha, registry=registry,
                                    receipts=receipts)
            self.assertEqual(updated["builds"]["fresh"]["source_branch"],
                             "bench/assembler-fresh")
            self.assertEqual(updated["builds"]["fresh"]["container_image_id"],
                             LOCAL)


if __name__ == "__main__":
    unittest.main()
