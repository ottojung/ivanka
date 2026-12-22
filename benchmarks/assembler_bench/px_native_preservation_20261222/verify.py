#!/usr/bin/env python3
"""Verify the repository-backed PX native preservation package.

Checks every file against SHA256SUMS and MANIFEST.json, reassembles files
that were split to stay below GitHub's per-file limit, and optionally runs
the official frozen-ten verifier against the staged payload.

Usage:
  python3 verify.py
  python3 verify.py --micall-checkout /path/to/MiCall.git
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
MANIFEST = PACKAGE / "MANIFEST.json"
SUMS = PACKAGE / "SHA256SUMS"
VERIFIER_MODULE = "assembler_bench.verify_px_frozen_ten_attestation"


def sha256_file(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_sums():
    failures = []
    checked = 0
    for line in SUMS.read_text().splitlines():
        if not line.strip():
            continue
        digest, _, relative = line.partition("  ")
        path = PACKAGE / relative
        checked += 1
        if not path.is_file():
            failures.append(f"missing {relative}")
        elif sha256_file(path) != digest:
            failures.append(f"digest mismatch {relative}")
    return checked, failures


def check_manifest():
    manifest = json.loads(MANIFEST.read_text())
    failures = []
    staged = {}
    for entry in manifest["files"]:
        if entry["storage"] == "direct":
            path = PACKAGE / "payload" / entry["path"]
            if not path.is_file():
                failures.append(f"missing {entry['path']}")
                continue
            if sha256_file(path) != entry["sha256"]:
                failures.append(f"digest mismatch {entry['path']}")
            staged[entry["path"]] = path
        else:
            hasher = hashlib.sha256()
            parts = []
            for part in entry["parts"]:
                path = PACKAGE / "payload" / part["path"]
                if not path.is_file():
                    failures.append(f"missing {part['path']}")
                    continue
                if sha256_file(path) != part["sha256"]:
                    failures.append(f"part digest mismatch {part['path']}")
                if path.stat().st_size != part["size"]:
                    failures.append(f"part size mismatch {part['path']}")
                hasher.update(path.read_bytes())
                parts.append(path)
            if hasher.hexdigest() != entry["sha256"]:
                failures.append(f"reassembled digest mismatch {entry['path']}")
            staged[entry["path"]] = parts
    return manifest, staged, failures


def stage_payload(staged, destination):
    for relative, source in staged.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(source, list):
            with open(target, "wb") as output:
                for part in source:
                    output.write(part.read_bytes())
        else:
            target.write_bytes(source.read_bytes())


def run_official_verifier(manifest, staged, micall_checkout):
    binding = manifest["verifier_binding"]
    with tempfile.TemporaryDirectory(prefix="px-native-stage-") as temporary:
        stage = Path(temporary)
        stage_payload(staged, stage)
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(PACKAGE.parents[1])
        completed = subprocess.run(
            [sys.executable, "-m", VERIFIER_MODULE,
             "--workspace-root", str(stage),
             "--micall-checkout", str(micall_checkout)],
            cwd=PACKAGE.parents[2], capture_output=True, env=environment)
    actual = hashlib.sha256(completed.stdout).hexdigest()
    failures = []
    if completed.returncode != 0:
        failures.append(f"official verifier exit {completed.returncode}: "
                        f"{completed.stderr.decode(errors='replace')[:400]}")
    if actual != binding["stdout_sha256"]:
        failures.append(f"official verifier stdout {actual} != "
                        f"{binding['stdout_sha256']}")
    try:
        report = json.loads(completed.stdout)
    except ValueError:
        report = {}
        failures.append("official verifier stdout is not JSON")
    for field in ("ok", "checked", "passed"):
        if report.get(field) != binding[field]:
            failures.append(f"official verifier {field} {report.get(field)!r} != "
                            f"{binding[field]!r}")
    return actual, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--micall-checkout", type=Path,
                        help="MiCall git repository containing frozen master")
    arguments = parser.parse_args()
    manifest, staged, manifest_failures = check_manifest()
    checked, sums_failures = check_sums()
    failures = manifest_failures + sums_failures
    result = {"sums_checked": checked,
              "manifest_files": len(manifest["files"]),
              "failures": failures}
    if arguments.micall_checkout:
        stdout_sha256, verifier_failures = run_official_verifier(
            manifest, staged, arguments.micall_checkout)
        result["official_verifier_stdout_sha256"] = stdout_sha256
        result["failures"] += verifier_failures
    result["ok"] = not result["failures"]
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
