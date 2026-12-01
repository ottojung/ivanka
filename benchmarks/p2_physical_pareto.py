"""Read-only, alias-indexed physical diagnostic comparison against all six rivals.

Only original successful rows, exact source/image/FASTQ-bound sidecars, and
verified longest-final-MAX tables participate. No retry substitution, no
assembler runs, no new qualification gate, no private sample names in output.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from compressed_tables import logical_digest, open_table, TableError
from produce_exact_coverage import longest_max_conseq, summarize

TOOLS = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")
TRACKS = ("exact_coverage", "exact_coverage_overlapped")
METHOD = "micall-longest-final-MAX-exact-v2"
MODULE_COMMIT = "9e51bc1e5622b4a199fd388c4947f82126710c49"
MODULE_SHA = "3d3b3d38ea83d1a3bb6872ef20cc5a8f1177ee3e6a272c635aa28dd77ba6f4ee"


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_fingerprint(witness):
    hashes = [item["sha256"] for item in witness]
    if len(hashes) != 2 or any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h)
                               for h in hashes):
        raise ValueError("invalid original read-pair witness")
    return hashlib.sha256("".join(hashes).encode()).hexdigest()


def load_records(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()
            if line.strip()]
    records = {r["sample"]: r for r in rows}
    if len(records) != len(rows):
        raise ValueError("duplicate original physical records")
    return records


def metrics(values):
    summary = summarize(values)
    return {k: summary[k] for k in
            ("length", "zero_count", "zero_fraction", "longest_zero_run",
             "mean", "breadth_ge_1")} | {
                 "supported_bases": summary["length"] - summary["zero_count"]}


def read_tracks(path, name, length):
    depths = {track: [] for track in TRACKS}
    with open_table(path) as stream:
        for index, row in enumerate(csv.DictReader(stream), 1):
            if row["contig"] != name or int(row["position"]) != index:
                raise ValueError("exact coverage positional identity differs")
            for track in TRACKS:
                value = int(row[track])
                if value < 0:
                    raise ValueError("negative exact coverage")
                depths[track].append(value)
            if depths[TRACKS[1]][-1] > depths[TRACKS[0]][-1]:
                raise ValueError("interior depth exceeds full depth")
    if any(len(values) != length for values in depths.values()):
        raise ValueError("exact coverage length differs")
    return {track: metrics(values) for track, values in depths.items()}


def verify_sidecar(record, witness, path):
    arm = record["arm"]
    doc = json.loads(path.read_text())
    expected = arm["metrics"]["outputs"]["conseq.csv"]["sha256"]
    if (record["input_sha256"] != read_fingerprint(witness)
            or arm["image_id"] != record["image_id"]
            or doc["source_image_sha256"] != record["image_id"]
            or doc["source_conseq_sha256"] != expected
            or doc["source_fastq_sha256"] != [r["sha256"] for r in witness]
            or doc["method"] != METHOD or doc["overlap_size"] != 70
            or doc["micall_fork_source_commit"] != MODULE_COMMIT
            or doc["micall_exact_coverage_module_sha256"] != MODULE_SHA):
        raise ValueError("sidecar source binding differs")
    consensus = Path(arm["artifact_dir"]) / "conseq.csv"
    if sha(consensus) != expected:
        raise ValueError("final MAX source digest differs")
    name, sequence = longest_max_conseq(consensus)
    if (name != doc["contig"] or len(sequence) != doc["bases"]
            or hashlib.sha256(sequence.encode()).hexdigest()
            != doc["selected_sequence_sha256"]):
        raise ValueError("longest MAX selection differs")
    table = path.parent / "exact_coverage.csv"
    if logical_digest(table)[0] != doc["exact_coverage_sha256"]:
        raise ValueError("exact coverage digest differs")
    values = read_tracks(table, name, len(sequence))
    for track in TRACKS:
        for key, value in values[track].items():
            if key != "supported_bases" and value != doc["tracks"][track][key]:
                raise ValueError("recorded track summary differs")
    if doc["uncovered"] != values[TRACKS[0]]["zero_count"]:
        raise ValueError("uncovered count differs")
    return {"status": "verified", "image": record["image_id"],
            "conseq_sha256": expected, "sidecar_sha256": sha(path),
            "score": record["measurement"]["score"], "tracks": values}


def observation(record, witness, sidecars, tool):
    if record is None:
        return {"status": "missing_original_record"}
    if record["status"] != "finished" or record["failed"] is not False:
        return {"status": "original_failed"}
    sample = record["sample"]
    token = hashlib.sha256(sample.encode()).hexdigest()
    path = sidecars / "real" / tool / token / tool / "provenance.json"
    if not path.is_file():
        # A missing sidecar can mean a successful pipeline produced no MAX
        # target. Inspect only the bound, verified source; never infer zero.
        try:
            if record["input_sha256"] != read_fingerprint(witness):
                raise ValueError("original read-pair binding differs")
            arm = record["arm"]
            consensus = Path(arm["artifact_dir"]) / "conseq.csv"
            if arm["image_id"] != record["image_id"] or sha(consensus) != arm["metrics"]["outputs"]["conseq.csv"]["sha256"]:
                raise ValueError("final MAX source digest differs")
            longest_max_conseq(consensus)
        except FileNotFoundError:
            return {"status": "missing_bound_source"}
        except ValueError as exc:
            if str(exc) == "no final MAX consensus available for exact coverage":
                return {"status": "no_final_MAX"}
            return {"status": "unverified_bound_source"}
        except (OSError, KeyError, TableError):
            return {"status": "unverified_bound_source"}
        return {"status": "missing_sidecar"}
    try:
        return verify_sidecar(record, witness, path)
    except FileNotFoundError:
        return {"status": "missing_bound_source"}
    except (ValueError, KeyError, OSError, TableError):
        return {"status": "unverified_sidecar"}


def compare(left, right, track):
    if left["status"] != "verified" or right["status"] != "verified":
        return None
    a, b = left["tracks"][track], right["tracks"][track]
    diff = {key: a[key] - b[key] for key in a}
    # Explicit diagnostics, not a mandatory acceptance gate. A short sequence
    # with a smaller uncovered fraction but fewer supported bases is a tradeoff.
    if (diff["supported_bases"] >= 0 and diff["zero_count"] <= 0
            and diff["zero_fraction"] <= 0):
        direction = "tie" if all(diff[k] == 0 for k in
                                 ("supported_bases", "zero_count", "zero_fraction")) else "better"
    elif (diff["supported_bases"] <= 0 and diff["zero_count"] >= 0
          and diff["zero_fraction"] >= 0):
        direction = "worse"
    else:
        direction = "tradeoff"
    return {"difference": diff, "breadth_pareto": direction,
            "alignment_difference": left["score"] - right["score"]}


def collect(root, sidecars, witness_path):
    paths = {tool: root / tool / "results.jsonl" for tool in TOOLS}
    records = {tool: load_records(path) for tool, path in paths.items()}
    witness = json.loads(witness_path.read_text())["samples"]
    samples = list(records["ivanka"])
    if (len(samples) != 198 or set(samples) != set(witness)
            or any(set(rows) - set(samples) for rows in records.values())):
        raise ValueError("original physical roster differs")
    rows = []
    for i, sample in enumerate(samples, 1):
        observations = {tool: observation(records[tool].get(sample),
                                          witness[sample], sidecars, tool)
                        for tool in TOOLS}
        comparisons = {tool: {track: compare(observations["ivanka"], observations[tool], track)
                              for track in TRACKS} for tool in TOOLS[1:]}
        rows.append({"alias": f"R{i:03d}", "observations": observations,
                     "comparisons": comparisons})
    return {"schema": "ivanka.p2.physical-pareto.v1", "diagnostic_only": True,
            "sources": {"witness_sha256": sha(witness_path),
                        "method": METHOD, "overlap_size": 70, "module_sha256": MODULE_SHA,
                        "module_commit": MODULE_COMMIT,
                        "results_sha256": {tool: sha(path) for tool, path in paths.items()}},
            "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--sidecars", required=True, type=Path)
    parser.add_argument("--witness", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = collect(args.root, args.sidecars, args.witness)
    with args.out.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
