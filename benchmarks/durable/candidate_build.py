"""Prepare one measuring-loop candidate's portable binary and its source plan.

The measuring loop's own copies of these steps were erased with its folder; this
keeps them in the repository.  ``portable`` takes the native release binary that
a clean ``cargo build --release --locked`` of COMMIT produced and makes the
portable copy the frozen MiCall image can run, exactly as the earlier release
candidates were made: patchelf sets the interpreter to the base image's
``/lib64/ld-linux-x86-64.so.2`` and drops the Guix RUNPATH.  It checks the ELF
contract the COPY build relies on (same DT_NEEDED, no Guix RUNPATH, glibc
symbols no newer than 2.34), writes the provenance, ELF attestation and
reproduction receipt beside the binaries, and writes the source-named portable
plan (``benchmarks/expanded/release_portable_plans/<commit>.json``) that the
guarded COPY build, the postbuild receipt and the campaign read.  It builds no
image and starts nothing.

    python -m benchmarks.durable.candidate_build portable \\
        --commit SHA --dir /workspace/ivanka-candidates/cand-SHA7 \\
        --repo BUILT_CLONE --patchelf /gnu/store/...-patchelf-0.18.0/bin/patchelf \\
        --plan-out benchmarks/expanded/release_portable_plans/SHA.json
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from benchmarks.expanded import p1_bounded_pilot_runner as runner

PATCHELF_SHA256 = "810d509a70d7772f2debc9134142e990eca46022847f9b889ce2bd5bd2eb24c3"
BASE_GLIBC_VERSION = "2.36"
STATUS = "PORTABLE_BYTES_PRODUCED_NOT_IMAGE_BUILT"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def write_new(path, text):
    path = Path(path)
    require(not path.exists() and not path.is_symlink(), f"refuse to overwrite {path}")
    with path.open("x") as f:
        f.write(text)
    return sha256(path)


def check_portable(info):
    require(info["interp"] == runner.PORTABLE_INTERP, "portable interpreter differs")
    require(not info["guix_store_runpath"] and not info["runpath"], "portable RUNPATH left")
    require(info["needed"] == list(runner.PORTABLE_NEEDED), "DT_NEEDED differs from base contract")
    require(not info["glibc_minor_versions"]
            or max(info["glibc_minor_versions"]) <= runner.PORTABLE_MAX_GLIBC_MINOR,
            "glibc symbol newer than the base image allows")


def plan_doc(*, commit, native, native_sha, native_interp, portable, portable_sha,
             receipt, receipt_sha, local_elf_sha):
    """The single-candidate release portable plan, in the established layout."""
    return {
        "base_glibc_version": BASE_GLIBC_VERSION,
        "blocked_by": [
            "Guarded COPY-only build and postbuild image verification",
            "Comparable integrated measurements and complete qualification evidence",
        ],
        "build_executed": False,
        "candidates": [{
            "copy_only_build": {
                "containerfile": ("COPY-ONLY; FROM %s; COPY <portable-binary> "
                                  "/usr/local/bin/ivanka; no RUN" % runner.PARENT_IMAGE),
                "executed": False,
                "portable_stage_path": str(portable),
                "portable_stage_sha256": portable_sha,
                "requires_verified_image_identity_post_build": True,
            },
            "image_built": False,
            "image_identity_verified": False,
            "native_binary_path": str(native),
            "native_binary_sha256": native_sha,
            "native_interp": native_interp,
            "portable_binary_path": str(portable),
            "portable_binary_sha256": portable_sha,
            "portable_image": None,
            "role": "bounded-coherent-p0-p1-" + commit[:7],
            "source_commit": commit,
        }],
        "contract": {
            "guix_store_runpath_forbidden": True,
            "max_glibc_symbol_version": "2.%d" % runner.PORTABLE_MAX_GLIBC_MINOR,
            "native_artifact_retained": True,
            "needed_unchanged": True,
            "post_build_image_identity_gate_required": True,
            "pt_interp_required": runner.PORTABLE_INTERP,
            "silent_substitution_forbidden": True,
            "verify_before_arm": True,
        },
        "execution": "blocked",
        "integration_base": commit,
        "materialization_receipt": {
            "local_elf_evidence_sha256": local_elf_sha,
            "patchelf_sha256": PATCHELF_SHA256,
            "path": str(receipt),
            "sha256": receipt_sha,
        },
        "non_claims": [
            "No OCI image built, imported or verified",
            "No container or arm launched",
            "No qualification or tag",
        ],
        "portable_base_image": runner.PARENT_IMAGE,
        "prepared_only": True,
        "schema": runner.RELEASE_PORTABLE_SCHEMA,
        "status": STATUS,
    }


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def portable(commit, directory, repo, patchelf, plan_out):
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "full commit required")
    directory = Path(directory) / "portable"
    native = directory / "ivanka-native"
    port = directory / "ivanka-portable"
    require(native.is_file() and not native.is_symlink(), "native binary missing")
    require(git(repo, "rev-parse", "HEAD") == commit, "built clone is not at the commit")
    require(sha256(patchelf) == PATCHELF_SHA256, "patchelf differs from the pinned build tool")
    native_sha = sha256(native)
    native_info = runner.inspect_elf_portability(native)
    require("/gnu/store/" in native_info["interp"], "native binary is not the Guix build")
    require(native_info["needed"] == list(runner.PORTABLE_NEEDED), "native DT_NEEDED differs")
    require(not port.exists(), "portable binary already exists")
    shutil.copyfile(native, port)
    port.chmod(0o755)
    subprocess.run([str(patchelf), "--set-interpreter", runner.PORTABLE_INTERP,
                    "--remove-rpath", str(port)], check=True)
    info = runner.inspect_elf_portability(port)
    check_portable(info)
    port_sha = sha256(port)
    require(port_sha != native_sha, "patchelf changed nothing")
    tool = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout
    provenance = "\n".join([commit, git(repo, "rev-parse", "HEAD^{tree}"),
                            tool("rustc", "-vV").strip(), tool("cargo", "--version").strip(),
                            "%s  Cargo.lock" % sha256(Path(repo) / "Cargo.lock"), ""])
    prov_sha = write_new(directory / "build-provenance.txt", provenance)
    elf = {"native": native_info, "native_sha256": native_sha, "patchelf_sha256": PATCHELF_SHA256,
           "portable": info, "portable_sha256": port_sha}
    elf_sha = write_new(directory / "elf-attestation-local.json", json.dumps(elf, indent=2, sort_keys=True) + "\n")
    log = Path(directory).parent / "cargo-build-release.log"
    receipt = {"build_log_sha256": sha256(log), "build_provenance_sha256": prov_sha,
               "image_built": False, "launch_authority": False,
               "local_elf_evidence_sha256": elf_sha, "native_sha256": native_sha,
               "patchelf_sha256": PATCHELF_SHA256, "portable_sha256": port_sha,
               "schema": "ivanka.release.portable-reproduction.v1", "source_commit": commit,
               "source_tree": git(repo, "rev-parse", "HEAD^{tree}"), "status": STATUS}
    rpath = directory / "reproduction-receipt.json"
    receipt_sha = write_new(rpath, json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    doc = plan_doc(commit=commit, native=native, native_sha=native_sha,
                   native_interp=native_info["interp"], portable=port, portable_sha=port_sha,
                   receipt=rpath, receipt_sha=receipt_sha, local_elf_sha=elf_sha)
    plan_sha = write_new(plan_out, json.dumps(doc, indent=2, sort_keys=True) + "\n")
    return {"portable": str(port), "portable_sha256": port_sha, "native_sha256": native_sha,
            "plan": str(plan_out), "plan_sha256": plan_sha}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("portable")
    p.add_argument("--commit", required=True)
    p.add_argument("--dir", required=True, type=Path)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--patchelf", required=True, type=Path)
    p.add_argument("--plan-out", required=True, type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(portable(args.commit, args.dir, args.repo, args.patchelf, args.plan_out),
                     indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
