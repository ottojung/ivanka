"""Registry of measured Ivanka builds that main may carry (founder decision 2026-12-21).

Main's Ivanka build tree (the paths that tag binding compares) must equal the build
tree of a source whose full candidate campaign passed P0 to P5 on the live work graph.
Unmeasured Ivanka source changes are developed on branches and on the integration
branch ``maxloop/next``; the measuring loop lands a build on main only after it
passed. This module computes the build key and checks a commit against the registry
in ``benchmarks/measured_builds.json``. It reads Git only; it changes nothing.

    python -m benchmarks.measured_builds key [REV]
    python -m benchmarks.measured_builds check [REV]
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

BUILD_PATHS = ("src", "Cargo.toml", "Cargo.lock", "build.rs", "source_lints", "tests")
REGISTRY = Path(__file__).with_name("measured_builds.json")


def build_key(rev="HEAD", *, cwd=None):
    """SHA-256 over the Git object ids of the build paths at REV."""
    lines = []
    for path in BUILD_PATHS:
        oid = subprocess.run(["git", "rev-parse", f"{rev}:{path}"], cwd=cwd, check=True,
                             capture_output=True, text=True).stdout.strip()
        lines.append(f"{path} {oid}\n")
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def registry(path=REGISTRY):
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != "ivanka.measured-builds.v1":
        raise ValueError("unexpected measured-builds schema")
    return doc["builds"]


def check(rev="HEAD", *, cwd=None, path=REGISTRY):
    key = build_key(rev, cwd=cwd)
    for row in registry(path):
        if row["build_key"] == key:
            return row
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("key", "check"):
        print(__doc__, file=sys.stderr)
        return 2
    rev = argv[1] if len(argv) > 1 else "HEAD"
    if argv[0] == "key":
        print(build_key(rev))
        return 0
    row = check(rev)
    if row is None:
        print(f"UNMEASURED: the Ivanka build tree of {rev} ({build_key(rev)}) is not a "
              "measured build in benchmarks/measured_builds.json. Ivanka source changes "
              "reach main only through a passing measured campaign (AGENTS.md, "
              "'Main carries only measured Ivanka builds').", file=sys.stderr)
        return 1
    print(f"MEASURED {row['source']} {row.get('tag', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
