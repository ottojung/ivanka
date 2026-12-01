"""Final whole-seed MAX consensus, without MiCall's clinical depth cutoff.

Pinned MiCall 8511b5da: write_consensus and the *whole-seed* part of
write_consensus_all use the same seed_aminos, MAX mixture cutoff, and
discard_deletions=True. Only the depth threshold differs (100 versus 1).
Regional rows are additional reports, not additional assembled paths.
This module never executes MiCall or selects using truth.
"""
import csv
import hashlib
import io
from pathlib import Path

PHYSICAL_ORIGIN = "micall_final_uncovered_max_reference_panel_v1"
SYNTHETIC_ORIGIN = "micall_final_uncovered_max_abundant_truths_balanced_v2"
COVERED_PHYSICAL_ORIGIN = "micall_final_max_reference_panel_v1"
COVERED_SYNTHETIC_ORIGIN = "micall_final_max_abundant_truths_balanced_v2"
METHOD = "micall_whole_seed_max_min_coverage_1_v1"
LOW_COVERAGE_METHOD = "paired_whole_seed_max_acgt_call_difference_100_vs_1_v1"
BASES = frozenset("ACGT")
ALPHABET = frozenset("ACGTRYSWKMBDHVNX-")


def _single_sample_collation(root, scratch):
    """Recognize only an exact single-sample MiCall CSV collation.

    The driver adds a sample column to the complete scratch table. Compare
    every row and field (including regional and non-MAX reports), never just
    the scoring subset. Root is still the recorded final artifact; a genuine
    disagreement or multi-sample table remains an error.
    """
    a, b = (csv.DictReader(io.StringIO(x.decode("utf-8"), newline=""))
            for x in (root, scratch))
    fields = b.fieldnames or []
    if (a.fieldnames != ["sample", *fields] or not fields or "sample" in fields
            or len(fields) != len(set(fields))):
        return False
    rows_a, rows_b = list(a), list(b)
    if any(None in row or any(v is None for v in row.values())
           for row in rows_a + rows_b):
        return False
    samples = {row["sample"] for row in rows_a}
    return (len(samples) <= 1 and "" not in samples
            and [{k: row[k] for k in fields} for row in rows_a] == rows_b)


def _table(directory, name):
    root = Path(directory)
    files = [p for p in (root / name, root / "scratch" / name) if p.is_file()]
    if not files:
        raise FileNotFoundError(f"missing final {name}")
    if any(p.is_symlink() for p in files):
        raise ValueError(f"symlinked final {name}")
    data = files[0].read_bytes()
    if any(p.read_bytes() != data and not _single_sample_collation(data, p.read_bytes())
           for p in files[1:]):
        raise ValueError(f"conflicting final {name} copies")
    return data, hashlib.sha256(data).hexdigest(), str(files[0].relative_to(root))


def whole_seed_rows(data, *, uncovered):
    """A strict header-only report is a verified empty result, not missing.

    Whole-seed identity is (sample, seed, q-cutoff). Do not require a
    numbered prefix or appearance in the covered report: G2P and remap
    whole-seed rows are genuine read-derived reports, and a low-coverage
    path may be entirely absent from the covered report.
    """
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    seed = "seed" if uncovered else "region"
    offset = "seed-offset" if uncovered else "offset"
    required = {seed, "region", "q-cutoff", "consensus-percent-cutoff",
                "sequence", offset}
    fields = reader.fieldnames or []
    if not required <= set(fields) or len(fields) != len(set(fields)):
        raise ValueError("invalid whole-seed consensus header")
    result = {}
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("malformed consensus row")
        if row["consensus-percent-cutoff"] != "MAX":
            continue
        if uncovered and row["region"]:
            continue
        ident = (row.get("sample", ""), row[seed], row["q-cutoff"])
        if not ident[1] or not ident[2]:
            raise ValueError("missing whole-seed identity")
        seq = row["sequence"].upper()
        if not seq or set(seq) - ALPHABET or ident in result:
            raise ValueError("invalid or duplicate whole-seed MAX row")
        try:
            pos = int(row[offset])
        except ValueError as exc:
            raise ValueError("invalid seed offset") from exc
        # Negative seed coordinates can legitimately occur after alignment.
        result[ident] = (pos, seq)
    return result


def read_final(directory, *, uncovered=True):
    """Return logical path, digest and exact selected sequences."""
    data, digest, source = _table(
        directory, "conseq_all.csv" if uncovered else "conseq.csv")
    rows = whole_seed_rows(data, uncovered=uncovered)
    return {"source_output": source, "sha256": digest, "rows": rows,
            "sequences": [seq for _, seq in rows.values()]}


def _acgt(seq):
    return sum(c in BASES for c in seq)


def low_coverage(uncovered, covered):
    """Counts of unambiguous calls suppressed by MiCall's 100x threshold.

    No position-wise alignment of strings is necessary: the writer uses
    the same ordered SeedNucleotide values and same MAX/deletion policy
    in both reports. ACGT calls survive unchanged or are trimmed/masked.
    Ambiguity symbols and unresolved X are excluded from the denominator.
    Require per-seed per-letter monotonicity as a cheap consistency check;
    this cannot replace independent provenance validation of the two files.
    """
    u, c = uncovered["rows"], covered["rows"]
    if set(c) - set(u):
        raise ValueError("covered seed absent from uncovered final")
    total = retained = 0
    for ident, (_, seq) in u.items():
        old = c.get(ident, (0, ""))[1]
        if any(old.count(base) > seq.count(base) for base in BASES):
            raise ValueError("covered calls not a subset by base count")
        total += _acgt(seq)
        retained += _acgt(old)
    lost = total - retained
    return {"uncovered_final_acgt_bases": total,
            "covered_final_acgt_bases": retained,
            "low_coverage_acgt_bases": lost,
            "low_coverage_acgt_fraction": lost / total if total else None}


def pair(directory):
    """Two independently hashed final reports and low-coverage diagnostics."""
    uncovered, covered = (read_final(directory, uncovered=value)
                          for value in (True, False))
    return uncovered, covered, low_coverage(uncovered, covered)
