#!/usr/bin/env python3
"""Offline verifier for the Tadpole donor recipe and the measured pilot identity.

The donor recipe has no lineage identity, so its content pins are checked
against the frozen lineage, the frozen-ten parent attestation and the JRE
identity read from the measured pilot image.  With ``--archive`` the byte-pinned BBTools
archive is extracted into a temporary directory and the script hash and
committed-class manifest are re-computed.  With ``--jre-packages`` a donor's
``/opt/jre-packages.txt`` is compared with the measured pilot.  With
``--rebuild-request`` the post-loss rebuild request is checked against the
current tree: it must keep the lost donor identity out of every current build
input, its final command template must equal the committed plan render, and its
native-contract claims must name tests that exist in the committed adapter
fixture.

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


REBUILD_SCHEMA = "ivanka.px-b.tadpole-rebuild-request.v1"
# The donor identity verified absent from the configured store on 2026-12-21.
LOST_DONOR_ID = ("2f20c908b01303adbded6cb605389e8bedb8aceca7dec3a5fb03e00698e5671d")
LOST_DONOR_MANIFEST = (
    "sha256:322049b56d9ea6fb0d7f2973916bb2e4c2c3abb011ebb9fdbfde5cfd84f07a61")
LOST_DONOR_TAG = ("localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de")
LOST_DONOR_IDENTITIES = (LOST_DONOR_ID, LOST_DONOR_MANIFEST, LOST_DONOR_TAG)


def _leaves(value: object, path: tuple[str, ...] = ()):
    """Yield ``(path, string)`` for every string leaf of a JSON document."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _leaves(item, path + (str(key),))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _leaves(item, path + (str(index),))
    elif isinstance(value, str):
        yield path, value


