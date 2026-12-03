"""Prepare a validated, immutable-by-content benchmark snapshot for Skrynia.

The local package contains only public assets, never private execution inputs or
credentials. The transport is deliberately separate: upload all chunks and
verify their GET readback before replacing the single manifest object.
"""
import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path

from . import run_storage

SCHEMA = "ivanka.assembler-bench.store.v1"
CHUNK_BYTES = 4 * 1024 * 1024
MAX_DECODED_BYTES = 512 * 1024 * 1024
ASSETS = (
    "runs.json", "history.json", "mapping-diagnostics.json",
    "assembler-evidence.json", "container-image-ids.json",
    "live-fork-attestation.json", "resource-policy.json",
)
PREFIX = re.compile(r"ivanka_bench_[0-9a-f]{32}\Z")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n").encode()


def pack_files(files, destination, prefix, *, chunk_bytes=CHUNK_BYTES):
    """Pack exact logical bytes. Production callers must use prepare()."""
    if not PREFIX.fullmatch(prefix):
        raise ValueError("invalid public object prefix")
    if set(files) != set(ASSETS):
        raise ValueError("incomplete or unexpected public assets")
    if not 0 < chunk_bytes <= CHUNK_BYTES:
        raise ValueError("invalid chunk size")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    objects = destination / "objects"
    objects.mkdir()
    manifest = {"schema": SCHEMA, "assets": {}}
    for name in ASSETS:
        payload = files[name]
        if not isinstance(payload, bytes) or len(payload) > MAX_DECODED_BYTES:
            raise ValueError("invalid asset size: "+name)
        # Validate UTF-8 JSON, preserve exact original bytes.
        json.loads(payload.decode("utf-8"))
        compressed = gzip.compress(payload, compresslevel=4, mtime=0)
        chunks = []
        for start in range(0, len(compressed), chunk_bytes):
            chunk = compressed[start:start+chunk_bytes]
            sha = digest(chunk)
            key = prefix+"."+sha
            path = objects / key
            if path.exists():
                if path.read_bytes() != chunk:
                    raise ValueError("content address collision")
            else:
                path.write_bytes(chunk)
            chunks.append({"key": key, "bytes": len(chunk), "sha256": sha})
        manifest["assets"][name] = {
            "encoding": "gzip", "bytes": len(payload), "sha256": digest(payload),
            "chunks": chunks,
        }
    manifest_bytes = canonical(manifest)
    (destination / "manifest.json").write_bytes(manifest_bytes)
    return manifest


def prepare(site, destination, prefix):
    """Full privacy/provenance validation is mandatory at this boundary."""
    from .site_build import validate_public_site
    site = Path(site)
    validate_public_site(site)
    files = {}
    for name in ASSETS:
        path = site / "data" / name
        if name == "runs.json":
            files[name] = run_storage.read_bytes(site)
        else:
            if path.is_symlink() or not path.is_file():
                raise ValueError("unsafe public asset: "+name)
            files[name] = path.read_bytes()
    return pack_files(files, destination, prefix)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--prefix", required=True)
    args = parser.parse_args()
    manifest = prepare(args.site, args.output, args.prefix)
    print("PACKED_PUBLIC_SNAPSHOT", len(manifest["assets"]),
          digest((args.output / "manifest.json").read_bytes()))


if __name__ == "__main__":
    main()
