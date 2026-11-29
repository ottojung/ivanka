"""Exact actual image IDs: mixed identities, ambiguity and honest build evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from assembler_bench import container_image_identity as ident
from assembler_bench.site_build import SITE, build
from assembler_bench.public_vocabulary import assert_clean

FIXTURE = Path(__file__).resolve().parent / "fixtures/container_image_ids"
LEGACY, MANIFEST, LOCAL, UNKNOWN = "b" * 64, "c" * 64, "d" * 64, "e" * 64
SOURCE, ADAPTER = "1" * 40, "2" * 40
RECEIPT = "image-example.receipt.json"
RECEIPT_SHA = hashlib.sha256((FIXTURE / RECEIPT).read_bytes()).hexdigest()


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


def runs():
    return [{"tools": ["legacy", "example", "unmapped"],
             "images": {"legacy": LEGACY, "example": MANIFEST,
                        "unmapped": None},
             "roster": [], "micall_fork_provenance": {}}]


class ContainerImageIdentityTests(unittest.TestCase):
    def test_mixed_ids_shared_image_and_ambiguity(self):
        doc = document()
        self.assertEqual(ident.check(doc, runs()), 2)
        digests = {"sha256:" + MANIFEST}
        self.assertEqual(ident.resolve(MANIFEST, [(LOCAL, digests | {
            "localhost/example@sha256:" + MANIFEST})]),
            (ident.REPO_DIGEST, LOCAL))
        self.assertIsNone(ident.resolve(MANIFEST, [(LEGACY, digests),
                                                   (LOCAL, digests)]))
        self.assertIsNone(ident.resolve(None, []))
        self.assertIsNone(ident.resolve(UNKNOWN, [(LEGACY, set())]))

    def test_no_case_rewrites_or_repointed_identity(self):
        doc = document()
        doc["identities"][MANIFEST.upper()] = doc["identities"].pop(MANIFEST)
        with self.assertRaises(ValueError):
            ident.check(doc, runs())
        doc = document()
        doc["identities"][MANIFEST]["container_image_id"] = LEGACY
        with self.assertRaises(ValueError):
            ident.check(doc, runs())
        altered = runs()
        altered[0]["images"]["unmapped"] = UNKNOWN
        with self.assertRaises(ValueError):
            ident.check(doc, altered)

    def test_identity_resolution_is_per_run_not_per_tool(self):
        doc = document()
        historic = MANIFEST.replace("c", "a", 1)
        doc["identities"][historic] = {
            "container_image_id": historic, "status": "verified",
            "method": ident.ATTESTED, "evidence": "attestation-digest"}
        two = runs() + [{"tools": ["example"], "images": {"example": historic},
                         "roster": [], "micall_fork_provenance": {}}]
        self.assertEqual(ident.check(doc, two), 3)
        two[1]["images"]["example"] = UNKNOWN
        with self.assertRaises(ValueError):
            ident.check(doc, two)

    def test_build_record_requires_authentic_oci_receipt(self):
        doc = document()
        self.assertTrue(ident.verify_image_receipt(
            FIXTURE / RECEIPT, evidence_sha256=RECEIPT_SHA, tool="example",
            identity=MANIFEST, source_commit=SOURCE, adapter_commit=ADAPTER))
        doc["builds"]["example"] = {
            "status": ident.BUILD_ONLY, "evidence_sha256": RECEIPT_SHA,
            "source_commit": SOURCE, "adapter_commit": ADAPTER,
            "source_url": ident.SOURCE + "/tree/" + ADAPTER,
            "receipt_name": RECEIPT,
            "image_sha256": MANIFEST, "container_image_id": LOCAL}
        self.assertEqual(ident.check(doc, runs()), 2)
        # A source-pinned staged tool is not a build and gets no record.
        staged = json.loads(json.dumps(doc))
        staged["builds"]["source-pinned"] = {
            "status": ident.BUILD_ONLY, "evidence_sha256": "a" * 64,
            "source_commit": SOURCE, "adapter_commit": ADAPTER,
            "source_url": ident.SOURCE + "/tree/" + ADAPTER,
            "image_sha256": None, "container_image_id": None}
        with self.assertRaises(ValueError):
            ident.check(staged, runs())
        measured = json.loads(json.dumps(doc))
        measured["builds"]["example"]["score"] = 1
        with self.assertRaises(ValueError):
            ident.check(measured, runs())

    def test_public_site_covers_every_assembler_without_exceptions(self):
        self.assertEqual(ident.validate(SITE), 31)
        data = json.loads((SITE / "data/container-image-ids.json").read_text())
        self.assertEqual(data["builds"], {})
        self.assertEqual(data["identities"][
            "7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411"
        ]["container_image_id"],
            "bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a")
        remap = data["identities"][
            "e48989b92e8e2bc9574f98437f567c5704575f56d9efe1d9b0211eedd9c53c0d"]
        self.assertEqual(remap["container_image_id"],
                         "e48989b92e8e2bc9574f98437f567c5704575f56d9efe1d9b0211eedd9c53c0d")
        self.assertIn(remap["method"], ident.METHODS)
        self.assertTrue(assert_clean(SITE, include_browser=True))

    def test_tampered_or_dropped_public_data_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bench"
            shutil.copytree(SITE, root)
            path = root / "data/container-image-ids.json"
            original = json.loads(path.read_text())
            key = "7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411"
            for mutator in (
                    lambda d: d["identities"][key].update(
                        container_image_id="a" * 64),
                    lambda d: d["identities"].pop(key),
                    lambda d: d["source"]["images"]["unicycler"].update(
                        container_image_id="a" * 64)):
                data = json.loads(json.dumps(original))
                mutator(data)
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    ident.validate(root)

    def test_publisher_retains_identity_asset_with_fresh_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bench"
            shutil.copytree(SITE, root)
            # The live publisher rewrites just these two data files.
            for name in ("runs.json", "assembler-evidence.json"):
                (root / "data" / name).write_bytes(
                    (SITE / "data" / name).read_bytes())
            self.assertEqual(ident.validate(root), 31)
            output = Path(tmp) / "_site"
            build(output, root)
            asset = output / "bench/data/container-image-ids.json"
            self.assertTrue(asset.is_file())
            self.assertEqual(json.loads(asset.read_text())["schema"], ident.SCHEMA)


if __name__ == "__main__":
    unittest.main()
