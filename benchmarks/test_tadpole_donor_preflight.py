"""Focused tests for the Tadpole donor pin verifier.

These are ordinary ``unittest`` cases so the canonical suite discovers them;
a module of bare ``test_*`` functions would be silently skipped by
``unittest`` discovery.
"""
from __future__ import annotations

import hashlib
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from assembler_bench import verify_tadpole_donor as verify

ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / "docs/bench/px-tadpole-donor-20261212"
CONTAINERFILE = DONOR / "Containerfile.donor-bbtools"
LINEAGE = ROOT / "benchmarks/exploratory_builds/frozen_tadpole_lineage.json"
ATTESTATION = ROOT / "benchmarks/assembler_bench/px_frozen_ten_attestation.json"
DONOR_ATTESTATION = DONOR / "donor-attestation.json"
JRE_IDENTITY = DONOR / "pilot-jre-identity.json"
REBUILD_REQUEST = DONOR / "oci-rebuild-admission-request.json"


class TadpoleDonorPreflightTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="tadpole-donor-test-")
        self.addCleanup(scratch.cleanup)
        self.tmp_path = Path(scratch.name)

    def assert_all_checks_pass(self, checks):
        self.assertTrue(checks)
        self.assertEqual([check for check in checks if not check["ok"]], [])

    def failed_checks(self, checks):
        return [check["check"] for check in checks if not check["ok"]]

    def test_measured_pilot_pins_are_consistent(self):
        self.assert_all_checks_pass(
            verify.check_pins(CONTAINERFILE, LINEAGE, ATTESTATION,
                              JRE_IDENTITY))

    def test_donor_attestation_parent_identity_is_accepted(self):
        # The donor attestation records the parent ID and its manifest digest
        # separately; the recipe's FROM argument names the ID.
        self.assert_all_checks_pass(
            verify.check_pins(CONTAINERFILE, LINEAGE, DONOR_ATTESTATION,
                              JRE_IDENTITY))

    def test_parent_image_id_drift_is_refused(self):
        text = CONTAINERFILE.read_text().replace(
            "ARG MICALL_PARENT_IMAGE=da795bbd",
            "ARG MICALL_PARENT_IMAGE=0a795bbd")
        tampered = self.tmp_path / "Containerfile"
        tampered.write_text(text)
        checks = verify.check_pins(tampered, LINEAGE, DONOR_ATTESTATION,
                                   JRE_IDENTITY)
        self.assertEqual(self.failed_checks(checks), ["parent image"])

    def test_manifest_digest_never_satisfies_the_parent_id_pin(self):
        data = json.loads(DONOR_ATTESTATION.read_text())
        data.pop("frozen_parent_image_id")
        # Without the ID field the legacy fallback reads the digest field; a
        # digest is a different identity and must not match the FROM argument.
        tampered = self.tmp_path / "attestation.json"
        tampered.write_text(json.dumps(data))
        checks = verify.check_pins(CONTAINERFILE, LINEAGE, tampered,
                                   JRE_IDENTITY)
        self.assertEqual(self.failed_checks(checks), ["parent image"])

    def test_recipe_pin_drift_is_refused(self):
        text = CONTAINERFILE.read_text().replace(
            "ARG BBTOOLS_ARCHIVE_SHA256=7eaa09de",
            "ARG BBTOOLS_ARCHIVE_SHA256=0eaa09de")
        tampered = self.tmp_path / "Containerfile"
        tampered.write_text(text)
        checks = verify.check_pins(tampered, LINEAGE, ATTESTATION,
                                   JRE_IDENTITY)
        self.assertEqual(self.failed_checks(checks), ["BBTools archive sha256"])

    def test_jre_major_drift_is_refused(self):
        data = json.loads(JRE_IDENTITY.read_text())
        data["java_major"] = 11
        tampered = self.tmp_path / "jre-identity.json"
        tampered.write_text(json.dumps(data))
        checks = verify.check_pins(CONTAINERFILE, LINEAGE, ATTESTATION,
                                   tampered)
        self.assertIn("measured Java major", self.failed_checks(checks))

    def test_class_manifest_matches_sha256sum_pipeline(self):
        (self.tmp_path / "current").mkdir()
        (self.tmp_path / "current/b.class").write_bytes(b"BB")
        (self.tmp_path / "current/a.class").write_bytes(b"AA")
        manifest, count = verify.class_manifest(self.tmp_path)
        lines = "".join(
            f"{hashlib.sha256(payload).hexdigest()}  current/{name}.class\n"
            for name, payload in (("a", b"AA"), ("b", b"BB")))
        self.assertEqual(count, 2)
        self.assertEqual(manifest, hashlib.sha256(lines.encode()).hexdigest())

    def test_jre_package_comparison_detects_drift(self):
        packages = self.tmp_path / "jre-packages.txt"
        expected = json.loads(JRE_IDENTITY.read_text())["packages"]
        packages.write_text("".join(f"{name}={version}\n"
                                    for name, version in expected.items()))
        self.assertTrue(all(check["ok"] for check in
                            verify.check_jre_packages(packages, JRE_IDENTITY)))
        packages.write_text("openjdk-17-jre-headless=17.0.20\n")
        self.assertFalse(all(check["ok"] for check in
                             verify.check_jre_packages(packages, JRE_IDENTITY)))

    def test_jre_package_record_reads_an_empty_version_as_absent(self):
        # dpkg-query -W prints a known-but-uninstalled package as "name=".
        # That is an explicit absence, not a crash and not an installed package.
        packages = self.tmp_path / "jre-packages.txt"
        expected = json.loads(JRE_IDENTITY.read_text())["packages"]
        packages.write_text("".join(f"{name}={version}\n"
                                    for name, version in expected.items())
                            + "default-jre=\n")
        self.assertTrue(all(check["ok"] for check in
                            verify.check_jre_packages(packages, JRE_IDENTITY)))

    def test_jre_package_record_absence_fails_an_expected_package(self):
        packages = self.tmp_path / "jre-packages.txt"
        expected = json.loads(JRE_IDENTITY.read_text())["packages"]
        missing = sorted(expected)[0]
        packages.write_text(
            "".join(f"{name}={version}\n" for name, version in expected.items()
                    if name != missing) + f"{missing}=\n")
        self.assertEqual(
            [check["check"] for check in
             verify.check_jre_packages(packages, JRE_IDENTITY)
             if not check["ok"]], [f"jre package {missing}"])

    def test_archive_mode_with_synthetic_tree(self):
        root = self.tmp_path / "BBTools-synthetic"
        (root / "current").mkdir(parents=True)
        (root / "current/A.class").write_bytes(b"AA")
        (root / "tadpole.sh").write_bytes(b"#!/bin/sh\n")
        (root / "resources").mkdir()
        (root / "networks").mkdir()
        archive = self.tmp_path / "BBTools.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(root, arcname=root.name)
        manifest, _ = verify.class_manifest(root)
        args = {
            "BBTOOLS_ARCHIVE_SHA256": verify.sha256_file(archive),
            "TADPOLE_SCRIPT_SHA256": verify.sha256_file(root / "tadpole.sh"),
            "BBTOOLS_CLASS_MANIFEST_SHA256": manifest,
        }
        self.assert_all_checks_pass(verify.check_archive(archive, args))


