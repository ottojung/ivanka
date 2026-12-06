"""Separate current-score readback; preserve the legacy controller receipt."""
import hashlib
import json
from pathlib import Path

from benchmarks import raw_multitruth_alignment as raw
from benchmarks.assembler_bench.raw_publication import derive
from benchmarks.compressed_tables import TableError
from benchmarks.expanded.score import reference_truths
from benchmarks.weighted_alignment import WEIGHT_TOOLS, covered_arm, valid_alignment
from benchmarks.uncovered_consensus import COVERED_SYNTHETIC_ORIGIN
from .gate_metrics import successful
from .p1_raw_readback import PINS, project_rows

SCHEMA = "ivanka.p1.development-hybrid-readback.v1"


def project(legacy, case, folder, manifest_sha, input_sha, image, result, frozen_row):
    """Derive only after the immutable overlay and exact frozen inputs verify."""
    case = Path(case)
    payload = (case/"manifest.json").read_bytes()
    if hashlib.sha256(payload).hexdigest() != manifest_sha:
        raise ValueError("hybrid manifest differs")
    manifest = json.loads(payload)
    truth = case/manifest["hidden_truth_file"]
    truth_sha = manifest["sha256"][manifest["hidden_truth_file"]]
    if hashlib.sha256(truth.read_bytes()).hexdigest() != truth_sha:
        raise ValueError("hybrid truth digest differs")
    truths = reference_truths(manifest, truth)
    if hashlib.sha256(truth.read_bytes()).hexdigest() != truth_sha:
        raise ValueError("hybrid truth changed during read")
    multi = manifest["family"] in raw.FAMILIES
    if len(truths) != (2 if multi else 1):
        raise ValueError("hybrid truth roster differs")
    covered = result["uncovered_alignment"]["covered"]
    if covered["score_origin"] != COVERED_SYNTHETIC_ORIGIN or (
            valid_alignment(covered["score"]) != legacy["score"]):
        raise ValueError("historical covered score differs")
    doc = {"schema": SCHEMA, "qualification_claim": False,
           "case": legacy["case"], "source_commit": legacy["source_commit"],
           "artifact_sha256": legacy["artifact_sha256"],
           "plan_sha256": legacy["plan_sha256"],
           "diagnostic_sha256": legacy["diagnostic_sha256"],
           "input_sha256": input_sha, "manifest_sha256": manifest_sha,
           "truth_sha256": truth_sha,
           "covered_sha256": covered["output_sha256"],
           "historical_max_score": legacy["score"], "execution_status": "success",
           "score_origin": raw.REVISION if multi else covered["score_origin"],
           "score": covered["score"] if not multi else None,
           "status": "success" if not multi else "alignment_unavailable"}
    if multi:
        try:
            proof = derive(folder, case, manifest, covered=doc["covered_sha256"],
                           diagnostic_sha256=doc["diagnostic_sha256"], prefix_image=image,
                           checkpoint_pins=result["output_sha256"])
            if proof["revision"] != raw.REVISION:
                raise ValueError("hybrid raw revision differs")
            doc.update(score=proof["score"], raw_alignment=proof, status="success")
        except (OSError, ValueError, KeyError, TypeError, TableError) as exc:
            doc["alignment_unavailable"] = str(exc)[:200]
    rivals = {}
    if frozen_row is not None:
        if frozen_row["input_sha256"] != input_sha or frozen_row["family"] != manifest["family"]:
            raise ValueError("frozen hybrid comparator input differs")
        doc["frozen_results_sha256"] = PINS["phase-synthetic464/results.jsonl"]
        row = {**frozen_row, "results": {k:v for k,v in frozen_row["results"].items()
                                       if k in WEIGHT_TOOLS}}
        if multi:
            row = project_rows([row])[0]
        for name, arm in row["results"].items():
            arm = covered_arm(arm, "synthetic")
            rivals[name] = {"status": arm["status"],
                            "score": arm["score"] if successful(arm) else None,
                            "score_origin": arm.get("score_origin"),
                            "image_sha256": arm.get("sha256")}
            if "raw_alignment" in arm:
                rivals[name]["raw_alignment"] = arm["raw_alignment"]
            if "alignment_unavailable" in arm:
                rivals[name]["alignment_unavailable"] = arm["alignment_unavailable"]
    best = max((r["score"] for r in rivals.values() if r["score"] is not None), default=None)
    doc.update(rivals=rivals, best_frozen_rival=best,
               ratio_to_best_rival=doc["score"]/best if doc["score"] is not None and best else None,
               comparator_scope="original_frozen_rivals" if frozen_row is not None else
                   "no_exact_calibration_comparators")
    return doc
