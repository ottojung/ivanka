#!/usr/bin/env python3
"""Offline verifier for the Tadpole donor recipe and the measured pilot identity.

The donor recipe has no lineage identity, so its content pins are checked
against the frozen lineage, the frozen-ten parent attestation and the JRE
identity read from the measured pilot image.  With ``--archive`` the byte-pinned BBTools
archive is extracted into a temporary directory and the script hash and
committed-class manifest are re-computed.  With ``--jre-packages`` a donor's
``/opt/jre-packages.txt`` is compared with the measured pilot.

This script never starts a container, touches an image store, registry, lock,
lease or benchmark worker.  It reads ordinary files only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tarfile
import tempfile
from pathlib import Path

ARG_LINE = re.compile(r"^ARG\s+([A-Z0-9_]+)=(\S+)\s*$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_containerfile_args(text: str) -> dict[str, str]:
    """Return the defaulted ARG values of one Containerfile."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = ARG_LINE.match(line.strip())
        if match:
            values[match.group(1)] = match.group(2)
    return values


def class_manifest(root: Path) -> tuple[str, int]:
    """Recompute the recipe's sorted-class sha256 manifest under ``root``.

    Equivalent to, inside the extracted BBTools tree::

        LC_ALL=C find current -name '*.class' | sort | xargs sha256sum | sha256sum
    """
    current = root / "current"
    paths = sorted(
        (path.relative_to(root).as_posix() for path in current.rglob("*.class")),
        key=lambda value: value.encode(),
    )
    digest = hashlib.sha256()
    for relative in paths:
        digest.update(f"{sha256_file(root / relative)}  {relative}\n".encode())
    return digest.hexdigest(), len(paths)


def parse_package_versions(text: str) -> dict[str, str | None]:
    """Parse ``package=version`` lines, as written by dpkg-query.

    ``dpkg-query -W`` also prints a known package that is not installed with
    an empty version. Keep that as an explicit absence instead of dropping
    the line, so a comparison cannot mistake it for an installed package.
    """
    packages: dict[str, str | None] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        name, separator, version = line.partition("=")
        if not separator or not name:
            raise ValueError(f"malformed package line: {line!r}")
        packages[name] = version or None
    return packages


def _check(checks: list[dict], name: str, actual: object, expected: object) -> None:
    checks.append({
        "check": name,
        "expected": expected,
        "actual": actual,
        "ok": actual == expected,
    })


def attested_parent_image(attestation: dict) -> object:
    """Return the parent image ID the donor recipe's FROM argument names.

    Attestations record that ID as ``frozen_parent_image_id``; the older
    frozen-ten record stores the same ID in a field named
    ``frozen_parent_image_sha256``. That legacy field is the only fallback:
    a record carrying a real manifest digest cannot satisfy an image-ID pin,
    and the comparison fails closed instead of accepting it.
    """
    if "frozen_parent_image_id" in attestation:
        return attestation["frozen_parent_image_id"]
    return attestation.get("frozen_parent_image_sha256")


def check_pins(containerfile: Path, lineage: Path, attestation: Path,
               jre_identity: Path) -> list[dict]:
    """Cross-check every content pin the donor recipe declares."""
    args = parse_containerfile_args(containerfile.read_text())
    lineage_data = json.loads(lineage.read_text())
    attestation_data = json.loads(attestation.read_text())
    jre = json.loads(jre_identity.read_text())
    checks: list[dict] = []

    _check(checks, "parent image",
           args.get("MICALL_PARENT_IMAGE"),
           attested_parent_image(attestation_data))
    _check(checks, "BBTools source commit",
           args.get("BBTOOLS_SOURCE_COMMIT"),
           lineage_data.get("tool_source_commit"))
    _check(checks, "BBTools archive sha256",
           args.get("BBTOOLS_ARCHIVE_SHA256"),
           lineage_data.get("tool_archive_sha256"))
    _check(checks, "tadpole.sh sha256",
           args.get("TADPOLE_SCRIPT_SHA256"),
           lineage_data.get("tool_script_sha256"))
    _check(checks, "measured image id",
           jre.get("image_id"),
           lineage_data.get("existing_image_evidence", {}).get("image_sha256"))
    _check(checks, "measured Java major", jre.get("java_major"), 17)

    packages = jre.get("packages", {})
    _check(checks, "measured default-jre-headless present",
           any(name == "default-jre-headless" and version.startswith("2:1.17")
               for name, version in packages.items()), True)
    _check(checks, "recipe installs the measured JRE family",
           "default-jre-headless" in containerfile.read_text(), True)
    return checks


def check_archive(archive: Path, args: dict[str, str]) -> list[dict]:
    """Verify the byte-pinned BBTools archive against the recipe constants."""
    checks: list[dict] = []
    _check(checks, "archive sha256", sha256_file(archive),
           args.get("BBTOOLS_ARCHIVE_SHA256"))
    with tempfile.TemporaryDirectory(prefix="tadpole-donor-verify-") as scratch:
        with tarfile.open(archive, "r:*") as tar:
            tar.extractall(scratch, filter="data")
        roots = [path for path in Path(scratch).iterdir() if path.is_dir()]
        if len(roots) != 1:
            raise RuntimeError(f"archive has {len(roots)} top-level directories")
        root = roots[0]
        _check(checks, "tadpole.sh sha256", sha256_file(root / "tadpole.sh"),
               args.get("TADPOLE_SCRIPT_SHA256"))
        manifest, _ = class_manifest(root)
        _check(checks, "class manifest sha256", manifest,
               args.get("BBTOOLS_CLASS_MANIFEST_SHA256"))
        for directory in ("resources", "networks"):
            checks.append({"check": f"{directory} directory", "expected": True,
                           "actual": (root / directory).is_dir(),
                           "ok": (root / directory).is_dir()})
    return checks


def check_jre_packages(packages_file: Path, jre_identity: Path) -> list[dict]:
    """Compare a donor's recorded JRE packages with the measured pilot."""
    expected = json.loads(jre_identity.read_text()).get("packages", {})
    actual = parse_package_versions(packages_file.read_text())
    checks: list[dict] = []
    for name in sorted(set(expected) | set(actual)):
        _check(checks, f"jre package {name}", actual.get(name),
               expected.get(name))
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--containerfile", type=Path, required=True)
    parser.add_argument("--lineage", type=Path, required=True)
    parser.add_argument("--attestation", type=Path, required=True)
    parser.add_argument("--jre-identity", type=Path, required=True)
    parser.add_argument("--archive", type=Path,
                        help="extract and verify the pinned BBTools archive")
    parser.add_argument("--jre-packages", type=Path,
                        help="donor /opt/jre-packages.txt to compare")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    options = parser.parse_args(argv)

    checks = check_pins(options.containerfile, options.lineage,
                        options.attestation, options.jre_identity)
    if options.archive:
        args = parse_containerfile_args(options.containerfile.read_text())
        checks += check_archive(options.archive, args)
    if options.jre_packages:
        checks += check_jre_packages(options.jre_packages, options.jre_identity)

    failed = [check for check in checks if not check["ok"]]
    result = {"schema": "ivanka.exploratory.tadpole-donor-verification.v1",
              "ok": not failed, "checks": checks}
    if options.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for check in checks:
            status = "PASS" if check["ok"] else "FAIL"
            print(f"{status} {check['check']}: {check['actual']!r}")
        print(f"{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
