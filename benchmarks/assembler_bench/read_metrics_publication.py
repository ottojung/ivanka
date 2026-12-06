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
from benchmarks import read_metrics_stage_policy as stage_policy
from . import metric_catalog_read as catalog
from . import read_metrics_sidecar as sidecar
from . import read_metrics_policy as policy

KEY = "read_metrics_evidence"
SHA = re.compile(r"[0-9a-f]{64}")
METRICS = frozenset(catalog.catalog())
RETIRED_NATIVE = frozenset(catalog.catalog(legacy=True)) - METRICS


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
    if RETIRED_NATIVE & diag.keys():
        raise ValueError("native assembly read metrics are not benchmark measurements")
    values = {k:v for k,v in diag.items() if k in METRICS}
    proof = case.get(KEY)
    if proof is None:
        if values:
            raise ValueError("read metrics lack their independently verified proof")
        return
    if (set(proof) != {"schema","sidecar_sha256","source","config",
                       "implementation","sampling","stages","terminal_seal_sha256","sibling_registry_sha256"}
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
            or (proof["sibling_registry_sha256"] is not None and
                not SHA.fullmatch(proof["sibling_registry_sha256"]))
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
        if set(record) != {"status","source_sha256","counts","values","provenance"}:
            raise ValueError("invalid read metric stage")
        pins, measured, counts = record["source_sha256"], record["values"], record["counts"]
        if record["status"] == "unavailable":
            if pins or measured or counts or record["provenance"]!="no_verified_retained_stage":
                raise ValueError("unavailable read metric stage carries evidence")
            continue
        if (record["status"] != "measured" or not pins
                or not all(SHA.fullmatch(v) for v in pins.values())
                or set(measured) != set(sidecar.PUBLIC_VALUES)):
            raise ValueError("invalid measured read metric stage")
        if stage == "covered" and record["provenance"]!="execution_pinned":
            raise ValueError("covered metrics require execution provenance")
        if stage == "uncovered":
            if record["provenance"]=="execution_pinned":
                if not proof["terminal_seal_sha256"] or proof["sibling_registry_sha256"] is not None:
                    raise ValueError("uncovered metrics lack execution seal")
            elif record["provenance"]!="retained_sibling_snapshot" or not proof["sibling_registry_sha256"]:
                raise ValueError("uncovered metrics lack verified sibling provenance")
        if stage == "covered" and pins != {
                "conseq.csv":case["output_sha256"]}:
            raise ValueError("covered stage differs from attested result")
        if stage == "uncovered" and set(pins) != {"conseq_all.csv"}:
            raise ValueError("invalid uncovered stage evidence")
        policy.validate_counts(counts, measured, n)
        for key,val in measured.items():
            if val is None:
                continue
            if (type(val) not in (float,int) or not math.isfinite(val) or val < 0
                    or (key in ("read_kmer_recall","read_kmer_precision",
                                "paired_read_consistency") and val > 1)):
                raise ValueError("invalid read metric number")
            checked[stage+"_"+key] = val
    if (proof["sibling_registry_sha256"] is not None and
            proof["stages"]["uncovered"]["provenance"]!="retained_sibling_snapshot"):
        raise ValueError("orphan read metrics sibling registry")
    if proof["stages"]["covered"]["status"] != "measured" or values != checked:
        raise ValueError("read metric values differ from proof")


def make_proof(report):
    proof = {key:report[key] for key in (
        "schema","source","config","implementation","sampling","terminal_seal_sha256",
        "sibling_registry_sha256")}
    proof["sidecar_sha256"] = digest(report)
    proof["stages"] = {
        stage:{"status":r["status"],"source_sha256":r["source_sha256"],
               "provenance":r["provenance"],
               "counts":{k:r["report"]["counts"][k] for k in policy.COUNT_KEYS}
                        if r["status"] == "measured" else {},
               "values":{k:r["report"]["values"][k] for k in sidecar.PUBLIC_VALUES}
                        if r["status"] == "measured" else {}}
        for stage,r in report["stages"].items()}
    return proof


def proof_values(proof):
    """Flatten measured proof stages onto snapshot display diagnostics.

    Delegates to the stage policy so the display mapping, production
    stage set, and fail-closed denominator checks stay pinned in one
    place. Unavailable stages contribute nothing: missing stays absent,
    never zero.
    """
    return stage_policy.proof_snapshot_values(proof["stages"])


def attach_proof(case, tool, proof):
    """Attach only an independently recomputed and source-rebound proof."""
    if KEY in case:
        validate(case,tool)
        if case[KEY] != proof:
            raise ValueError("previously measured read metric evidence is immutable")
        return False
    if (METRICS|RETIRED_NATIVE) & case.get("diagnostics",{}).keys():
        raise ValueError("unbound read metric values already present")
    candidate = {**case,KEY:proof,"diagnostics":{**case.get("diagnostics",{}),**proof_values(proof)}}
    validate(candidate,tool)
    case.update(candidate)
    return True


def attach(case, tool, report, root, identifier, reads1, reads2):
    """Recompute the full sidecar and append only final consensus metrics."""
    sidecar.verify(report,root,identifier,reads1,reads2,Config())
    if (not _identity(case,tool,report["source"])
            or case.get("source_commit") != report["source_commit"]
            or case.get("adapter_commit") != report["adapter_commit"]):
        raise ValueError("read metrics belong to a different execution")
    return attach_proof(case,tool,make_proof(report))


def attach_cached(case,tool,proof,root,identifier,receipt,sibling=None):
    """Rebind cached independently verified measurement to terminal source.

    Ingestion already authenticated the original cohort and receipt. The
    cached proof must bind the same exact hashes, never a different attempt.
    """
    from pathlib import Path
    root=Path(root)
    arm={k:receipt[k] for k in ("tool_id","cohort","alias","input_sha256",
                                "source_commit","adapter_commit","image_sha256")}
    if (sidecar.sched.receipt_id(arm)!=identifier or receipt["outcome"]!="success"
            or case.get("source_commit")!=arm["source_commit"]
            or case.get("adapter_commit")!=arm["adapter_commit"]):
        raise ValueError("cached metric receipt identity differs")
    source=sidecar.source_binding(case["cohort"],case["canonical_alias"],tool,
        receipt["image_sha256"],receipt["input_sha256"],receipt["output_sha256"],
        sidecar.sha(sidecar.sched.receipt_path(root,arm)))
    if (proof["source"]!=source or not _identity(case,tool,source)
            or proof["implementation"]!=sidecar.code_identity()):
        raise ValueError("cached metric source or implementation differs")
    folder=root/"outputs"/(tool+"-"+arm["alias"])
    seal=folder/"terminal_evidence.json"
    seal_pin=sidecar.sha(seal) if seal.is_file() else None
    if proof["terminal_seal_sha256"]!=seal_pin:
        raise ValueError("cached metric seal differs")
    if proof["sibling_registry_sha256"] is not None:
        if sibling is None or sibling.digest!=proof["sibling_registry_sha256"]:
            raise ValueError("cached sibling registry pin differs")
    else:
        sibling=None
    for stage,(status,pins,_,provenance) in sidecar.source_stages(folder,source,Config(),sibling).items():
        record=proof["stages"][stage]
        if (status,pins,provenance)!=(record["status"],record["source_sha256"],record["provenance"]):
            raise ValueError("cached consensus source differs")
    return attach_proof(case,tool,proof)
