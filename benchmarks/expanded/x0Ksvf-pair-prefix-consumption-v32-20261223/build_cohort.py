"""Build cohort.tsv: per-case input digests for a declared family list.

Reads each case's manifest.json sha256 map and re-hashes the actual files so a
manifest that drifted from its data cannot be pinned silently.
"""
import hashlib
import json
import sys
from pathlib import Path

COHORT = Path(sys.argv[1])
FAMILIES = sys.argv[2:]

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

print("case\tfamily\tpairs\thaplotypes\tmanifest\tfiles")
for family in FAMILIES:
    for case in sorted(COHORT.glob(f"{family}-s*")):
        manifest_path = case / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        entries = manifest["sha256"]
        for rel, expected in sorted(entries.items()):
            actual = sha256(case / rel)
            if actual != expected:
                raise SystemExit(f"manifest mismatch {case.name} {rel}: {actual} != {expected}")
        files = ",".join(f"{rel}={digest}" for rel, digest in sorted(entries.items()))
        print("\t".join(map(str, (case.name, manifest["family"],
                                  manifest["pairs"], manifest["haplotype_count"],
                                  sha256(manifest_path), files))))
