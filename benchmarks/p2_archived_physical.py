"""Compare a completed frozen-Rust-only physical archive to original rivals.

Recompute only changed final MAX sequences, reusing verified original
sidecars for identical consensus bytes and read pairs. No assembler runs,
no modification of archived evidence, no qualification claims.
"""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path

from p2_physical_pareto import (MODULE_COMMIT, MODULE_SHA, TRACKS, collect,
                                compare, load_records, metrics, read_fingerprint, sha)
from produce_exact_coverage import longest_max_conseq


def read(path):
    return json.loads(path.read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bound_archive(folder, entry, original, witness, plan, checkpoint):
    """Bind candidate to its original source/checkpoint, inputs and final."""
    e = read(folder / "prospective-execution.json")
    h = read(folder / "posthoc_score.json")
    key = hashlib.sha256(original["sample"].encode()).hexdigest()
    hashes = [item["sha256"] for item in witness]
    require(entry["sample_sha256"] == e["sample_sha256"] == h["case_sha256"] == key,
            "archive sample identity differs")
    require(e["schema"] == "ivanka.p0.frozen-rust-only-container-prospective.v1"
            and h["schema"] == "ivanka.p0.source-frozen-rust-only-posthoc.v1"
            and e["candidate_rust_commit"] == plan["candidate_rust_commit"]
            and e["candidate_image_id"] == h["candidate_image_sha256"] == plan["candidate_image_id"]
            and e["source_frozen_manifest_sha256"] == plan["frozen_manifest_sha256"]
            and e["source_only_rebenchmark"] is True
            and e["original_rival_arm_recomputed"] is False
            and h["scientific_output_used_only_after_assembly"] is True,
            "archive source or pipeline identity differs")
    require(e["status"] == "success" and e["exit_code"] == 0,
            "archive did not succeed")
    require(e["input_sha256"] == entry["input_witness_sha256"] == hashes
            and original["input_sha256"] == read_fingerprint(witness),
            "archive read binding differs")
    require(sha(checkpoint) == e["original_checkpoint_sha256"]
            == entry["original_checkpoint_sha256"]
            == h["original_rivals"]["ivanka"]["checkpoint_sha256"]
            and read(checkpoint) == original,
            "archive original checkpoint differs")
    require(h["candidate_execution_receipt_sha256"] == sha(folder / "prospective-execution.json"),
            "archive execution receipt differs")
    final = folder / "conseq.csv"
    require(sha(final) == e["final_conseq_sha256"] == h["candidate_conseq_sha256"],
            "archive final consensus differs")
    return {"image": e["candidate_image_id"], "source_commit": e["candidate_rust_commit"],
            "conseq_sha256": e["final_conseq_sha256"], "score": h["candidate_score"],
            "receipt_sha256": h["candidate_execution_receipt_sha256"],
            "read_fingerprint": read_fingerprint(witness)}


def exact_tracks(final, paths, calculate):
    """Compute both tracks with the actual pinned exact-coverage function."""
    _, sequence = longest_max_conseq(final)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("ref", "sequence"))
    writer.writerow(("longest_MAX", sequence))
    stream.seek(0)
    full, inner, returned = calculate(*paths, stream, overlap_size=70)
    require(returned == {"longest_MAX": sequence}, "selected MAX differs")
    a, b = full["longest_MAX"], inner["longest_MAX"]
    require(len(a) == len(b) == len(sequence)
            and all(0 <= i <= f for f, i in zip(a, b)), "invalid exact coverage")
    return {TRACKS[0]: metrics(a), TRACKS[1]: metrics(b)}


def candidate_observation(folder, entry, original, witness, plan, checkpoint,
                          spec, previous, calculate):
    result = bound_archive(folder, entry, original, witness, plan, checkpoint)
    final = folder / "conseq.csv"
    if previous.get("status") == "verified" and previous.get("conseq_sha256") == result["conseq_sha256"]:
        # collect() already reverified the original sidecar and input binding.
        return result | {"status": "verified", "method": "identical-verified-final-and-inputs",
                         "tracks": previous["tracks"], "reused_sidecar_sha256": previous["sidecar_sha256"]}
    try:
        longest_max_conseq(final)
    except ValueError as exc:
        if str(exc) != "no final MAX consensus available for exact coverage":
            raise
        return result | {"status": "no_final_MAX", "method": "no-final-MAX", "tracks": None}
    paths = [Path(spec["reads_dir"]) / spec[k] for k in ("r1", "r2")]
    require(list(map(sha, paths)) == [spec["r1_sha256"], spec["r2_sha256"]]
            == [item["sha256"] for item in witness], "source FASTQ differs")
    return result | {"status": "verified", "method": "recomputed",
                     "tracks": exact_tracks(final, paths, calculate)}


def collect_archive(root, sidecars, witness_path, archive, spec_path, frozen_manifest,
                    commit, image, calculate):
    report = collect(root, sidecars, witness_path)
    original = load_records(root / "ivanka/results.jsonl")
    witness = read(witness_path)["samples"]
    spec = read(spec_path)["cases"]
    plan_path = archive / "frozen-physical-plan.json"
    plan = read(plan_path)
    require(plan["candidate_rust_commit"] == commit and plan["candidate_image_id"] == image
            and plan["frozen_manifest_sha256"] == sha(frozen_manifest)
            and plan["original_comparator_reruns"] == 0
            and plan["original_terminal_results_overwritten"] is False,
            "archive plan differs")
    entries = {r["sample_sha256"]: r for r in plan["cases"]}
    require(len(entries) == len(plan["cases"]) == len(original) == len(spec) == 198,
            "archive roster differs")
    for sample, row in zip(original, report["rows"], strict=True):
        key = hashlib.sha256(sample.encode()).hexdigest()
        previous = row["observations"]["ivanka"]
        candidate = candidate_observation(
            archive / "physical-cases" / key, entries[key], original[sample],
            witness[sample], plan, root / "ivanka/checkpoints" / (key + ".json"),
            spec["physical-canary-" + row["alias"]], previous, calculate)
        row["candidate"] = candidate
        row["candidate_comparisons"] = {
            tool: {track: compare(candidate, peer, track) for track in TRACKS}
            for tool, peer in row["observations"].items()}
    report["schema"] = "ivanka.p2.archived-physical-pareto.v1"
    report["candidate_source"] = {"commit": commit, "image": image,
                                  "plan_sha256": sha(plan_path),
                                  "frozen_manifest_sha256": sha(frozen_manifest),
                                  "physical_spec_sha256": sha(spec_path)}
    return report


def load_exact_module(path):
    require(sha(path) == MODULE_SHA, "exact coverage module digest differs")
    spec = importlib.util.spec_from_file_location("p2_pinned_exact_coverage", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.calculate_exact_coverage


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "sidecars", "witness", "archive", "spec", "frozen-manifest",
                 "exact-module", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--image", required=True)
    args = p.parse_args()
    calculate = load_exact_module(args.exact_module)
    report = collect_archive(args.root, args.sidecars, args.witness, args.archive,
                             args.spec, args.frozen_manifest, args.commit, args.image, calculate)
    report["sources"]["module_commit"] = MODULE_COMMIT
    with args.out.open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
