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
from . import px_cohort_scheduler as sched
from .uncovered_extended import seal_digest, source_binding

SCHEMA = "ivanka.read-metrics-final-consensus-sidecar.v2"
STAGES = ("covered", "uncovered")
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


class SiblingRegistry:
    """Explicitly pinned independent readback for historical unsealed tables."""
    def __init__(self, path, expected):
        from . import uncovered_extended as extended
        import hashlib
        self.path = Path(path)
        raw = self.path.read_bytes()
        if self.path.is_symlink() or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("retained sibling registry digest differs")
        doc = json.loads(raw)
        if (doc["schema"] != extended.SCHEMA or doc["method"] != extended.METHOD
                or doc["low_coverage_method"] != extended.LOW_COVERAGE_METHOD):
            raise ValueError("retained sibling registry method differs")
        self.digest = expected
        self.entries = doc["entries"]

    def pin(self, source):
        from .uncovered_extended import token
        entry = self.entries.get(token(source["cohort"],source["alias"],source["tool"]))
        if entry is None:
            return None
        if (entry["source"] != source
                or entry["archive_provenance"] != "retained_sibling_snapshot"
                or entry["rescore"]["covered"]["output_sha256"] != source["covered_sha256"]):
            raise ValueError("retained sibling source differs")
        return entry["rescore"]["uncovered"]["output_sha256"]

    def check(self):
        if sha(self.path) != self.digest:
            raise ValueError("retained sibling registry changed")


def source_stages(folder, source, cfg, sibling=None):
    """Yield (status, digests, sequences) with execution-bound stage identity."""
    if folder.is_symlink() or (folder / "scratch").is_symlink():
        raise ValueError("symlinked assembly directory")
    stages = {s: ("unavailable", {}, [], "no_verified_retained_stage") for s in STAGES}
    covered = uncovered_consensus.read_final(folder, uncovered=False)
    if covered["sha256"] != source["covered_sha256"]:
        raise ValueError("covered output digest differs from receipt")
    stages["covered"] = ("measured", {"conseq.csv": covered["sha256"]},
                         covered["sequences"], "execution_pinned")
    pin = seal_digest(folder, source)
    provenance = "execution_pinned"
    if pin is None and sibling is not None:
        pin = sibling.pin(source)
        provenance = "retained_sibling_snapshot"
    if pin:
        try:
            uncovered = uncovered_consensus.read_final(folder, uncovered=True)
        except FileNotFoundError:
            pass
        else:
            if uncovered["sha256"] != pin:
                raise ValueError("uncovered output digest differs from seal")
            stages["uncovered"] = ("measured", {"conseq_all.csv": pin},
                                   uncovered["sequences"], provenance)
    return stages


def bind(root, identifier, inputs, cfg, sibling=None):
    arm = sched.arm_from_receipt(root, identifier)
    if arm is None or sched.receipt_id(arm) != identifier:
        raise ValueError("unknown receipt identity")
    receipt = sched.verify_receipt(root, arm)
    if not receipt or receipt["outcome"] != "success":
        raise ValueError("only successful verified terminal arms are eligible")
    if inputs != receipt["input_sha256"]:
        raise ValueError("original mate hashes differ from receipt")
    receipt_path = sched.receipt_path(root, arm)
    alias = arm["alias"].removeprefix("PX-")
    cohort = "real" if arm["cohort"] == "physical" else arm["cohort"]
    source = source_binding(cohort,alias,arm["tool_id"],arm["image_sha256"],
                            inputs,receipt["output_sha256"],sha(receipt_path))
    folder = root/"outputs"/(arm["tool_id"]+"-"+arm["alias"])
    seal = folder/"terminal_evidence.json"
    seal_pin = sha(seal) if seal.is_file() else None
    stages = source_stages(folder,source,cfg,sibling)
    return arm,receipt,source,seal_pin,stages


def collect_many(root, identifiers, reads1, reads2, cfg=oracle.Config(), sibling=None):
    """One sample per original case; rebind every receipt and consensus."""
    root = Path(root)
    identifiers = tuple(identifiers)
    if not identifiers or len(set(identifiers)) != len(identifiers) or len(identifiers)>10:
        raise ValueError("invalid grouped PX roster")
    inputs = {"R1":sha(reads1),"R2":sha(reads2)}
    implementation = code_identity()
    bindings = {name:bind(root,name,inputs,cfg,sibling) for name in identifiers}
    cases = {(b[2]["cohort"],b[2]["alias"]) for b in bindings.values()}
    if len(cases)!=1:
        raise ValueError("PX grouped arms must share one original case")
    pairs,total = oracle.original_pair_sample(reads1,reads2,cfg.max_pairs)
    reports = {}
    for name,(arm,receipt,source,seal_pin,stages) in bindings.items():
        output = {}
        for stage,(status,pins,seqs,provenance) in stages.items():
            output[stage] = {"status":status,"source_sha256":pins,"provenance":provenance,
                "report":oracle.evaluate(seqs,pairs,cfg) if status=="measured" else None}
        reports[name] = {"schema":SCHEMA,"source":source,
            "source_commit":arm["source_commit"],"adapter_commit":arm["adapter_commit"],
            "implementation":implementation,"config":asdict(cfg),
            "terminal_seal_sha256":seal_pin,
            "sibling_registry_sha256":sibling.digest if output["uncovered"]["provenance"]=="retained_sibling_snapshot" else None,
            "sampling":{"method":"bottom-k","original_pair_count":total,"sampled_pairs":len(pairs)},
            "stages":output}
    if (inputs != {"R1":sha(reads1),"R2":sha(reads2)}
            or implementation != code_identity()
            or any(bind(root,name,inputs,cfg,sibling)!=bound for name,bound in bindings.items())):
        raise ValueError("read metric sources changed during evaluation")
    if sibling is not None:
        sibling.check()
    return reports


def collect(root, identifier, reads1, reads2, cfg=oracle.Config(), sibling=None):
    return collect_many(root,(identifier,),reads1,reads2,cfg,sibling)[identifier]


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


def verify(report, root, identifier, reads1, reads2, cfg=oracle.Config(), sibling=None):
    """Independent recomputation of a proposed sidecar, not just schema checks."""
    fresh = collect(root, identifier, reads1, reads2, cfg, sibling)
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
