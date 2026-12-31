"""Start a blind-test bundle: verify it, unpack it, hand over to the sandbox run.

This file is the bundle's __main__.py. A bundle is one file:

    #!/usr/bin/env python3
    <payload: the members, back to back, at the offsets the manifest gives>
    <a zip archive with __main__.py (this file) and manifest.json>

Python runs a zip archive with data in front of it, so on the sandbox host

    python3 ivanka-blind-<commit>.pyz SAMPLES

runs this file with any Python 3.8 or newer. It checks every member's
SHA-256 while it unpacks the bundled Python, the source tree and the aligner
into the work folder (once; a second run reuses them), then runs
`benchmarks.blind.sandbox` with the bundled Python, which does the rest.
The image archive stays in the bundle until the sandbox run loads it.

Only the standard library is used here, because the host's own Python runs it.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

SCHEMA = "ivanka.blind.bundle.v1"
UNPACKED = ("source.tar.gz", "python.tar.gz", "minimap2")
BLOCK = 1 << 20


def read_manifest(bundle):
    with zipfile.ZipFile(bundle) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    if manifest.get("schema") != SCHEMA:
        raise SystemExit("this file is not an Ivanka blind-test bundle")
    return manifest


def member(manifest, name):
    for entry in manifest["members"]:
        if entry["name"] == name:
            return entry
    raise KeyError(name)


def stream(bundle, entry, sink):
    """Copy one member to sink(block); fail unless its SHA-256 matches."""
    digest, left = hashlib.sha256(), entry["size"]
    with open(bundle, "rb") as handle:
        handle.seek(entry["offset"])
        while left:
            block = handle.read(min(BLOCK, left))
            if not block:
                raise SystemExit(f"the bundle is cut short in {entry['name']}; copy it again")
            digest.update(block)
            sink(block)
            left -= len(block)
    if digest.hexdigest() != entry["sha256"]:
        raise SystemExit(f"{entry['name']} in the bundle is damaged (SHA-256 differs); copy it again")


def copy_out(bundle, entry, target):
    """Write one member to target, whole or not at all."""
    target = Path(target)
    partial = target.with_name(target.name + ".partial")
    with open(partial, "wb") as out:
        stream(bundle, entry, out.write)
    os.replace(partial, target)
    return target


def _inside(root, path):
    root = os.path.realpath(root)
    return os.path.commonpath([root, os.path.realpath(path)]) == root


def safe_extract(archive, dest):
    """Extract a tar.gz, refusing any member that would land outside dest."""
    dest = Path(dest)
    with tarfile.open(archive, "r:gz") as tar:
        for info in tar.getmembers():
            target = dest / info.name
            if os.path.isabs(info.name) or ".." in Path(info.name).parts or not _inside(dest, target):
                raise SystemExit(f"refusing archive member outside the folder: {info.name}")
            if info.issym() or info.islnk():
                link = info.linkname
                base = target.parent if info.issym() else dest
                if os.path.isabs(link) or not _inside(dest, base / link):
                    raise SystemExit(f"refusing link outside the folder: {info.name}")
            elif not (info.isfile() or info.isdir()):
                raise SystemExit(f"refusing special file in archive: {info.name}")
        if sys.version_info >= (3, 12):
            tar.extractall(dest, filter="tar")
        else:
            tar.extractall(dest)


def unpack(bundle, manifest, work):
    """Unpack the bundled Python, source and aligner once; return their folder."""
    root = Path(work) / "bundle"
    root.mkdir(parents=True, exist_ok=True)
    for name in UNPACKED:
        entry = member(manifest, name)
        marker = root / f".unpacked-{name}-{entry['sha256'][:16]}"
        if marker.is_file():
            continue
        print(f"unpacking {name} ...", flush=True)
        if name == "minimap2":
            target = copy_out(bundle, entry, root / "minimap2")
            target.chmod(0o755)
        else:
            folder = root / name.split(".")[0]
            if folder.exists():
                shutil.rmtree(folder)  # a half-finished earlier unpack of this bundle
            archive = copy_out(bundle, entry, root / name)
            folder.mkdir()
            safe_extract(archive, folder)
            archive.unlink()
        marker.write_text(entry["sha256"] + "\n")
    return root


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    bundle = Path(sys.argv[0]).resolve()
    if sys.version_info < (3, 8):
        raise SystemExit("this bundle needs Python 3.8 or newer to start")
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--work", type=Path)
    known, _ = parser.parse_known_args(argv)
    manifest = read_manifest(bundle)
    work = (known.work or Path.cwd() / f"ivanka-blind-{manifest['commit'][:12]}").resolve()
    root = unpack(bundle, manifest, work)
    python = root / "python" / "python" / "bin" / "python3"
    source = root / "source"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("PYTHON", "VIRTUAL_ENV"))}
    env.update(PYTHONPATH=f"{source}{os.pathsep}{source / 'benchmarks'}", PYTHONNOUSERSITE="1",
               PYTHONDONTWRITEBYTECODE="1")
    # -P: the caller's folder stays off sys.path; results land where they ran it.
    args = [str(python), "-P", "-m", "benchmarks.blind.sandbox", "--bundle", str(bundle),
            "--bundle-root", str(root), *argv]
    if known.work is None:
        args += ["--work", str(work)]
    os.execve(str(python), args, env)


if __name__ == "__main__":
    main()
