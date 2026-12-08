"""Read-only numerical P1 qualification of an unadopted selected calibration.

Verify the exact selection, the rebuilt execution inventory, every original and
replacement witness, the candidate identity and sealed terminals. Then project
the hybrid raw multi-truth / covered single-truth scores with the verified
inventory and reuse the canonical P1 gate. This module never adopts the
selection, tags a release, launches work or turns P3 missingness into a pass.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from . import gate
from . import p1_admission as admission
from . import p1_full464_controller as controller
from . import p1_selected_evidence_audit as evidence
from . import p1_selected_execution as selected
from . import p1_selected_readback as readback
from .calibration_execution import PARENT, TRUTH, parent_rows
from scripts import p1_selected_queue as queue

SCHEMA = "ivanka.p1.selected-qualification.v1"
CANONICAL_CASES = 464
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
TRUTH_KEY = re.compile(r"truth_([0-9]+)")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest_json(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def inventory_identity(doc, inv, selection_pin):
    """Partition the selected roster without trusting its recorded counts."""
    require(inv.get("schema") == selected.SCHEMA
            and inv.get("selection_sha256") == selection_pin
            and inv.get("parent_cohort_sha256") == doc["parent_cohort_sha256"] == PARENT
            and inv.get("all_witnessed") is True
            and inv.get("cohort_adopted") is False
            and inv.get("qualification_claim") is False
            and inv.get("original_rival_reuse_only_for_original_inputs") is True,
            "selected execution inventory is not an unadopted complete selection")
    originals = inv.get("original_candidate_cases")
    choices = inv.get("replacement_candidate_cases")
    outstanding = inv.get("unresolved_parents")
    require(isinstance(originals, list) and isinstance(choices, list)
            and isinstance(outstanding, list), "selected roster is not a list")
    original_set = set(originals)
    replacement_set = {r["parent"] for r in choices}
    outstanding_set = set(outstanding)
    require(len(original_set) == len(originals)
            and len(replacement_set) == len(choices)
            and len(outstanding_set) == len(outstanding)
            and not (original_set & replacement_set
                     or original_set & outstanding_set
                     or replacement_set & outstanding_set),
            "selected roster is duplicated")
    require(not outstanding_set, "selected roster still has unresolved parents")
    require(len(original_set) + len(replacement_set) == CANONICAL_CASES,
            "selected roster does not contain all 464 canonical parents")
    rows = doc.get("rows", [])
    row_parents = [r["parent"] for r in rows]
    require(len(rows) == CANONICAL_CASES and len(set(row_parents)) == len(rows)
            and set(row_parents) == original_set | replacement_set,
            "selection rows differ from the selected roster")
    for row in rows:
        expected = ("original_witness" if row["parent"] in original_set
                    else "replacement_witness")
        require(row["status"] == expected, "selected row status differs")
        if expected == "replacement_witness":
            require(row.get("replacement") is not None, "replacement witness absent")
    return {"original": sorted(original_set),
            "replacement": sorted(replacement_set), "outstanding": []}


def verified_inventory(selection_path, selection_pin, inventory_path, inventory_pin,
                       original_path, plan_paths, *, parent=controller.DEFAULT_DATA,
                       frozen=controller.DEFAULT_FROZEN):
    """Replay the selection and require an exact independent inventory rebuild."""
    require(isinstance(plan_paths, dict), "replacement execution plans must be a mapping")
    parent = Path(parent)
    doc = selected.selection(selection_path, selection_pin, parent, original_path)
    inv = queue.pinned(inventory_path, inventory_pin)
    roster = inventory_identity(doc, inv, selection_pin)
    require(set(plan_paths) == {r["plan_sha256"]
                                for r in inv["replacement_candidate_cases"]},
            "replacement execution plan roster differs")
    rebuilt = selected.build(selection_path, selection_pin, parent, original_path,
                             plan_paths, frozen=frozen)
    require(rebuilt == inv, "selected execution inventory differs from independent rebuild")
    return doc, inv, roster


def witness_identity(doc, inv, selection_path, selection_pin, inventory_path,
                     inventory_pin, original_path, *, parent=controller.DEFAULT_DATA):
    """Verify the pinned original registry and every replacement witness."""
    registry = admission.AdmissionRegistry(original_path, doc["original_admission_sha256"])
    parents = parent_rows(Path(parent))
    require(registry.cohort == PARENT and set(registry.cases) == set(parents),
            "original admission registry roster differs")
    by_parent = {r["parent"]: r for r in doc["rows"]}
    for name in inv["original_candidate_cases"]:
        row, entry = by_parent[name], registry.cases[name]
        require(row["status"] == "original_witness" and entry["witnesses"],
                f"{name}: original admission witness is absent")
        require(row["parent_sha256"] == parents[name]
                and entry["input_sha256"] == controller.input_fingerprint(parents[name])
                and entry["truth_file_sha256"] == parents[name][TRUTH],
                f"{name}: original witness does not bind parent input and truth")
    report = evidence.audit(selection_path, selection_pin, inventory_path,
                            inventory_pin, original_path, parent=parent)
    choices = inv["replacement_candidate_cases"]
    require(report.get("replacement_witness_counts", {}).get("verified")
            == len(choices)
            and set(report["replacement_witnesses"])
            == {r["parent"] for r in choices}
            and all(r["status"] == "verified"
                    for r in report["replacement_witnesses"].values()),
            "replacement witness audit is not completely verified")
    require(all(r["status"] == "verified_terminal"
                for r in report.get("existing_rivals", [])),
            "replacement rival evidence is absent or unverified")
    return registry, report


def candidate_contract(spec):
    contract = {"source": spec.get("candidate_source"),
                "image": spec.get("candidate_image")}
    require(HEX40.fullmatch(str(contract["source"])) is not None
            and HEX64.fullmatch(str(contract["image"])) is not None
            and contract["image"] != controller.ORIGINAL_IVANKA_IMAGE,
            "invalid candidate source or image")
    return contract


def candidate_matrix(spec_path, spec_pin, inv, expected_cases):
    """Require one sealed candidate attempt per parent, never a partial lane."""
    spec = queue.pinned(spec_path, spec_pin)
    require(spec.get("schema") == readback.SCHEMA
            and spec.get("qualification_claim") is False,
            "invalid selected readback request")
    contract = candidate_contract(spec)
    rows, progress = readback.collect(spec, include_partial=False, require_sealed=True)
    require(progress.get("unsealed_batch_snapshots") == []
            and progress.get("missing_existing_evidence") == [],
            "unsealed or absent selected evidence")
    ids = [r["id"] for r in rows]
    require(len(ids) == CANONICAL_CASES and len(set(ids)) == len(ids)
            and set(ids) == set(expected_cases),
            "selected candidate attempts are missing or duplicated")
    require(all(r.get("results", {}).get("ivanka", {}).get("sha256") == contract["image"]
                and r["results"]["ivanka"].get("status") in ("success", "failed")
                for r in rows)
            and progress.get("candidate_observed") == CANONICAL_CASES
            and progress.get("original_candidate_observed")
            == len(inv["original_candidate_cases"])
            and progress.get("replacement_candidate_observed")
            == len(inv["replacement_candidate_cases"])
            and not [p for p in progress.get("pending", []) if p["tool"] == "ivanka"],
            "candidate attempt is absent for a selected parent")
    return spec, rows, progress, contract


def match_panel(panel, truth_panel, label):
    """Bind every scored truth key to the unchanged parent admission panel."""
    require(isinstance(panel, dict), f"{label}: missing truth panel")
    for key, item in panel.items():
        match = TRUTH_KEY.fullmatch(key)
        require(match is not None, f"{label}: invalid truth key")
        index = int(match.group(1))
        require(index < len(truth_panel), f"{label}: truth index differs")
        parent = truth_panel[index]
        require(item.get("length") == parent["length"]
                and item.get("truth_sha256") == parent["truth_sha256"],
                f"{label}: scored truth differs from parent admission panel")


def bind_rows(rows, inv, frozen, registry, parents):
    """Attach only the unchanged parent truth proof to replacement rows."""
    choices = {r["parent"]: r for r in inv["replacement_candidate_cases"]}
    bound, bindings = [], {}
    for row in rows:
        name = row["id"]
        frozen_row, entry = frozen[name], registry.cases[name]
        parent_hashes = parents[name]
        require(entry["input_sha256"] == controller.input_fingerprint(parent_hashes)
                and entry["truth_file_sha256"] == parent_hashes[TRUTH],
                f"{name}: pinned original witness differs from parent")
        require(frozen_row.get("truth_validation") is not None
                and frozen_row["truth_validation"].get("cohort_sha256")
                == registry.cohort == PARENT,
                f"{name}: parent truth proof is not the pinned admission cohort")
        row = dict(row)
        replacement = choices.get(name)
        if replacement is None:
            require(name in inv["original_candidate_cases"]
                    and row["input_sha256"] == entry["input_sha256"]
                    and row.get("truth_validation") == frozen_row["truth_validation"],
                    f"{name}: original truth proof differs from pinned parent")
            selected_truth = parent_hashes[TRUTH]
        else:
            hashes = replacement["candidate_sha256"]
            require(row.get("selected_input") == replacement["case"]
                    and row["input_sha256"] == replacement["input_sha256"]
                    == controller.input_fingerprint(hashes)
                    and hashes[TRUTH] == entry["truth_file_sha256"]
                    == parent_hashes[TRUTH],
                    f"{name}: replacement truth differs from unchanged parent truth")
            row["truth_validation"] = frozen_row["truth_validation"]
            for tool, arm in row.get("results", {}).items():
                if arm.get("status") == "success" and arm.get("per_truth"):
                    match_panel(arm["per_truth"], entry["truth_panel"], f"{name}:{tool}")
            selected_truth = hashes[TRUTH]
        require(digest_json(row["truth_validation"])
                == digest_json(frozen_row["truth_validation"]),
                f"{name}: replacement fabricated a new truth proof")
        bindings[name] = {
            "replacement": replacement is not None,
            "parent_truth_sha256": parent_hashes[TRUTH],
            "registry_truth_sha256": entry["truth_file_sha256"],
            "selected_truth_sha256": selected_truth,
            "parent_proof_sha256": digest_json(frozen_row["truth_validation"]),
            "bound_proof_sha256": digest_json(row["truth_validation"]),
        }
        bound.append(row)
    require(len(bindings) == CANONICAL_CASES, "truth bindings do not cover the cohort")
    return bound, bindings


def reuse_identity(rows, frozen, frozen_hash, inv):
    """Original rivals are reused only on original inputs; replacements are not."""
    originals = set(inv["original_candidate_cases"])
    replacements = {r["parent"] for r in inv["replacement_candidate_cases"]}
    counts = {"original_reused_arms": 0, "original_cases": 0, "replacement_cases": 0}
    for row in rows:
        name, results = row["id"], row.get("results", {})
        require((name in originals) != (name in replacements), "row roster is ambiguous")
        if name in originals:
            counts["original_cases"] += 1
            require("reused_from" not in results.get("ivanka", {}),
                    f"{name}: candidate arm claims frozen reuse")
            for tool, arm in results.items():
                if tool == "ivanka":
                    continue
                reuse = arm.get("reused_from", {})
                require(reuse.get("case_id") == name
                        and reuse.get("results_sha256") == frozen_hash
                        and reuse.get("image_sha256") == arm.get("sha256"),
                        f"{name}:{tool}: unproven original rival reuse")
                require({k: v for k, v in arm.items() if k != "reused_from"}
                        == frozen[name]["results"][tool],
                        f"{name}:{tool}: reused original rival differs")
                counts["original_reused_arms"] += 1
        else:
            counts["replacement_cases"] += 1
            require(row.get("provenance", {}).get("parent_rival_reuse") is False,
                    f"{name}: replacement claims parent rival reuse")
            require(all("reused_from" not in arm for arm in results.values()),
                    f"{name}: replacement arm claims frozen reuse")
    require(counts["original_cases"] == len(originals)
            and counts["replacement_cases"] == len(replacements),
            "reuse roster differs from selected inventory")
    return counts


class SelectedAdmission:
    """Original inputs use the pinned registry; replacements use audited admission."""
    def __init__(self, original, replacements, audit):
        self.original = original
        self.replacements = set(replacements)
        self.audit = audit

    def witness(self, row):
        if row["id"] not in self.replacements:
            return self.original.witness(row)
        proof = self.audit["replacement_witnesses"][row["id"]]
        return [proof["tool"]] if proof.get("status") == "verified" else []


def deferred_label(item):
    if "rival" in item:
        return f'{item["rival"]}:{item.get("metric", "")}:{item.get("reason", "")}'
    if item.get("all_failed_or_missing"):
        return "case:all_failed_or_missing"
    if item.get("no_comparable_rivals"):
        return "case:no_comparable_rivals"
    if item.get("candidate_ram_missing"):
        return "case:candidate_ram_missing"
    if item.get("ram"):
        return "case:rival_ram_missing"
    return "case:missing_rival"


def attach_original_resources(rows, inv, resources):
    """Do not omit frozen RAM receipts or apply them to a new candidate."""
    from assembler_bench.resource_peak import snapshot
    from .gate_ram_evidence import attach_resources
    canonical = Path(readback.original.DEFAULT_RESOURCES)
    require(resources is None or Path(resources) == canonical,
            "qualification must use the canonical frozen RAM evidence")
    records, identity = snapshot(canonical)
    originals = set(inv["original_candidate_cases"])
    attached = []
    for row in rows:
        if row["id"] not in originals:
            attached.append(row)
            continue
        rivals = {tool: arm for tool, arm in row["results"].items() if tool != "ivanka"}
        measured = attach_resources([{**row, "results": rivals}], records)[0]["results"]
        attached.append({**row, "results": {"ivanka": row["results"]["ivanka"], **measured}})
    return attached, identity


def evaluate(selection_path, selection_pin, inventory_path, inventory_pin,
             original_path, spec_path, spec_pin, plan_paths, *,
             parent=controller.DEFAULT_DATA, frozen=controller.DEFAULT_FROZEN,
             resources=None):
    """Return a fail-closed numerical P1 report that never adopts the selection."""
    require(Path(parent) == Path(controller.DEFAULT_DATA)
            and Path(frozen) == Path(controller.DEFAULT_FROZEN),
            "qualification requires canonical parent and frozen ledger paths")
    doc, inv, roster = verified_inventory(
        selection_path, selection_pin, inventory_path, inventory_pin,
        original_path, plan_paths, parent=parent, frozen=frozen)
    registry, witness_report = witness_identity(
        doc, inv, selection_path, selection_pin, inventory_path, inventory_pin,
        original_path, parent=parent)
    parents = parent_rows(Path(parent))
    frozen_rows, frozen_hash = controller.load_frozen(
        frozen, controller.PINS["phase-synthetic464/results.jsonl"], parents)
    require(set(frozen_rows) == set(parents), "frozen parent roster differs")
    spec, rows, progress, contract = candidate_matrix(
        spec_path, spec_pin, inv, set(parents))
    require(spec.get("inventory_path") == str(Path(inventory_path))
            and spec.get("inventory_sha256") == inventory_pin,
            "selected readback does not use the verified inventory")
    bound, bindings = bind_rows(rows, inv, frozen_rows, registry, parents)
    reuse = reuse_identity(bound, frozen_rows, frozen_hash, inv)
    bound, resource_identity = attach_original_resources(bound, inv, resources)
    gate_report = gate.summarize_gate(
        bound, cohorts=("synthetic",),
        admission_registry=SelectedAdmission(
            registry, roster["replacement"], witness_report),
        raw_inventory=inv)
    require(gate_report["psi_minimum_exponent"] == 1
            and gate_report["candidate_images_by_cohort"].get("synthetic") == [contract["image"]],
            "gate candidate identity or PSI domain differs")
    comparisons = gate_report["comparisons"].get("synthetic", {})
    completeness = gate_report["completeness"].get("synthetic", {})
    deferred = completeness.get("deferred_to_p3", [])
    labels = Counter(deferred_label(item) for item in deferred)
    numerical = {
        "pass": bool(gate_report["pass"]),
        "comparisons": comparisons,
        "errors": gate_report["errors"],
        "score_origin": gate_report["score_origins"].get("synthetic"),
        "alignment_revision": gate_report["alignment_revisions"].get("synthetic"),
        "psi_minimum_exponent": gate_report["psi_minimum_exponent"],
        "candidate_arm_sha256": gate_report["candidate_images_by_cohort"].get("synthetic", []),
    }
    return {
        "schema": SCHEMA,
        "cohort_adopted": False,
        "qualification_claim": False,
        "tag_authorized": False,
        "selection_sha256": selection_pin,
        "inventory_sha256": inventory_pin,
        "readback_spec_sha256": spec_pin,
        "original_admission_sha256": doc["original_admission_sha256"],
        "candidate": contract,
        "inventory_counts": {
            "original": len(roster["original"]),
            "replacement": len(roster["replacement"]),
            "outstanding": len(roster["outstanding"]),
            "total": CANONICAL_CASES,
        },
        "witness_counts": {
            "original_registry_verified": len(roster["original"]),
            "replacement_audit": witness_report["replacement_witness_counts"],
            "existing_rivals": witness_report["existing_rival_counts"],
        },
        "truth_binding": {
            "all_parent_truth_unchanged": all(
                b["parent_truth_sha256"] == b["registry_truth_sha256"]
                == b["selected_truth_sha256"]
                and b["parent_proof_sha256"] == b["bound_proof_sha256"]
                for b in bindings.values()),
            "replacements": sum(b["replacement"] for b in bindings.values()),
            "by_parent": bindings,
        },
        "original_ram_evidence": resource_identity,
        "original_rival_reuse": {**reuse,
            "only_for_original_inputs": True},
        "selected_readback": {
            "candidate_observed": progress["candidate_observed"],
            "unsealed_batch_snapshots": progress["unsealed_batch_snapshots"],
            "missing_existing_evidence": progress["missing_existing_evidence"],
            "pending_ivanka": [p for p in progress["pending"] if p["tool"] == "ivanka"],
        },
        "numerical_result": numerical,
        "p1_numerical_pass": numerical["pass"],
        "completeness": {
            "all_464_candidate_attempts": True,
            "rival_arms_complete": bool(completeness.get("complete")),
            "p3_deferred_count": len(deferred),
            "p3_deferred_counts": dict(sorted(labels.items())),
            "p3_deferred": deferred,
            "full_release_complete": bool(gate_report["benchmark_complete"]),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--selection-sha256", required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--original-registry", type=Path, required=True)
    parser.add_argument("--readback-spec", type=Path, required=True)
    parser.add_argument("--readback-spec-sha256", required=True)
    parser.add_argument("--plan", nargs=2, action="append", default=[],
                        metavar=("PATH", "SHA256"))
    parser.add_argument("--parent", type=Path, default=Path(controller.DEFAULT_DATA))
    parser.add_argument("--frozen", type=Path, default=Path(controller.DEFAULT_FROZEN))
    parser.add_argument("--resources", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    paths = {pin: path for path, pin in args.plan}
    require(len(paths) == len(args.plan), "duplicate plan identity")
    report = evaluate(args.selection, args.selection_sha256, args.inventory,
                      args.inventory_sha256, args.original_registry,
                      args.readback_spec, args.readback_spec_sha256, paths,
                      parent=args.parent, frozen=args.frozen, resources=args.resources)
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("P1_SELECTED_NUMERICAL", "PASS" if report["p1_numerical_pass"] else "NOT_PASSED",
          "p3_deferred", report["completeness"]["p3_deferred_count"], flush=True)
    return 0 if report["p1_numerical_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
