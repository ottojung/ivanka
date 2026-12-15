"""Focused tests for the Tadpole donor pin verifier."""
from __future__ import annotations

import hashlib
import json
import tarfile
from pathlib import Path

from assembler_bench import verify_tadpole_donor as verify

ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / "docs/bench/px-tadpole-donor-20261212"
CONTAINERFILE = DONOR / "Containerfile.donor-bbtools"
LINEAGE = ROOT / "benchmarks/exploratory_builds/frozen_tadpole_lineage.json"
ATTESTATION = ROOT / "benchmarks/assembler_bench/px_frozen_ten_attestation.json"
DONOR_ATTESTATION = DONOR / "donor-attestation.json"
JRE_IDENTITY = DONOR / "pilot-jre-identity.json"


def test_measured_pilot_pins_are_consistent():
    checks = verify.check_pins(CONTAINERFILE, LINEAGE, ATTESTATION, JRE_IDENTITY)
    assert checks
    assert all(check["ok"] for check in checks), [
        check for check in checks if not check["ok"]]


def test_donor_attestation_parent_identity_is_accepted():
    # The donor attestation records the parent ID and its manifest digest
    # separately; the recipe's FROM argument names the ID.
    checks = verify.check_pins(CONTAINERFILE, LINEAGE, DONOR_ATTESTATION,
                               JRE_IDENTITY)
    assert all(check["ok"] for check in checks), [
        check for check in checks if not check["ok"]]


def test_parent_image_id_drift_is_refused(tmp_path):
    text = CONTAINERFILE.read_text().replace(
        "ARG MICALL_PARENT_IMAGE=da795bbd",
        "ARG MICALL_PARENT_IMAGE=0a795bbd")
    tampered = tmp_path / "Containerfile"
    tampered.write_text(text)
    checks = verify.check_pins(tampered, LINEAGE, DONOR_ATTESTATION,
                               JRE_IDENTITY)
    assert [check["check"] for check in checks if not check["ok"]] == [
        "parent image"]


def test_manifest_digest_never_satisfies_the_parent_id_pin(tmp_path):
    data = json.loads(DONOR_ATTESTATION.read_text())
    data.pop("frozen_parent_image_id")
    # Without the ID field the legacy fallback reads the digest field; a
    # digest is a different identity and must not match the FROM argument.
    tampered = tmp_path / "attestation.json"
    tampered.write_text(json.dumps(data))
    checks = verify.check_pins(CONTAINERFILE, LINEAGE, tampered, JRE_IDENTITY)
    assert [check["check"] for check in checks if not check["ok"]] == [
        "parent image"]


def test_recipe_pin_drift_is_refused(tmp_path):
    text = CONTAINERFILE.read_text().replace(
        "ARG BBTOOLS_ARCHIVE_SHA256=7eaa09de",
        "ARG BBTOOLS_ARCHIVE_SHA256=0eaa09de")
    tampered = tmp_path / "Containerfile"
    tampered.write_text(text)
    checks = verify.check_pins(tampered, LINEAGE, ATTESTATION, JRE_IDENTITY)
    assert [check["check"] for check in checks if not check["ok"]] == [
        "BBTools archive sha256"]


def test_jre_major_drift_is_refused(tmp_path):
    data = json.loads(JRE_IDENTITY.read_text())
    data["java_major"] = 11
    tampered = tmp_path / "jre-identity.json"
    tampered.write_text(json.dumps(data))
    checks = verify.check_pins(CONTAINERFILE, LINEAGE, ATTESTATION, tampered)
    assert "measured Java major" in [
        check["check"] for check in checks if not check["ok"]]


def test_class_manifest_matches_sha256sum_pipeline(tmp_path):
    (tmp_path / "current").mkdir()
    (tmp_path / "current/b.class").write_bytes(b"BB")
    (tmp_path / "current/a.class").write_bytes(b"AA")
    manifest, count = verify.class_manifest(tmp_path)
    lines = "".join(
        f"{hashlib.sha256(payload).hexdigest()}  current/{name}.class\n"
        for name, payload in (("a", b"AA"), ("b", b"BB")))
    assert count == 2
    assert manifest == hashlib.sha256(lines.encode()).hexdigest()


def test_jre_package_comparison_detects_drift(tmp_path):
    packages = tmp_path / "jre-packages.txt"
    expected = json.loads(JRE_IDENTITY.read_text())["packages"]
    packages.write_text("".join(f"{name}={version}\n"
                                for name, version in expected.items()))
    assert all(check["ok"]
               for check in verify.check_jre_packages(packages, JRE_IDENTITY))
    packages.write_text("openjdk-17-jre-headless=17.0.20\n")
    assert not all(check["ok"]
                   for check in verify.check_jre_packages(packages, JRE_IDENTITY))


def test_jre_package_record_reads_an_empty_version_as_absent(tmp_path):
    # dpkg-query -W prints a known-but-uninstalled package as "name=".
    # That is an explicit absence, not a crash and not an installed package.
    packages = tmp_path / "jre-packages.txt"
    expected = json.loads(JRE_IDENTITY.read_text())["packages"]
    packages.write_text("".join(f"{name}={version}\n"
                                for name, version in expected.items())
                        + "default-jre=\n")
    assert all(check["ok"]
               for check in verify.check_jre_packages(packages, JRE_IDENTITY))


def test_jre_package_record_absence_fails_an_expected_package(tmp_path):
    packages = tmp_path / "jre-packages.txt"
    expected = json.loads(JRE_IDENTITY.read_text())["packages"]
    missing = sorted(expected)[0]
    packages.write_text(
        "".join(f"{name}={version}\n" for name, version in expected.items()
                if name != missing) + f"{missing}=\n")
    assert [check["check"] for check in
            verify.check_jre_packages(packages, JRE_IDENTITY)
            if not check["ok"]] == [f"jre package {missing}"]


def test_archive_mode_with_synthetic_tree(tmp_path):
    root = tmp_path / "BBTools-synthetic"
    (root / "current").mkdir(parents=True)
    (root / "current/A.class").write_bytes(b"AA")
    (root / "tadpole.sh").write_bytes(b"#!/bin/sh\n")
    (root / "resources").mkdir()
    (root / "networks").mkdir()
    archive = tmp_path / "BBTools.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(root, arcname=root.name)
    manifest, _ = verify.class_manifest(root)
    args = {
        "BBTOOLS_ARCHIVE_SHA256": verify.sha256_file(archive),
        "TADPOLE_SCRIPT_SHA256": verify.sha256_file(root / "tadpole.sh"),
        "BBTOOLS_CLASS_MANIFEST_SHA256": manifest,
    }
    checks = verify.check_archive(archive, args)
    assert all(check["ok"] for check in checks), [
        check for check in checks if not check["ok"]]
