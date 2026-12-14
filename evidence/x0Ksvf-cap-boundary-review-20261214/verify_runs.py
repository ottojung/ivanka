#!/usr/bin/env python3
"""Independent runs.jsonl / SEAL / arm-count verification for the v4 bundle."""
import collections
import hashlib
import json
import os
import sys

root = sys.argv[1]
out = os.path.join(root, "out-v4")
runs = os.path.join(out, "runs.jsonl")
seal = os.path.join(out, "SEAL.sha256")

records = []
with open(runs) as f:
    for line in f:
        line = line.strip()
        if line:
            records.append(json.loads(line))

keys = [(r["arm"], r["name"]) for r in records]
counts = collections.Counter(a for a, _ in keys)
sealed = {}
with open(seal) as f:
    for line in f:
        digest, path = line.split()
        sealed[path] = digest

by_arm_name = {}
for r in records:
    by_arm_name[(r["arm"], r["name"])] = r["record"]

missing = []
mismatched = []
for (arm, name), rec in by_arm_name.items():
    path = f"{arm}/{name}.fasta"
    if path not in sealed:
        missing.append(path)
    elif sealed[path] != rec["sha256"]:
        mismatched.append(path)

# Every SEAL entry has a run record and the file on disk matches SEAL.
unrecorded = [p for p in sealed if p not in {f"{a}/{n}.fasta" for a, n in by_arm_name}]
disk_mismatch = []
for path, digest in sealed.items():
    full = os.path.join(out, path)
    if not os.path.exists(full):
        disk_mismatch.append(path + " (missing)")
        continue
    h = hashlib.sha256()
    with open(full, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        disk_mismatch.append(path + " (digest)")

expected_counts = {"base": 11, "off": 162, "on64": 162, "on16": 64,
                   "on32": 64, "on96": 96, "on128": 96}
ok = (len(records) == 655
      and len(by_arm_name) == 655
      and all(r["record"]["rc"] == 0 for r in records)
      and not missing and not mismatched and not unrecorded and not disk_mismatch
      and dict(counts) == expected_counts
      and len(sealed) == 655)
print(json.dumps({
    "records": len(records),
    "unique_keys": len(by_arm_name),
    "duplicates": len(records) - len(by_arm_name),
    "nonzero_rc": sum(1 for r in records if r["record"]["rc"] != 0),
    "arm_counts": dict(counts),
    "seal_entries": len(sealed),
    "missing_from_seal": len(missing),
    "run_seal_digest_mismatch": len(mismatched),
    "sealed_without_record": len(unrecorded),
    "disk_mismatch": len(disk_mismatch),
    "OK": ok,
}, indent=2))
sys.exit(0 if ok else 1)
