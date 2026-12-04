"""Materialize ordinary public case evidence from already validated receipts.

The receipt, controller plan and original read manifest have been bound by
the canonical publication loader. Timing additionally requires the retained
clock bytes and the exact timer source actually mounted by that plan.
"""
from copy import deepcopy
import json
from pathlib import Path

from . import px_ram_semantics as ram, px_timing_semantics as timing
from .public_view import validate_case_evidence, PHYSICAL_SCORE, SYNTHETIC_SCORE
from .remap_diagnostic import TOOL_ID
from .px_posthoc import PHYSICAL_METHOD, SYNTHETIC_METHOD


def timing_proof(receipt, plan, plan_path):
    directory = Path(plan_path).parent
    timer = directory / "timer.json"
    clock = directory / "timing.json"
    if timer.is_symlink() or clock.is_symlink() or not timing.timer_is_pinned(timer):
        return None
    if str(timer) + ":/ivanka-timer.py:ro" not in plan.get("argv", []):
        return None
    try:
        parsed = timing.parse_clock(clock.read_bytes())
    except OSError:
        return None
    if parsed is None:
        return None
    seconds, proof = parsed
    diag = receipt["diagnostics"]
    if (seconds != receipt["seconds"] or diag.get("timing_origin") != timing.ORIGIN
            or diag.get("timing_sha256") != proof[timing.FILE_KEY]):
        return None
    return proof


def _case(receipt, plan, plan_path, manifest, files, diagnostics):
    alias, cohort = receipt["alias"], receipt["cohort"]
    measured = receipt["status"] == "measured"
    origin = PHYSICAL_SCORE if cohort == "real" else SYNTHETIC_SCORE
    inputs = receipt["inputs"]
    result = {
        "canonical_alias": alias, "cohort": cohort,
        "canonical_manifest_sha256": manifest[
            "physical_manifest_sha256" if cohort == "real" else "synthetic_cohort_sha256"],
        "per_case_manifest_sha256": inputs["canonical_manifest_sha256"],
        "paired_input_sha256": inputs["paired_input_sha256"],
        "read_sha256": inputs["read_sha256"],
        "binding_receipts": 3,
        "original_input_manifest_sha256": manifest["manifest_sha256"],
        "plan_file_sha256": files["plan_files"][alias],
        "receipt_sha256": receipt["receipt_sha256"],
        "original_receipt_sha256": files["receipt_files"][alias],
        "source_commit": receipt["source"]["commit"],
        "image_sha256": receipt["image"]["id"],
        "reference_panel_sha256": receipt["reference"]["panel_sha256"],
        "score_origin": origin, "score": receipt["score"],
        "runtime_seconds": receipt["seconds"], "launcher_seconds": None,
        "outcome": "success" if measured else "failure",
    }
    if measured:
        expected_method = PHYSICAL_METHOD if cohort == "real" else SYNTHETIC_METHOD
        if receipt["outputs"]["posthoc_scoring"]["method"] != expected_method:
            raise ValueError("remap score unit disagrees with canonical cohort")
        proof = timing_proof(receipt, plan, plan_path)
        if proof is None:
            return None
        result.update(proof)
        result["output_sha256"] = receipt["outputs"]["conseq_csv_sha256"]
    else:
        result["failure_reason"] = receipt["failure_reason"]
    fields, _ = ram.classify(receipt["resource"].get("peak_rss_bytes"),
                             receipt["resource"])
    # Report diagnostics are the exact sanitized, validated receipt projection.
    # Retain the matching RAM attestation, never a launcher-only observation.
    if diagnostics.get(ram.COMPARABLE_KEY) != fields.get(ram.COMPARABLE_KEY):
        raise ValueError("remap RAM evidence disagrees with the published sample")
    result.update(fields)
    # A subsequent covered/uncovered migration mutates the sample map in
    # place. The immutable receipt projection must not acquire derived fields.
    from .uncovered_publication import DIAGNOSTICS, WEIGHT_DIAGNOSTICS
    result["diagnostics"] = deepcopy({k: v for k, v in diagnostics.items()
                                      if k not in DIAGNOSTICS and k not in WEIGHT_DIAGNOSTICS})
    validate_case_evidence(result, cohort, origin)
    return result


def _observations(report, alias, cohort):
    for run in report["runs"]:
        if run["cohort"] not in (cohort, "combined"):
            continue
        target = alias
        if run["cohort"] == "combined":
            target = ("R-" if cohort == "real" else "S-") + alias
        for sample in run["samples"]:
            if sample["alias"] == target:
                yield sample
                break


