"""Truth-assisted, evaluation-only read-end depth for calibration diagnosis.

This counts high-quality exact matching bases of conservatively anchored
ungapped reads, NOT MiCall coverage, molecule depth, or admission evidence.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from itertools import zip_longest

import numpy as np

from .calibration_execution import load_plan, read, TRUTH, MATES
from .reconstructable_calibration import fingerprint, PARENT
from .score import read_fasta

K = 31
Q = 15
MIN_DEPTH = 100
DNA = frozenset(b"ACGT")
RC = bytes.maketrans(b"ACGT", b"TGCA")


def index_truths(truths, k=K):
    """Index unique oriented k-mers across all generating truths."""
    index = {}
    oriented = []
    for i, truth in enumerate(truths):
        if not truth or set(truth) - DNA:
            raise ValueError("expected nonempty unambiguous truth")
        oriented.append((truth, truth.translate(RC)[::-1]))
        for strand, seq in enumerate(oriented[-1]):
            for pos in range(len(seq) - k + 1):
                key = seq[pos:pos + k]
                index[key] = None if key in index else (i, strand, pos)
    return index, oriented


def placement(seq, index, oriented, k=K):
    """Require two nonoverlapping unique anchors and consistent coordinates."""
    hits = []
    for offset in range(0, len(seq) - k + 1, k):
        hit = index.get(seq[offset:offset + k])
        if hit is not None:
            i, strand, pos = hit
            hits.append((i, strand, pos - offset))
    if len(hits) < 2 or any(hit != hits[0] for hit in hits[1:]):
        return None
    i, strand, start = hits[0]
    truth = oriented[i][strand]
    if start < 0 or start + len(seq) > len(truth):
        return None
    return hits[0]


def fastq(path):
    with gzip.open(path, "rb") as stream:
        while header := stream.readline():
            seq, plus, quality = (stream.readline().rstrip(b"\r\n") for _ in range(3))
            if (not header.startswith(b"@") or not plus.startswith(b"+")
                    or not seq or len(seq) != len(quality)
                    or set(seq.upper()) - (DNA | {ord("N")})
                    or any(q < 33 or q > 126 for q in quality)):
                raise ValueError("malformed FASTQ record")
            name = header[1:].split()[0] if header[1:].split() else b""
            if name.endswith((b"/1", b"/2")):
                name = name[:-2]
            if not name:
                raise ValueError("missing FASTQ identifier")
            yield name, seq.upper(), quality


def paired_ends(folder):
    for a, b in zip_longest(*(fastq(folder / name) for name in MATES)):
        if a is None or b is None or a[0] != b[0]:
            raise ValueError("FASTQ mates missing or out of order")
        yield a[1:]
        yield b[1:]


def count_reads(truths, read_ends, k=K, q=Q):
    index, oriented = index_truths(truths, k)
    arrays = [[np.frombuffer(seq, dtype=np.uint8) for seq in pair] for pair in oriented]
    depth = [np.zeros(len(seq), dtype=np.int64) for seq in truths]
    total, placed, assigned = 0, 0, [0] * len(truths)
    for seq, quality in read_ends:
        total += 1
        hit = placement(seq, index, oriented, k)
        if hit is None:
            continue
        i, strand, start = hit
        matches = np.frombuffer(seq, dtype=np.uint8) == arrays[i][strand][start:start + len(seq)]
        # Reject poor ungapped matches, including indel-shifted reads.
        if int(matches.sum()) * 10 < len(seq) * 9:
            continue
        good = matches & (np.frombuffer(quality, dtype=np.uint8) >= q + 33)
        if strand:
            end = len(truths[i]) - start
            depth[i][end - len(seq):end] += good[::-1]
        else:
            depth[i][start:start + len(seq)] += good
        placed += 1
        assigned[i] += 1
    return total, placed, assigned, depth


def summarize(depth):
    length = len(depth)
    return {"length": length, "mean": float(depth.mean()),
            "minimum": int(depth.min()), "median": float(np.median(depth)),
            "p10": float(np.percentile(depth, 10)),
            "bases_at_least_100": int((depth >= MIN_DEPTH).sum()),
            "fraction_at_least_100": float((depth >= MIN_DEPTH).mean()),
            "first_150_minimum": int(depth[:150].min()),
            "last_150_minimum": int(depth[-150:].min())}


def audit_case(folder, hashes, manifest_pin):
    manifest = read(folder / "manifest.json")
    if fingerprint(folder / "manifest.json") != manifest_pin or manifest["sha256"] != hashes:
        raise ValueError("manifest mismatch")
    for name in (TRUTH, *MATES):
        if fingerprint(folder / name) != hashes[name]:
            raise ValueError("input mismatch")
    truths = [s.encode("ascii") for s in read_fasta(folder / TRUTH)]
    if len(truths) != len(manifest["nominal_fractions"]):
        raise ValueError("truth roster mismatch")
    total, placed, assigned, depth = count_reads(
        truths, paired_ends(folder))
    if total != 2 * manifest["pairs"]:
        raise ValueError("read end count mismatch")
    for name in (TRUTH, *MATES):
        if fingerprint(folder / name) != hashes[name]:
            raise ValueError("input changed during diagnostic")
    if fingerprint(folder / "manifest.json") != manifest_pin:
        raise ValueError("manifest changed during diagnostic")
    return {"case": folder.name, "manifest_sha256": manifest_pin,
            "input_sha256": hashes, "read_ends": total, "placed_read_ends": placed,
            "truths": [{"truth_index": i, "nominal_fraction": f,
                        "assigned_read_ends": assigned[i], **summarize(depth[i])}
                       for i, f in enumerate(manifest["nominal_fractions"])]}


def audit(parent, plan, plan_pin, selection, selection_pin):
    if fingerprint(selection) != selection_pin:
        raise ValueError("selection pin mismatch")
    chosen = read(selection)
    if (chosen["parent_cohort_sha256"] != PARENT
            or chosen["cohort_adopted"] is not False
            or chosen["p1_pass"] is not False
            or len(chosen["rows"]) != 464
            or len({r["parent"] for r in chosen["rows"]}) != 464):
        raise ValueError("selection cohort or roster differs")
    rows = [row for row in chosen["rows"] if row["status"] == "outstanding"]
    if not rows or len(rows) != chosen["counts"]["outstanding"]:
        raise ValueError("missing or duplicate outstanding selection")
    ids = [r["parent"] + "-bg180" for r in rows]
    verified = load_plan(plan, plan_pin, parent, ids)
    if verified.get("experiment_only"):
        raise ValueError("expected same-truth calibration plan")
    entries = verified["cases"]
    results = []
    for row, case in zip(rows, ids, strict=True):
        entry = entries[case]
        if row["parent_sha256"] != entry["parent_sha256"]:
            raise ValueError("selection/plan parent mismatch")
        original = audit_case(parent / row["parent"], entry["parent_sha256"],
                              entry["parent_manifest_sha256"])
        calibrated = audit_case(Path(verified["candidate_root"]) / case,
                                entry["candidate_sha256"], entry["candidate_manifest_sha256"])
        results.append({"parent": row["parent"], "original": original, "calibrated": calibrated})
        print("ANCHORED_DEPTH", case, flush=True)
    if fingerprint(selection) != selection_pin or fingerprint(plan) != plan_pin:
        raise ValueError("selection or plan changed during diagnostic")
    return {"schema": "ivanka.synthetic.anchored-input-depth.v1",
            "evaluation_only": True, "qualification": "NOT_EVALUATED",
            "selection_sha256": selection_pin, "plan_sha256": plan_pin,
            "diagnostic_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "anchor_k": K, "minimum_phred": Q, "diagnostic_depth": MIN_DEPTH,
            "cases": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--selection", type=Path, required=True)
    p.add_argument("--selection-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    result = audit(a.parent, a.plan, a.plan_sha256, a.selection, a.selection_sha256)
    with a.out.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