class TadpoleRebuildRequestTest(unittest.TestCase):
    """The post-loss request keeps the lost donor out of current build inputs."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="tadpole-rebuild-test-")
        self.addCleanup(scratch.cleanup)
        self.tmp_path = Path(scratch.name)
        self.request = json.loads(REBUILD_REQUEST.read_text())

    def failed(self, request):
        packet = self.tmp_path / "request.json"
        packet.write_text(json.dumps(request))
        return [check["check"] for check in
                verify.check_rebuild_request(packet, ROOT) if not check["ok"]]

    def test_committed_rebuild_request_passes(self):
        self.assertEqual(self.failed(self.request), [])

    def test_lost_donor_as_final_build_input_is_refused(self):
        template = self.request["final_rebuild"]["command_template"]
        index = next(index for index, token in enumerate(template)
                     if "{DONOR_IMAGE_ID}" in token)
        template[index] = template[index].replace("{DONOR_IMAGE_ID}",
                                                  verify.LOST_DONOR_ID)
        self.assertTrue(any("lost identity confined" in name
                            for name in self.failed(self.request)))

    def test_stale_tree_digest_is_refused(self):
        files = self.request["current_tree_inputs"]["files"]
        relative = sorted(files)[0]
        files[relative] = "0" * 64
        self.assertIn(f"tree digest {relative}", self.failed(self.request))

    def test_grant_claim_is_refused(self):
        self.request["grants_promotion"] = True
        self.assertIn("request grants nothing", self.failed(self.request))

    def test_registry_migration_grant_is_refused(self):
        self.request["registry_migration"]["status"] = "granted"
        self.assertIn("registry migration is not granted",
                      self.failed(self.request))

    def test_native_contract_claim_without_a_test_is_refused(self):
        names = self.request["canary_gate"]["native_contract"][
            "native_contract_test_names"]
        names["zero_contigs"] = "test_that_does_not_exist"
        self.assertIn("native contract test zero_contigs",
                      self.failed(self.request))
