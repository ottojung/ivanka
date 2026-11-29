"""Exact, source-bound image identities across mixed runs and build evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from assembler_bench import container_image_identity as ident
from assembler_bench.site_build import SITE
from assembler_bench.public_vocabulary import assert_clean

FIXTURE = Path(__file__).resolve().parent / "fixtures/container_image_ids"
LEGACY = "b" * 64
MANIFEST = "c" * 64
LOCAL = "d" * 64
UNVERIFIED = "e" * 64
SOURCE_COMMIT = "1" * 40
ADAPTER = "2" * 40
RECEIPT_NAME = "image-example.receipt.json"
RECEIPT_SHA = hashlib.sha256((FIXTURE / RECEIPT_NAME).read_bytes()).hexdigest()


def preflight():
    return {"schema": ident.PREFLIGHT_SCHEMA, "ok": True, "images": {
        "legacy": {"bound": LEGACY, "local_id": LEGACY},
        "example": {"bound": MANIFEST, "local_id": LOCAL},
        "shared": {"bound": LEGACY, "local_id": LEGACY}}}


def runs():
    return [{"tools": ["legacy", "example", "shared", "unmapped"],
             "images": {"legacy": LEGACY, "example": MANIFEST,
                        "shared": LEGACY, "unmapped": None},
             "roster": [], "micall_fork_provenance": {}}]


def document():
    doc = ident.from_preflight(preflight(), inventory_sha256="f" * 64,
                               runs=runs(), attested={})
    doc["builds"]["savage-example"] = {
        "status": ident.BUILD_ONLY, "source_commit": SOURCE_COMMIT,
        "adapter_commit": ADAPTER,
        "source_branch": "bench/frozen-8458f9e5-savage-20261123",
        "source_url": ident.RECEIPT_SOURCE + "/tree/" + ADAPTER,
        "evidence_sha256": "a" * 64,
        "image_sha256": None, "container_image_id": None}
    doc["builds"]["example"] = {
        "status": ident.BUILD_ONLY, "source_commit": SOURCE_COMMIT,
        "adapter_commit": ADAPTER,
        "source_branch": "bench/minimal-8458f9e5-example-20261123",
        "source_url": ident.RECEIPT_SOURCE + "/tree/" + ADAPTER,
        "evidence_sha256": RECEIPT_SHA, "receipt_name": RECEIPT_NAME,
        "image_sha256": MANIFEST, "container_image_id": LOCAL}
    return doc


class ContainerImageIdentityTests(unittest.TestCase):
    def test_mixed_local_id_and_manifest_digest_and_shared_id(self):
        doc = document()
        self.assertEqual(doc["identities"][LEGACY], {
            "container_image_id": LEGACY, "status": ident.VERIFIED,
            "method": ident.LOCAL_ID, "tools": ["legacy", "shared"]})
        self.assertEqual(doc["identities"][MANIFEST], {
            "container_image_id": LOCAL, "status": ident.VERIFIED,
            "method": ident.REPO_DIGEST, "tools": ["example"]})
        self.assertNotEqual(MANIFEST, LOCAL)
        self.assertEqual(ident.check_identities(doc, runs()), doc["identities"])

    def test_absent_and_unverified_identities_never_invent_an_id(self):
        self.assertEqual(ident.resolve(None, []), (ident.UNVERIFIED, None, None))
        self.assertEqual(ident.resolve(UNVERIFIED, [(LEGACY, set())]),
                         (ident.UNVERIFIED, None, None))
        doc = document()
        altered = runs()
        altered[0]["images"]["unmapped"] = UNVERIFIED
        with self.assertRaises(ValueError):
            ident.check_identities(doc, altered)

    def test_ambiguous_identity_fails_closed(self):
        digests = {"sha256:" + MANIFEST}
        self.assertEqual(ident.resolve(MANIFEST, [(LEGACY, digests),
                                                  (LOCAL, digests)]),
                         (ident.AMBIGUOUS, None, None))
        self.assertEqual(ident.resolve(MANIFEST, [(LOCAL, digests | {
            "localhost/example@sha256:" + MANIFEST})]),
            (ident.VERIFIED, ident.REPO_DIGEST, LOCAL))
        source = dict(document()["source"]["images"])
        source["other"] = {"bound": MANIFEST, "container_image_id": LEGACY}
        with self.assertRaises(ValueError):
            ident.source_entries({"schema": ident.SOURCE_SCHEMA,
                                  "kind": ident.SOURCE_KIND,
                                  "inventory_sha256": "f" * 64,
                                  "images": source})

    def test_no_case_rewrites_or_identity_substitution(self):
        self.assertEqual(ident.resolve(MANIFEST.upper(),
                                       [(LOCAL, {"sha256:" + MANIFEST})]),
                         (ident.UNVERIFIED, None, None))
        doc = document()
        doc["identities"][MANIFEST.upper()] = doc["identities"].pop(MANIFEST)
        with self.assertRaises(ValueError):
            ident.check_identities(doc, runs())
        doc = document()
        doc["identities"][MANIFEST]["container_image_id"] = "a" * 64
        with self.assertRaises(ValueError):
            ident.check_identities(doc, runs())

    def test_resolution_is_per_exact_run_identity(self):
        doc = document()
        historic = MANIFEST.replace("c", "a", 1)
        doc["identities"][historic] = {
            "container_image_id": historic, "status": ident.VERIFIED,
            "method": ident.ATTESTED_ID, "evidence": "attestation-digest",
            "tools": ["example"]}
        two_runs = runs() + [{"tools": ["example"],
                              "images": {"example": historic},
                              "roster": [], "micall_fork_provenance": {}}]
        self.assertEqual(ident.check_identities(doc, two_runs),
                         doc["identities"])
        self.assertEqual(doc["identities"][MANIFEST]["container_image_id"],
                         LOCAL)
        self.assertEqual(doc["identities"][historic]["container_image_id"],
                         historic)
        two_runs[1]["images"]["example"] = UNVERIFIED
        with self.assertRaises(ValueError):
            ident.check_identities(doc, two_runs)

    def test_build_only_evidence_has_no_measured_outcome(self):
        doc = document()
        builds = ident.check_builds(doc, doc["identities"], receipts=FIXTURE)
        self.assertEqual(builds, doc["builds"])
        self.assertIsNone(builds["savage-example"]["image_sha256"])
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(ValueError):
                ident.check_builds(doc, doc["identities"], receipts=Path(empty))
        for field in ("score", "outcome", "sample_count"):
            tampered = json.loads(json.dumps(doc))
            tampered["builds"]["savage-example"][field] = 1
            with self.assertRaises(ValueError):
                ident.check_builds(tampered, doc["identities"])
        tampered = json.loads(json.dumps(doc))
        tampered["builds"]["example"]["container_image_id"] = LEGACY
        with self.assertRaises(ValueError):
            ident.check_builds(tampered, doc["identities"], receipts=FIXTURE)

    def test_published_site_covers_original_seven_remap_and_history(self):
        count = ident.validate(SITE)
        self.assertEqual(count, 31)
        data = json.loads((SITE / "data/container-image-ids.json").read_text())
        unicycler = data["identities"][
            "7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411"]
        self.assertEqual(unicycler["container_image_id"],
                         "bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a")
        self.assertEqual(unicycler["method"], ident.REPO_DIGEST)
        remap = data["identities"][
            "e48989b92e8e2bc9574f98437f567c5704575f56d9efe1d9b0211eedd9c53c0d"]
        self.assertEqual(remap["method"], ident.ATTESTED_ID)
        for tool in ("abyss", "iva", "ivanka", "spades", "velvet"):
            self.assertIn(tool, [t for record in data["identities"].values()
                                 for t in record["tools"]])
        build = data["builds"]["savage-denovo"]
        self.assertIsNone(build["image_sha256"])
        self.assertEqual(build["status"], ident.BUILD_ONLY)
        self.assertNotIn("unicycler", data["builds"])
        self.assertTrue(assert_clean(SITE, include_browser=True))

    def test_tampered_public_data_is_refused(self):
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
                        container_image_id="a" * 64),
                    lambda d: d["builds"]["savage-denovo"].update(
                        outcome="success")):
                data = json.loads(json.dumps(original))
                mutator(data)
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    ident.validate(root)


if __name__ == "__main__":
    unittest.main()