def check_rebuild_request(packet: Path, repo_root: Path) -> list[dict]:
    """Check the Tadpole rebuild request against the current tree.

    The lost donor is a measurement record, not a build input: it may appear
    only inside ``verified_loss``.  The final command is checked by rendering
    the committed plan with synthetic valid values, so a template edit cannot
    drift from the plan the window would actually use.
    """
    # The script also runs directly from benchmarks/assembler_bench, where the
    # sibling exploratory_builds package is not yet on sys.path.
    benchmarks_dir = str(repo_root / "benchmarks")
    if benchmarks_dir not in sys.path:
        sys.path.insert(0, benchmarks_dir)
    from exploratory_builds import plan as plan_module

    checks: list[dict] = []
    request = json.loads(packet.read_text())
    plans = json.loads((repo_root / "benchmarks/exploratory_builds"
                        / "build_plans.json").read_text())
    row = next(item for item in plans["builds"] if item["id"] == "tadpole")
    lineage = json.loads((repo_root / "benchmarks/exploratory_builds"
                          / "frozen_tadpole_lineage.json").read_text())
    policy = json.loads((repo_root / "benchmarks/assembler_bench"
                         / "exploratory_candidates.json").read_text())["policy"]

    _check(checks, "request schema", request.get("schema"), REBUILD_SCHEMA)
    _check(checks, "requested tool", request.get("requested_tool"), "tadpole")
    _check(checks, "request grants nothing", request.get("grants_promotion"), False)
    _check(checks, "request is nonqualifying", request.get("nonqualifying"), True)

    # A lost identity is evidence to preserve, never an input to rebuild from.
    for lost in LOST_DONOR_IDENTITIES:
        outside = [path for path, value in _leaves(request)
                   if lost in value and path[:1] != ("verified_loss",)]
        _check(checks, f"lost identity confined to verified_loss: {lost[:26]}",
               outside, [])
    _check(checks, "donor rebuild tag is a new name",
           request["donor_rebuild"]["tag"] != LOST_DONOR_TAG, True)
    _check(checks, "donor rebuild is a new identity",
           request["donor_rebuild"]["identity_is_new"], True)
    donor_template = " ".join(request["donor_rebuild"]["command_template"])
    _check(checks, "donor command names its tag",
           "{DONOR_TAG}" in donor_template, True)

    _check(checks, "final target tag", request["final_rebuild"]["target_tag"],
           row["image_tag"])
    outcome = request.get("outcome")
    if outcome is None:
        _check(checks, "lineage donor identity is unset",
               lineage.get("donor_image_id"), None)
        _check(checks, "lineage final identity is unset",
               lineage.get("final_image_sha256"), None)
    else:
        # The window executed: the lineage now carries the attested identities,
        # and the outcome record must agree with both the lineage and its own
        # attestation file.
        _check(checks, "outcome is nonqualifying",
               outcome.get("qualifying"), False)
        _check(checks, "lineage donor identity is attested",
               lineage.get("donor_image_id"), outcome.get("donor_image_id"))
        _check(checks, "lineage final identity is attested",
               lineage.get("final_image_sha256"), outcome.get("final_image_sha256"))
        _check(checks, "outcome donor is not the lost donor",
               outcome.get("donor_image_id") in LOST_DONOR_IDENTITIES, False)
        attestation = repo_root / str(outcome.get("attestation"))
        _check(checks, "outcome attestation digest",
               sha256_file(attestation) if attestation.is_file() else None,
               outcome.get("attestation_sha256"))
    for field in request["final_rebuild"]["attest_after_build"]:
        _check(checks, f"attested lineage field exists: {field}",
               field in lineage, True)

    # The template must be exactly the committed plan with the donor values
    # left as placeholders, not a hand-written or stale argv.
    fake_digest, fake_id = "sha256:" + "a" * 64, "b" * 64
    replacements = {
        "{DONOR_MANIFEST}": fake_digest,
        "{DONOR_IMAGE_ID}": fake_id,
        "{ADAPTER_CHECKOUT}": "/tmp/adapter",
        "{REGISTRY_PATH}": "/tmp/exploratory_candidates.json",
    }

    def substitute(token: str) -> str:
        for placeholder, value in replacements.items():
            token = token.replace(placeholder, value)
        return token

    rendered = [substitute(token)
                for token in request["final_rebuild"]["command_template"]]
    expected = plan_module.render(
        plans, "tadpole", None, None, "/tmp/adapter",
        "/tmp/exploratory_candidates.json",
        {"ASSEMBLER_TOOL_IMAGE": fake_digest, "TOOL_IMAGE_ID": fake_id})
    _check(checks, "final command template", rendered, expected)
    joined_template = " ".join(request["final_rebuild"]["command_template"])
    _check(checks, "final template has every donor placeholder",
           [placeholder for placeholder in sorted(replacements)
            if placeholder not in joined_template], [])

    inputs = request["current_tree_inputs"]
    for relative, expected_digest in sorted(inputs["files"].items()):
        path = repo_root / relative
        _check(checks, f"tree digest {relative}",
               sha256_file(path) if path.is_file() else None, expected_digest)

    canary = request["canary_gate"]
    for field, expected_value in (
            ("plan_only", True), ("executed", False), ("not_a_benchmark", True),
            ("qualifying", False), ("gated_on_parent_global_admission_receipt", True),
            ("pilot_registry_names_this_image", False)):
        _check(checks, f"canary {field}", canary.get(field), expected_value)
    _check(checks, "canary counts", canary.get("canaries"),
           {"physical": 1, "synthetic": 1})
    _check(checks, "canary input is reference-free",
           canary["input"]["no_reference_or_truth_input"], True)
    _check(checks, "canary rss bound", canary["resource_bounds"]["rss_bytes_max"],
           policy["max_sampled_process_tree_rss_bytes"])
    _check(checks, "canary wall bound",
           canary["resource_bounds"]["wall_seconds_max"],
           policy["max_container_wall_seconds"])

    native = canary["native_contract"]
    for field in ("paired_fastq", "empty_fasta_is_legitimate_zero_contigs",
                  "nonzero_exit_propagates",
                  "missing_fasta_after_zero_exit_is_an_error"):
        _check(checks, f"native contract {field}", native.get(field), True)
    fixture_test = (repo_root / "benchmarks/exploratory_builds/fixtures"
                    / "frozen-tadpole/test_benchmark_assembler.py")
    fixture_text = fixture_test.read_text() if fixture_test.is_file() else ""
    for role, test_name in sorted(native["native_contract_test_names"].items()):
        _check(checks, f"native contract test {role}",
               test_name in fixture_text, True)

    migration = request["registry_migration"]
    _check(checks, "registry migration is separate",
           migration["separate_parent_owned_step"], True)
    _check(checks, "registry migration is not granted", migration["status"],
           "blocked")

    superseded = request["supersedes"]
    superseded_path = repo_root / superseded["path"]
    _check(checks, "superseded request digest",
           sha256_file(superseded_path) if superseded_path.is_file() else None,
           superseded["sha256"])
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--containerfile", type=Path)
    parser.add_argument("--lineage", type=Path)
    parser.add_argument("--attestation", type=Path)
    parser.add_argument("--jre-identity", type=Path)
    parser.add_argument("--archive", type=Path,
                        help="extract and verify the pinned BBTools archive")
    parser.add_argument("--jre-packages", type=Path,
                        help="donor /opt/jre-packages.txt to compare")
    parser.add_argument("--rebuild-request", type=Path,
                        help="check the post-loss Tadpole rebuild request")
    parser.add_argument("--repo-root", type=Path,
                        default=Path(__file__).resolve().parents[2],
                        help="ivanka tree the rebuild request is checked against")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    options = parser.parse_args(argv)

    pin_args = (options.containerfile, options.lineage, options.attestation,
                options.jre_identity)
    if any(value is not None for value in pin_args) and not all(
            value is not None for value in pin_args):
        parser.error("--containerfile, --lineage, --attestation and "
                     "--jre-identity go together")
    if not any(value is not None for value in pin_args) and not (
            options.rebuild_request):
        parser.error("pass the pin files or --rebuild-request")

    checks: list[dict] = []
    if options.containerfile:
        checks += check_pins(options.containerfile, options.lineage,
                             options.attestation, options.jre_identity)
    if options.archive:
        if not options.containerfile:
            parser.error("--archive needs --containerfile")
        args = parse_containerfile_args(options.containerfile.read_text())
        checks += check_archive(options.archive, args)
    if options.jre_packages:
        if not options.jre_identity:
            parser.error("--jre-packages needs --jre-identity")
        checks += check_jre_packages(options.jre_packages, options.jre_identity)
    if options.rebuild_request:
        checks += check_rebuild_request(options.rebuild_request,
                                        options.repo_root)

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
