"""Plan same-input execution for independently witnessed P1 selections.

This is a planning inventory, not cohort adoption or a qualification gate.
Original inputs may reuse the immutable original rival ledger. A replacement
requires its own exact input; only independently verified same-input original
rival terminal evidence can satisfy an arm in the execution inventory.
"""
import argparse
import json
from pathlib import Path

from . import calibration_execution as calibration
from . import calibration_rival as rivals
from . import p1_admission_inventory as inventory
from . import p1_synthetic_readback as readback
from .p1_full464_controller import DEFAULT_DATA, DEFAULT_FROZEN, PINS, input_fingerprint, load_frozen, sha256

SCHEMA = "ivanka.p1.selected-execution-inventory.v1"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def selection(path, pin, parent, original):
    doc = inventory.read_pinned(path, pin)
    from . import p1_overlay_admission_selection as overlay
    if doc["schema"] == overlay.SCHEMA:
        return overlay.verify(doc, parent=parent, original=original)
    require(doc["schema"] == inventory.SCHEMA and doc["cohort_adopted"] is False
            and doc["p1_pass"] is False, "invalid unadopted selection")
    rebuilt = inventory.select(parent, original, doc["original_admission_sha256"],
                               doc["calibration_readback_sha256"].items())
    require(rebuilt == doc, "selection differs from independent reconstruction")
    return doc


def verified_inputs(rows, paths, parent):
    """Bind selected replacement entries to the exact reviewed execution plans."""
    groups = {}
    for row in rows:
        if row["status"] != "replacement_witness":
            continue
        replacement = row["replacement"]
        groups.setdefault(replacement["plan_sha256"], []).append(row)
    result = {}
    require(set(groups) <= set(paths), "missing replacement execution plan")
    for pin, selected in groups.items():
        path = Path(paths[pin])
        cases = [row["replacement"]["case"] for row in selected]
        plan = calibration.load_plan(path, pin, parent, cases)
        for row in selected:
            r = row["replacement"]
            entry = plan["cases"][r["case"]]
            require(entry["parent_id"] == row["parent"]
                    and entry["parent_sha256"] == row["parent_sha256"]
                    and entry["candidate_sha256"] == r["sha256"]
                    and entry["candidate_manifest_sha256"] == r["candidate_manifest_sha256"]
                    and entry["background_target_x"] == r["depth"]
                    and r["input_sha256"] == input_fingerprint(r["sha256"]),
                    "selection differs from verified replacement input")
            if r.get("witness_kind") == "development_overlay":
                require(str(path.resolve()) == r["calibration_plan_path"],
                        "overlay selection calibration plan path differs")
            result[row["parent"]] = {"plan_path": str(path.resolve()),
                                     "plan_sha256": pin, "case": r["case"],
                                     "candidate_root": plan["candidate_root"],
                                     "candidate_sha256": r["sha256"],
                                     "candidate_manifest_sha256": r["candidate_manifest_sha256"],
                                     "input_sha256": r["input_sha256"]}
    return result


def comparator_contracts():
    doc = rivals.pinned(rivals.ATTESTATION, rivals.ATTESTATION_SHA256)
    result = {}
    for tool in rivals.ORIGINAL_RIVALS:
        row = doc["images"][tool]
        image, source = row["image_sha256"], row["source_commit"]
        rivals.verify_attested_identity(tool, image, source, digest=rivals.ATTESTATION_SHA256)
        result[tool] = {"image": image, "source": source,
                        "receipt_path": str(rivals.ATTESTATION),
                        "receipt_sha256": rivals.ATTESTATION_SHA256}
    return result


def matching_record(record, chosen, contract):
    """No parent-read measurements, candidate images, or alternate recipes."""
    return (record.get("status") in ("verified", "failed")
            and record.get("case") == chosen["case"]
            and record.get("plan_sha256") == chosen["plan_sha256"]
            and record.get("candidate_sha256") == chosen["candidate_sha256"]
            and record.get("candidate_manifest_sha256") == chosen["candidate_manifest_sha256"]
            and record.get("source_commit") == contract["source"]
            and record.get("image") == contract["image"])