def complete_adopted_r001(previous, receipt, files, plan_path):
    """Complete the exact historical base-image R001 receipt projection.

    Its old original_receipt_sha256 field held the declared JSON digest,
    not the hash of the receipt file. Preserve that historical field value
    separately and bind the covered bytes to the adopted original attempt.
    No score, runtime, RAM, image, or original read identity may change.
    """
    from . import read_metrics_core as core
    from . import remap_runner as runner
    logical = "74dd39a2a2724a9f700b7fa7edf81c1233352e2ba3d6b2561327b8e33136b4f3"
    covered_pin = "b981c636227dc2d7ab4dd677cbd845325c683a42ecf8eca4917bc40a995b179e"
    if (receipt.get("alias"), receipt.get("cohort")) != ("R001", "real"):
        return previous
    if previous.get("output_sha256") is not None:
        return previous
    if (previous.get("original_receipt_sha256") != logical
            or previous.get("receipt_sha256", logical) != logical
            or receipt.get("receipt_sha256") != logical
            or receipt.get("status") != "measured"
            or previous.get("image_sha256") != runner.IMAGE_ID
            or previous.get("source_commit") != runner.SOURCE_COMMIT
            or receipt["image"]["id"] != runner.IMAGE_ID
            or receipt["source"]["commit"] != runner.SOURCE_COMMIT
            or previous.get("canonical_alias") != "R001"
            or previous.get("cohort") != "real"
            or previous.get("score") != receipt["score"]
            or previous.get("runtime_seconds") != receipt["seconds"]
            or previous.get("read_sha256") != receipt["inputs"]["read_sha256"]
            or previous.get("paired_input_sha256") != receipt["inputs"]["paired_input_sha256"]
            or previous.get("outcome") != "success"
            or files["receipt_files"]["R001"] != core.LEGACY_REMAP_RECEIPT
            or files["plan_files"]["R001"] != core.LEGACY_REMAP_PLAN
            or receipt["outputs"]["conseq_csv_sha256"] != covered_pin):
        raise ValueError("historical R001 publication identity differs")
    plan_path = Path(plan_path)
    root = plan_path.parent.parent.parent
    if plan_path != root/"attempts/remap015ycf/plan.json":
        raise ValueError("historical R001 adopted plan path differs")
    receipt_path = core.contained_file(root, "receipts/R001.json")
    covered = Path(receipt["outputs"]["final_max_path_retained"])
    folder = core.remap_attempt_folder(root, "R001", "real", receipt_path, covered)
    if (json.loads(receipt_path.read_bytes()) != receipt
            or covered != core.contained_file(folder, "conseq.csv")
            or core.sha(covered) != covered_pin):
        raise ValueError("historical R001 retained consensus differs")
    return {**previous, "historical_original_receipt_sha256":logical,
            "original_receipt_sha256":core.LEGACY_REMAP_RECEIPT,
            "output_sha256":covered_pin}


def attach_case_evidence(report, evidence, deliveries, manifest, files, plan_paths):
    """Populate both evidence asset and roster from the same accepted receipts."""
    item = next(a for a in evidence["assemblers"] if a["id"] == TOOL_ID)
    cases = {c["canonical_alias"]: c for c in item.get("cases", [])}
    skipped = []
    for groups in deliveries.values():
        for group in groups:
            for receipt, plan in zip(group["receipts"], group["plans"]):
                alias, cohort = receipt["alias"], receipt["cohort"]
                samples = list(_observations(report, alias, cohort))
                if not samples:
                    continue
                diag = samples[0].get("diagnostics", {}).get(TOOL_ID, {})
                if any(s["score"].get(TOOL_ID) != receipt["score"]
                       or s["seconds"].get(TOOL_ID) != receipt["seconds"]
                       for s in samples):
                    raise ValueError("remap case evidence conflicts with published measurement")
                previous = cases.get(alias)
                if previous is not None:
                    # A previously published attested case (e.g. R001) is
                    # immutable. Recheck its observed values and input binding.
                    if (previous["score"] != receipt["score"]
                            or previous.get("runtime_seconds") != receipt["seconds"]
                            or previous["read_sha256"] != receipt["inputs"]["read_sha256"]
                            or previous["image_sha256"] != receipt["image"]["id"]):
                        raise ValueError("existing remap case conflicts with receipt")
                    case = complete_adopted_r001(previous, receipt, files, plan_paths[alias])
                    cases[alias] = case
                else:
                    case = _case(receipt, plan, plan_paths[alias], manifest, files, diag)
                    if case is None:
                        skipped.append(alias)
                        continue
                    cases[alias] = case
                for sample in samples:
                    proof = sample.setdefault("measurement_evidence", {}).setdefault(TOOL_ID, {})
                    proof.update({k: v for k, v in case.items() if k != "diagnostics"})
                    proof["receipt_sha256"] = receipt["receipt_sha256"]
    item["cases"] = sorted(cases.values(), key=lambda c: c["canonical_alias"])
    if item["cases"]:
        item["status"] = ("measured" if any(c["score"] is not None for c in item["cases"])
                          else "failed")
    for run in report["runs"]:
        for entry in run.get("roster", []):
            if entry["id"] == TOOL_ID:
                entry["cases"] = [c for c in item["cases"]
                                  if run["cohort"] in (c["cohort"], "combined")]
    return skipped
