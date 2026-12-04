"""Read-only receipt-bound read metrics for a single completed PX arm.

This explicit post-hoc command never changes the benchmark, receipt index,
or website. A missing/unsealed stage is unavailable, not an empty assembly.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from benchmarks import read_metrics_oracle as oracle
from benchmarks import snv_q15_fastq, uncovered_consensus
from benchmarks.retained_artifacts import verify_native_artifacts
from . import px_cohort_scheduler as sched
from .uncovered_extended import seal_digest, source_binding

SCHEMA = "ivanka.read-metrics-sidecar.v1"
STAGES = ("native", "covered", "uncovered")
PUBLIC_VALUES = (
    "seeded_mean_pair_nll_upper_bound",
    "read_kmer_recall",
    "read_kmer_precision",
    "read_supported_continuity_nt",
    "paired_read_consistency",
)


def sha(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("symlinked evidence source")
    return sched.sha256_file(path)


def code_identity():
    modules = (oracle, snv_q15_fastq, uncovered_consensus)
    return {m.__name__: sha(m.__file__) for m in modules} | {
        "sidecar": sha(__file__),
    }


def source_stages(folder, source, cfg):
    """Yield (status, digests, sequences) with execution-bound stage identity."""
    if folder.is_symlink() or (folder / "scratch").is_symlink():
        raise ValueError("symlinked assembly directory")
    stages = {s: ("unavailable", {}, []) for s in STAGES}
    covered = uncovered_consensus.read_final(folder, uncovered=False)
    if covered["sha256"] != source["covered_sha256"]:
        raise ValueError("covered output digest differs from receipt")
    stages["covered"] = ("measured", {"conseq.csv": covered["sha256"]},
                         covered["sequences"])
    pin = seal_digest(folder, source)
    if pin:
        try:
            uncovered = uncovered_consensus.read_final(folder, uncovered=True)
        except FileNotFoundError:
            pass
        else:
            if uncovered["sha256"] != pin:
                raise ValueError("uncovered output digest differs from seal")
            stages["uncovered"] = ("measured", {"conseq_all.csv": pin},
                                   uncovered["sequences"])
    seal_path = folder / "terminal_evidence.json"
    if seal_path.is_file():
        seal = json.loads(seal_path.read_bytes())
        if (seal["source_hashes"]["receipt"] == source["receipt_file_sha256"]
                and verify_native_artifacts(folder, seal, include_scratch=True)
                is not None):
            pins = {k: v for k, v in seal["native_outputs"].items()
                    if k.endswith("/contigs.fasta")}
            if pins:
                seqs = []
                for name, digest in sorted(pins.items()):
                    p = folder / name
                    if not p.is_file():
                        p = folder / "scratch" / name
                    if sha(p) != digest:
                        raise ValueError("native output digest differs from seal")
                    seqs.extend(oracle.bounded_fasta(p, cfg.max_assembly_bases))
                    if sum(map(len, seqs)) > cfg.max_assembly_bases:
                        raise ValueError("native assembly budget exceeded")
                stages["native"] = ("measured", pins, seqs)
    return stages


def collect(root, identifier, reads1, reads2, cfg=oracle.Config()):
    root = Path(root)
    arm = sched.arm_from_receipt(root, identifier)
    if arm is None or sched.receipt_id(arm) != identifier:
        raise ValueError("unknown receipt identity")
    receipt = sched.verify_receipt(root, arm)
    if not receipt or receipt["outcome"] != "success":
        raise ValueError("only successful verified terminal arms are eligible")
    receipt_path = sched.receipt_path(root, arm)
    inputs = {"R1": sha(reads1), "R2": sha(reads2)}
    if inputs != receipt["input_sha256"]:
        raise ValueError("original mate hashes differ from receipt")
    alias = arm["alias"].removeprefix("PX-")
    cohort = "real" if arm["cohort"] == "physical" else arm["cohort"]
    source = source_binding(cohort, alias, arm["tool_id"], arm["image_sha256"],
                            inputs, receipt["output_sha256"], sha(receipt_path))
    # No caller-provided assembly path: stages derive from this receipt.
    folder = root / "outputs" / (arm["tool_id"] + "-" + arm["alias"])
    implementation = code_identity()
    seal_path = folder / "terminal_evidence.json"
    seal_pin = sha(seal_path) if seal_path.is_file() else None
    stages = source_stages(folder, source, cfg)
    pairs, total = oracle.original_pair_sample(reads1, reads2, cfg.max_pairs)
    output = {}
    for stage, (status, pins, seqs) in stages.items():
        report = oracle.evaluate(seqs, pairs, cfg) if status == "measured" else None
        output[stage] = {"status": status, "source_sha256": pins, "report": report}
    # Close read/compute races by rereading all exact source identities.
    if (inputs != {"R1": sha(reads1), "R2": sha(reads2)}
            or sha(receipt_path) != source["receipt_file_sha256"]
            or sched.verify_receipt(root, arm) != receipt
            or stages != source_stages(folder, source, cfg)
            or seal_pin != (sha(seal_path) if seal_path.is_file() else None)
            or implementation != code_identity()):
        raise ValueError("read metric sources changed during evaluation")
    return {"schema": SCHEMA, "source": source,
            "source_commit": arm["source_commit"], "adapter_commit": arm["adapter_commit"],
            "implementation": implementation, "config": asdict(cfg),
            "terminal_seal_sha256": seal_pin,
            "sampling": {"method": "bottom-k", "original_pair_count": total,
                         "sampled_pairs": len(pairs)},
            "stages": output}


def public_values(report):
    """Flatten aggregate values, preserving stage and missingness.

    This is not an attestation check: callers must verify the whole report
    against its pinned source and common configuration before publishing.
    """
    if report["schema"] != SCHEMA or set(report["stages"]) != set(STAGES):
        raise ValueError("invalid read metrics schema")
    return {stage + "_" + key: (record["report"]["values"][key]
                               if record["status"] == "measured" else None)
            for stage, record in report["stages"].items()
            for key in PUBLIC_VALUES}


def verify(report, root, identifier, reads1, reads2, cfg=oracle.Config()):
    """Independent recomputation of a proposed sidecar, not just schema checks."""
    fresh = collect(root, identifier, reads1, reads2, cfg)
    if json.dumps(fresh, sort_keys=True, allow_nan=False) != json.dumps(
            report, sort_keys=True, allow_nan=False):
        raise ValueError("read metrics sidecar differs from independent measurement")
    return public_values(fresh)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-id", required=True)
    parser.add_argument("--reads1", type=Path, required=True)
    parser.add_argument("--reads2", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-pairs", type=int, default=oracle.Config().max_pairs)
    args = parser.parse_args()
    cfg = oracle.Config(max_pairs=args.max_pairs)
    # Results are kept in a separate caller-chosen evidence directory.
    if args.out.resolve().is_relative_to(args.root.resolve()):
        raise ValueError("sidecar must be outside the live PX root")
    report = collect(args.root, args.receipt_id, args.reads1, args.reads2, cfg)
    with args.out.open("x") as stream:
        json.dump(report, stream, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