def verify_existing(record, chosen, contract):
    folder = Path(record["evidence_root"])
    require(folder.is_absolute() and folder.resolve() == folder
            and folder.name == chosen["case"], "invalid terminal folder")
    case_path = folder/"case.json"
    sealed_path = folder/"terminal_evidence.json"
    for path, key in ((case_path, "case_sha256"), (sealed_path, "terminal_sha256")):
        require(path.is_file() and not path.is_symlink()
                and sha256(path) == record[key], "replacement terminal digest differs")
    row = calibration.read(case_path)
    result = readback.verify_row(folder.parent, row, contract["source"], contract["image"],
                                 Path(chosen["candidate_root"]), chosen["candidate_sha256"])
    status = "verified" if result["status"] == "success" else "failed"
    require(record["status"] == status
            and (status != "verified" or result["score"] == record["covered"]),
            "replacement terminal measurement differs")
    return {"case_sha256": record["case_sha256"],
            "terminal_sha256": record["terminal_sha256"],
            "evidence_root": str(folder), "status": status}


def existing_rivals(doc, inputs, contracts, *, verify=verify_existing):
    existing = {}
    for path, pin in doc["calibration_readback_sha256"].items():
        report = inventory.read_pinned(path, pin)
        tool = report["tool"]
        if tool not in contracts:
            continue
        for record in report["records"]:
            chosen = inputs.get(record["parent"])
            if chosen is None or not matching_record(record, chosen, contracts[tool]):
                continue
            key = (record["parent"], tool)
            proof = verify(record, chosen, contracts[tool])
            require(key not in existing or existing[key] == proof,
                    "conflicting measured replacement comparator")
            existing[key] = proof
    return existing


def plan_tasks(rows, inputs, contracts, existing):
    original_cases, unresolved, replacement_cases = [], [], []
    pending = {}
    completed = []
    for row in rows:
        parent = row["parent"]
        if row["status"] == "original_witness":
            original_cases.append(parent)
            continue
        if row["status"] == "outstanding":
            unresolved.append(parent)
            continue
        require(row["status"] == "replacement_witness" and parent in inputs,
                "unknown or unverified selection row")
        chosen = inputs[parent]
        replacement_cases.append({"parent": parent, **chosen})
        for tool, contract in contracts.items():
            if (parent, tool) in existing:
                completed.append({"parent": parent, "tool": tool, **chosen,
                                  **contract, **existing[(parent, tool)]})
                continue
            key = (tool, chosen["plan_sha256"])
            group = pending.setdefault(key, {"tool": tool, **contract,
                "plan_path": chosen["plan_path"], "plan_sha256": chosen["plan_sha256"],
                "cases": []})
            group["cases"].append(chosen["case"])
    return {"original_candidate_cases": original_cases,
            "replacement_candidate_cases": replacement_cases,
            "unresolved_parents": unresolved,
            "replacement_rival_completed": completed,
            "replacement_rival_pending_groups": list(pending.values()),
            "counts": {"original":len(original_cases),"replacement":len(replacement_cases),
                       "outstanding":len(unresolved),"existing_replacement_rivals":len(completed),
                       "pending_replacement_rivals":sum(len(g["cases"]) for g in pending.values())}}


def build(path, pin, parent, original, plan_paths, frozen=DEFAULT_FROZEN):
    doc = selection(path, pin, parent, original)
    parents = calibration.parent_rows(parent)
    frozen_rows, frozen_hash = load_frozen(frozen, PINS["phase-synthetic464/results.jsonl"], parents)
    require(set(frozen_rows) == set(parents), "original frozen roster differs")
    inputs = verified_inputs(doc["rows"], plan_paths, parent)
    contracts = comparator_contracts()
    measured = existing_rivals(doc, inputs, contracts)
    tasks = plan_tasks(doc["rows"], inputs, contracts, measured)
    require(sum(tasks["counts"][k] for k in ("original","replacement","outstanding")) == 464,
            "selected execution roster must contain every parent")
    return {"schema": SCHEMA, "selection_sha256": pin,
            "parent_cohort_sha256": calibration.PARENT, "original_rival_ledger_sha256": frozen_hash,
            "cohort_adopted": False, "qualification_claim": False,
            "all_witnessed": doc["all_witnessed"], "original_rival_reuse_only_for_original_inputs": True,
            **tasks}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selection", type=Path, required=True)
    p.add_argument("--selection-sha256", required=True)
    p.add_argument("--parent", type=Path, default=Path(DEFAULT_DATA))
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--plan", nargs=2, action="append", default=[], metavar=("PATH","SHA256"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    paths = {pin: path for path, pin in a.plan}
    require(len(paths) == len(a.plan), "duplicate plan identity")
    doc = build(a.selection, a.selection_sha256, a.parent, a.original, paths)
    with a.out.open("x") as stream:
        json.dump(doc, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("P1_SELECTED_EXECUTION", doc["counts"], flush=True)


if __name__ == "__main__":
    main()
