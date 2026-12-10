"""Compare sealed native, optional unstitched, and final consensus on original reads.

This is an inspection report, not a work-evidence metric source, publication
proof or qualification. Only a retained, pinned native FASTA is eligible;
historical CSV proxies and unpinned sibling FASTAs cannot replace it.
"""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from benchmarks import (
    raw_multitruth_alignment, read_metrics_continuity,
    read_metrics_exact_budget, read_metrics_kmer_support, uncovered_consensus,
)
from benchmarks.assembler_bench import (
    branch_data, continuity_support, exact_likelihood, kmer_support,
    version_publication as vp,
)
from benchmarks.read_metrics_oracle import Config, original_pair_sample
from benchmarks.work_candidate_synthetic_diagnostics import bind
from benchmarks.work_evidence import integrated_versions, require

SCHEMA = "ivanka.work-candidate-stage-diagnostics.v1"


def native_source(binding):
    folder = Path(binding["batch"]) / binding["case_id"]
    seal_bytes = (folder / "terminal_evidence.json").read_bytes()
    require(vp.digest(seal_bytes) == binding["seal_sha256"], "terminal seal differs")
    seal = json.loads(seal_bytes)
    pins = dict(seal.get("native_outputs", {}))
    raw_pin = seal["metrics"]["outputs"].get(raw_multitruth_alignment.RAW_NAME, {})
    if raw_pin.get("sha256"):
        pins[raw_multitruth_alignment.RAW_NAME] = raw_pin["sha256"]
    sequences, evidence = raw_multitruth_alignment.raw_source(folder, pins=pins)
    require(all(name.endswith(".fasta") for name in evidence)
            and any(item["provenance"] == "pinned" for item in evidence.values()),
            "no retained pinned native FASTA")
    return sequences, evidence


UNSTITCHED_NAME = "unstitched_conseq_all.csv"


def unstitched_source(binding):
    folder = Path(binding["batch"]) / binding["case_id"]
    seal_bytes = (folder / "terminal_evidence.json").read_bytes()
    require(vp.digest(seal_bytes) == binding["seal_sha256"], "terminal seal differs")
    pin = json.loads(seal_bytes)["metrics"]["outputs"].get(UNSTITCHED_NAME, {})
    require(bool(pin.get("sha256")), "no pinned unstitched consensus")
    raw = (folder / UNSTITCHED_NAME).read_bytes()
    require(vp.digest(raw) == pin["sha256"], "unstitched consensus digest differs")
    sequences = [seq for _, seq in uncovered_consensus.whole_seed_rows(
        raw, uncovered=True).values()]
    return sequences, {"sha256": pin["sha256"], "name": UNSTITCHED_NAME}


def stage_metrics(sequences, pairs, cfg):
    kmer = read_metrics_kmer_support.evaluate(sequences, pairs, cfg)
    continuity = read_metrics_continuity.evaluate(sequences, pairs, cfg)
    read_metrics_kmer_support.validate(kmer)
    read_metrics_continuity.validate(continuity)
    likelihood, = read_metrics_exact_budget.evaluate_many(
        [sequences], pairs, cfg, budgets=[exact_likelihood.CELL_BUDGET])
    require(kmer["counts"]["pairs"] == continuity["counts"]["pairs"]
            == likelihood["pairs"] == len(pairs), "stage sample differs")
    return {"contig_lengths": sorted(map(len, sequences)),
            "kmer": kmer, "continuity": continuity, "likelihood": likelihood}


def calculate(batch, version, *, include_unstitched=False):
    binding, reads, final, _ = bind(batch, version)
    native, sources = native_source(binding)
    uncovered = [seq for _, seq in uncovered_consensus.whole_seed_rows(
        final, uncovered=True).values()]
    cfg = Config()
    stages = {"native": native, "uncovered": uncovered}
    intermediate = None
    if include_unstitched:
        sequences, intermediate = unstitched_source(binding)
        stages["unstitched_uncovered"] = sequences
    for stage in stages.values():
        require(sum(map(len, stage)) <= cfg.max_assembly_bases,
                "stage assembly base budget exceeded")
    kmer_support.verify_implementation()
    continuity_support.verify_implementation()
    exact_likelihood.verify_implementation()
    pairs, total = original_pair_sample(*reads, cfg.max_pairs)
    measured = {}
    by_sequence = {}
    for name, sequences in stages.items():
        key = tuple(sorted(sequences))
        if key not in by_sequence:
            by_sequence[key] = stage_metrics(sequences, pairs, cfg)
        measured[name] = by_sequence[key]
    equal = sorted(native) == sorted(uncovered)
    require(bind(batch, version)[0] == binding
            and native_source(binding) == (native, sources),
            "source changed during calculation")
    if include_unstitched:
        require(unstitched_source(binding) == (stages["unstitched_uncovered"], intermediate),
                "unstitched source changed during calculation")
    report = {"schema": SCHEMA, "inspection_only": True, "publication_eligible": False,
            "qualification_claim": False, "binding": binding, "native_sources": sources,
            "config": asdict(cfg), "sampling": {"method": "bottom-k",
                "original_pair_count": total, "sampled_pairs": len(pairs)},
            "same_sequence_multiset": equal,
            "stages": measured}
    if include_unstitched:
        report["unstitched_source"] = intermediate
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository", required=True, type=Path)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--batch", required=True, type=Path, nargs="+")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--include-unstitched", action="store_true",
                        help="also inspect the sealed unstitched uncovered consensus")
    args = parser.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(
        args.snapshot_repository, args.snapshot))
    evidence = json.loads(assets["assembler-evidence.json"])
    vp.validate(evidence["image_versions"])
    matches = [v for v in integrated_versions(evidence) if v["identity"] == args.identity]
    require(len(matches) == 1, "candidate must identify one current integrated image")
    args.out.mkdir()
    for batch in args.batch:
        report = calculate(batch, matches[0], include_unstitched=args.include_unstitched)
        report["snapshot"] = args.snapshot
        alias = report["binding"]["sample"]
        with (args.out / (alias + ".json")).open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        print(alias, flush=True)


if __name__ == "__main__":
    main()
