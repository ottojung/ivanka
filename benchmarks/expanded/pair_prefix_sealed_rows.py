"""Extract the sealed v28 endpoint rows into the Rust conformance vector.

The v28 verdict is sealed read-only evidence: it is opened, digest-checked and
read, never regenerated. Keeping the extraction in one place lets the Rust
conformance test and the Python check consume exactly the same bytes.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERDICT = (ROOT / "benchmarks" / "expanded"
           / "x0Ksvf-endpoint-multiplicity-v28-20261222" / "verdict-v28.json")
TABLE = (ROOT / "src" / "assembler" / "run" / "read_backed" / "ranking"
         / "independent" / "single" / "tests"
         / "sealed_v28_endpoint_rows.tsv")
VERDICT_SHA256 = (
    "dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93")
HEADER = (
    "# Extracted mechanically from verdict-v28.json; do not edit by hand.",
    f"# source_sha256\t{VERDICT_SHA256}",
    "# kind\tseed\tspan_start\tspan_end\tsealed_category\tpairs"
    "\tdistinct\tmax_multiplicity\tdup5_fraction\tendpoint_amplified",
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(verdict):
    """Return the deterministic TSV text for one parsed v28 verdict."""
    lines = list(HEADER)
    for row in verdict["rows"]:
        stats = row["stats"]["20"]
        lines.append("\t".join((
            row["kind"],
            str(row["seed"]),
            str(row["span"][0]),
            str(row["span"][1]),
            row["sealed_category"],
            str(stats["pairs"]),
            str(stats["distinct_keys"]),
            str(stats["max_multiplicity"]),
            repr(float(stats["dup5_fraction"])),
            "true" if row["endpoint_amplified"] else "false",
        )))
    return "\n".join(lines) + "\n"


def load_verified():
    got = sha256(VERDICT)
    if got != VERDICT_SHA256:
        raise SystemExit(f"sealed verdict digest {got} != {VERDICT_SHA256}")
    return json.loads(VERDICT.read_text())


def main():
    TABLE.write_text(extract(load_verified()))
    print(f"wrote {TABLE} ({sha256(TABLE)})")


if __name__ == "__main__":
    main()
