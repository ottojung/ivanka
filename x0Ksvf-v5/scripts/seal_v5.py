#!/usr/bin/env python3
"""Copy the 141 reused sealed outputs into this bundle and write SEAL.sha256.

The copies preserve exact bytes and source provenance; the seal is then
self-contained and verifiable with `sha256sum -c SEAL.sha256`.
"""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "evidence"
HOME = Path("/workspace")
SOURCES = {
    "A": HOME / "6pLRGyQ1OslnekTNKrfiYi-x0Ksvf-cunning-20261213/verify",
    "B": HOME / "jcDc7kAV8fgD7RCNVUkZ7M-x0Ksvf-seed-gate-20261213/evidence",
    "C": HOME / "k091G7t08bIbeRZOQEU0Tb-hinges-x0Ksvf-repeat-20261213/evidence",
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    records = [json.loads(line) for line in (EV / "runs.jsonl").read_text().splitlines()]
    lines = []
    for record in records:
        source = record["source"]
        rel = record["source_path"]
        src = SOURCES[source] / rel
        dst = EV / "sealed" / source / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        digest = sha256(dst)
        assert digest == record["output_sha256"], (source, rel)
        lines.append(f"{digest}  sealed/{source}/{rel}")
    (EV / "SEAL.sha256").write_text("".join(line + "\n" for line in sorted(lines)))
    print(f"sealed {len(lines)} outputs")


if __name__ == "__main__":
    main()
