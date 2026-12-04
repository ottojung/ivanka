"""Opt-in attachment of independently recomputed read metrics to PX evidence.

No launch scheduling or qualification rules are changed. The public proof
contains only receipt-bound hashes, stage-level aggregates and fixed policy.
"""
from dataclasses import asdict
import hashlib
import json
import math
import re

from benchmarks.read_metrics_oracle import Config
from . import metric_catalog_read as catalog
from . import read_metrics_sidecar as sidecar
from . import read_metrics_policy as policy

KEY = "read_metrics_evidence"
SHA = re.compile(r"[0-9a-f]{64}")
METRICS = frozenset(catalog.catalog())


def digest(report):
    return hashlib.sha256(json.dumps(
        report, sort_keys=True, separators=(",",":"), allow_nan=False
    ).encode()).hexdigest()


def _identity(case, tool, source):
    return (source["tool"] == tool and source["cohort"] == case.get("cohort")
            and source["alias"] == case.get("canonical_alias")
            and source["image_sha256"] == case.get("image_sha256")
            and source["reads"] == case.get("input_sha256")
            and source["covered_sha256"] == case.get("output_sha256")
            and case.get("outcome") == "success")


def validate(case, tool):
    """Verify public schema, policy, identity, stage evidence and values."""
    diag = case.get("diagnostics", {})
    values = {k:v for k,v in diag.items() if k in METRICS}
    proof = case.get(KEY)
    if proof is None:
        if values:
            raise ValueError("read metrics lack their independently verified proof")
        return
    if (set(proof) != {"schema","sidecar_sha256","source","config",
                       "implementation","sampling","stages","terminal_seal_sha256"}
            or proof["schema"] != sidecar.SCHEMA
            or proof["config"] != asdict(Config())
            or not SHA.fullmatch(proof["sidecar_sha256"])
            or not _identity(case,tool,proof["source"])
            or set(proof["source"]) != {"tool","cohort","alias","image_sha256",
                                       "reads","covered_sha256","receipt_file_sha256"}
            or not SHA.fullmatch(proof["source"]["receipt_file_sha256"])
            or set(proof["implementation"]) != set(sidecar.code_identity())
            or not all(SHA.fullmatch(v) for v in proof["implementation"].values())
            or (proof["terminal_seal_sha256"] is not None and
                not SHA.fullmatch(proof["terminal_seal_sha256"]))
            or set(proof["stages"]) != set(sidecar.STAGES)):
        raise ValueError("read metric proof does not match public case/policy")
    policy.require_implementation(proof["implementation"], proof["config"])
    sample = proof["sampling"]
    n = sample.get("sampled_pairs")
    total = sample.get("original_pair_count")
    if (set(sample) != {"method","sampled_pairs","original_pair_count"}
            or sample["method"] != "bottom-k" or type(n) is not int
            or type(total) is not int or total < 0
            or n != min(total,Config().max_pairs)):
        raise ValueError("invalid original pair sample")
    checked = {}
    for stage, record in proof["stages"].items():
        if set(record) != {"status","source_sha256","counts","values"}:
            raise ValueError("invalid read metric stage")
        pins, measured, counts = record["source_sha256"], record["values"], record["counts"]
        if record["status"] == "unavailable":
            if pins or measured or counts:
                raise ValueError("unavailable read metric stage carries evidence")
            continue
        if (record["status"] != "measured" or not pins
                or not all(SHA.fullmatch(v) for v in pins.values())
                or set(measured) != set(sidecar.PUBLIC_VALUES)):
            raise ValueError("invalid measured read metric stage")
        if stage != "covered" and not proof["terminal_seal_sha256"]:
            raise ValueError("read metric stage lacks execution seal")
        if stage == "covered" and pins != {
                "conseq.csv":case["output_sha256"]}:
            raise ValueError("covered stage differs from attested result")
        if stage == "uncovered" and set(pins) != {"conseq_all.csv"}:
            raise ValueError("invalid uncovered stage evidence")
        if stage == "native" and any(not re.fullmatch(
                r"assembly_[A-Za-z0-9_.-]+/contigs\.fasta", k) for k in pins):
            raise ValueError("invalid native stage evidence")
        policy.validate_counts(counts, measured, n)
        for key,val in measured.items():
            if val is None:
                continue
            if (type(val) not in (float,int) or not math.isfinite(val) or val < 0
                    or (key in ("read_kmer_recall","read_kmer_precision",
                                "paired_read_consistency") and val > 1)):
                raise ValueError("invalid read metric number")
            checked[stage+"_"+key] = val
    if proof["stages"]["covered"]["status"] != "measured" or values != checked:
        raise ValueError("read metric values differ from proof")


def attach(case, tool, report, root, identifier, reads1, reads2):
    """Recompute the full sidecar and append only the five stage metrics."""
    sidecar.verify(report,root,identifier,reads1,reads2,Config())
    if (not _identity(case,tool,report["source"])
            or case.get("source_commit") != report["source_commit"]
            or case.get("adapter_commit") != report["adapter_commit"]):
        raise ValueError("read metrics belong to a different execution")
    proof = {key:report[key] for key in (
        "schema","source","config","implementation","sampling","terminal_seal_sha256")}
    proof["sidecar_sha256"] = digest(report)
    proof["stages"] = {
        stage:{"status":r["status"],"source_sha256":r["source_sha256"],
               "counts":{k:r["report"]["counts"][k] for k in policy.COUNT_KEYS}
                        if r["status"] == "measured" else {},
               "values":{k:r["report"]["values"][k] for k in sidecar.PUBLIC_VALUES}
                        if r["status"] == "measured" else {}}
        for stage,r in report["stages"].items()}
    values = {k:v for k,v in sidecar.public_values(report).items() if v is not None}
    if KEY in case:
        validate(case,tool)
        if case[KEY] != proof:
            raise ValueError("previously measured read metric evidence is immutable")
        return False
    if METRICS & case.get("diagnostics",{}).keys():
        raise ValueError("unbound read metric values already present")
    candidate = {**case,KEY:proof,"diagnostics":{**case.get("diagnostics",{}),**values}}
    validate(candidate,tool)
    case.update(candidate)
    return True
