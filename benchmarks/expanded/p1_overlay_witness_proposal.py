"""Replay published calibrated overlays as admission-only review candidates.

Never convert a development overlay into an OCI measurement, change the
selected cohort, or satisfy a formal qualification/execution arm.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from benchmarks.assembler_bench import version_publication as v
from . import p1_admission as admission
from . import calibration_rival as frozen
from . import p1_development_admission as diagnostic
from . import p1_selected_execution as selected
from . import p1_witness_triage as triage
from .p1_full464_controller import DEFAULT_DATA, input_fingerprint

SCHEMA = "ivanka.p1.overlay-witness-proposal.v2"
CAMPAIGN = "ivanka.p1.development-campaign.v1"
TRUTH = "hidden-truth/haplotypes.fasta"
require = v.require


def registered_plans(registry, request_pin):
    require(v.HEX.fullmatch(request_pin), "invalid request pin")
    request = v.pinned(Path(registry)/"requests"/(request_pin+".json"), request_pin)
    require(request["schema"] == v.REQUEST and request["kind"] == "overlay"
            and request["preferred"] is False, "not an overlay publication request")
    path, pin = v._source_path(request["path"], request["sha256"]), request["sha256"]
    # Same strict precedence as publication, but do not populate its archive.
    try:
        path.lstat()
    except FileNotFoundError:
        path = Path(registry)/"source-specs"/(pin+".json")
    doc = v.pinned(path, pin)
    require(doc["schema"] == CAMPAIGN, "not an overlay campaign")
    plans = doc["plans"]
    require(plans and len({(r["path"], r["sha256"]) for r in plans}) == len(plans),
            "empty or duplicate campaign plans")
    return plans, pin


def frozen_base():
    """The base image's original assembler is NOT the mounted candidate."""
    roster = v.pinned(frozen.IMAGES, frozen.IMAGE_MANIFEST_SHA256)
    doc = v.pinned(frozen.ATTESTATION, frozen.ATTESTATION_SHA256)
    require(doc["baseline_commit"] == frozen.BASELINE
            and set(doc["images"]) == set(roster) == set(frozen.ROSTER),
            "frozen base roster differs")
    row = doc["images"]["ivanka"]
    require(row["image_sha256"] == roster["ivanka"]
            and row["baseline_commit"] == frozen.BASELINE
            and v.HEX.fullmatch(row["image_sha256"])
            and v.HEX.fullmatch(row["assembler_sha256"])
            and v.COMMIT.fullmatch(row["source_commit"]), "frozen base attestation differs")
    return {"image_sha256": row["image_sha256"],
            "micall_source_commit": row["source_commit"],
            "micall_baseline_commit": frozen.BASELINE,
            "installed_assembler_sha256_before_overlay": row["assembler_sha256"],
            "image_manifest_sha256": frozen.IMAGE_MANIFEST_SHA256,
            "image_attestation_sha256": frozen.ATTESTATION_SHA256}


def published_match(versions, plan, result, alias):
    identity = v.digest(v.encode([plan["base_image"], plan["artifact_sha256"]]))
    matches = [r for r in versions if r["tool"] == "ivanka" and r["identity"] == identity]
    require(len(matches) == 1, "overlay version absent or ambiguous")
    version = matches[0]
    require(version["kind"] == "overlay" and version["preferred"] is False
            and version["container_image_id"] == plan["base_image"]
            and version["artifact_sha256"] == plan["artifact_sha256"],
            "overlay publication identity differs")
    fingerprint = result["input_sha256"]
    rows = [r for r in version["cases"]+version.get("other_attempts", [])
            if r["evidence_sha256"] == result["diagnostic_sha256"]]
    require(len(rows) == 1, "overlay diagnostic absent or ambiguous in publication")
    row = rows[0]
    require(v.measurement_source(version,row) == plan["source_commit"]
            and row["input_sha256"] == fingerprint
            and row["canonical_alias"] == alias+"-"+fingerprint[:16]
            and row["input_variant"] == fingerprint and row["cohort"] == "synthetic"
            and row["outcome"] == "success", "published overlay input or outcome differs")
    return identity, row["canonical_alias"]


def terminal_seal(folder, pin, result, outputs):
    path = folder/"terminal_evidence.json"
    sidecar = folder/"terminal_evidence.json.sha256"
    require(sidecar.is_file() and sidecar.resolve() == sidecar and not sidecar.is_symlink(),
            "unsafe terminal seal digest")
    seal_pin = sidecar.read_text().strip()
    seal = v.pinned(path, seal_pin)
    require(seal["schema"] == "ivanka.retention.terminal.v1" and seal["sealed"] is True
            and seal["development_only"] is True and seal["qualification_claim"] is False
            and seal["source_hashes"] == {**outputs, "plan_sha256": pin,
                                          "diagnostic_sha256": result["diagnostic_sha256"]}
            and seal["metrics"]["outputs"] == {k: {"sha256": x} for k,x in outputs.items()},
            "terminal seal does not bind diagnostic outputs")
    return seal_pin


def replay(item, versions, aliases, parent_rows, registry):
    plan_path, pin = Path(item["path"]), item["sha256"]
    plan = v.pinned(plan_path, pin)
    result = diagnostic.verify(plan_path, pin)
    parent = result["parent_id"]
    original = registry.cases[parent]
    expected = parent_rows[parent]
    require(result["qualification_claim"] is False
            and result["canonical_admission_witness"] is False
            and result["plan_sha256"] == pin
            and result["source_commit"] == plan["source_commit"]
            and result["artifact_sha256"] == plan["artifact_sha256"]
            and result["case"] == plan["case"], "not an exact development admission diagnostic")
    folder = Path(plan["evidence_root"])
    raw = v.pinned(folder/"diagnostic.json", result["diagnostic_sha256"])
    prepared = v.pinned(folder/"prepared.json", raw["prepared_sha256"])
    calibration = prepared["calibration"]
    entry = calibration["cases"][plan["case"]]
    hashes = entry["candidate_sha256"]
    require(entry["parent_id"] == parent and entry["parent_sha256"] == expected["parent_sha256"]
            and entry["candidate_manifest_sha256"] == result["manifest_sha256"]
            and entry["case_id"] == plan["case"]
            and calibration["plan_sha256"] == plan["calibration_plan_sha256"]
            == result["calibration_plan_sha256"]
            and hashes[TRUTH] == expected["parent_sha256"][TRUTH]
            and input_fingerprint(hashes) == result["input_sha256"],
            "overlay does not bind selected parent and calibrated reads")
    a = result["admission"]
    require(a["method"] == admission.METHOD and a["truth_panel"] == original["truth_panel"]
            and a["truth_file_sha256"] == original["truth_file_sha256"] == hashes[TRUTH]
            and a["output_sha256"] == raw["output_sha256"]["conseq.csv"],
            "covered admission identity differs")
    seal = terminal_seal(folder/"outputs", pin, result, raw["output_sha256"])
    identity, alias = published_match(versions, plan, result, aliases[parent][0])
    eligible = expected["status"] == "outstanding" and a["pass"] is True
    return {"parent": parent, "case": plan["case"], "depth": entry["background_target_x"],
            "review_candidate": eligible, "selection_status": expected["status"],
            "tool": "ivanka", "kind": "overlay", "source_commit": plan["source_commit"],
            "base_image_sha256": plan["base_image"], "artifact_sha256": plan["artifact_sha256"],
            "version_identity": identity, "canonical_alias": alias,
            "development_plan_path": str(plan_path), "development_plan_sha256": pin,
            "calibration_plan_sha256": calibration["plan_sha256"],
            "candidate_sha256": hashes, "input_sha256": result["input_sha256"],
            "candidate_manifest_sha256": result["manifest_sha256"],
            "diagnostic_sha256": result["diagnostic_sha256"], "terminal_sha256": seal,
            "evidence_root": str(folder/"outputs"), "admission": a,
            "formal_comparison_eligible": False}


def build(*, selection_path, selection_pin, original, parent, registry, request_pin,
          snapshot_commit, snapshot_repository=None):
    require(v.pinned(selection_path, selection_pin)["schema"] == selected.inventory.SCHEMA,
            "overlay proposal requires ordinary base selection")
    doc = selected.selection(selection_path, selection_pin, parent, original)
    require(doc["parent_cohort_sha256"] == selected.calibration.PARENT,
            "selection cohort differs")
    originals = admission.AdmissionRegistry(original, doc["original_admission_sha256"])
    parents = {r["parent"]: r for r in doc["rows"]}
    require(len(parents) == len(doc["rows"]) == 464, "selection roster differs")
    plans, campaign_pin = registered_plans(registry, request_pin)
    versions, snapshot = triage.verified_snapshot(snapshot_commit, snapshot_repository)
    v.validate(versions)
    aliases = v.canonical()
    base = frozen_base()
    records = [replay(item, versions, aliases, parents, originals) for item in plans]
    require(all(r["base_image_sha256"] == base["image_sha256"] for r in records),
            "overlay is not on the attested frozen Ivanka base")
    require(len({r["diagnostic_sha256"] for r in records}) == len(records),
            "duplicate overlay diagnostic")
    # A proposal counts parents, not arms; no existing choice is displaced.
    outstanding = {name for name,r in parents.items() if r["status"] == "outstanding"}
    proposed = {r["parent"] for r in records if r["review_candidate"]}
    counts = dict(Counter(r["status"] for r in parents.values()))
    return {"schema": SCHEMA, "qualification_claim": False,
            "canonical_admission_witness": False, "cohort_adopted": False,
            "execution_authority": False, "selection_sha256": selection_pin,
            "original_admission_sha256": doc["original_admission_sha256"],
            "publication_request_sha256": request_pin, "campaign_sha256": campaign_pin,
            "snapshot": snapshot, "frozen_base": base, "selection_counts": counts,
            "review_candidate_parents": sorted(proposed),
            "outstanding_if_approved": sorted(outstanding-proposed),
            "records": records}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selection", type=Path, required=True)
    p.add_argument("--selection-sha256", required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--parent", type=Path, default=Path(DEFAULT_DATA))
    p.add_argument("--registry", type=Path, required=True)
    p.add_argument("--request-sha256", required=True)
    p.add_argument("--snapshot-commit", required=True)
    p.add_argument("--snapshot-repository", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    report = build(selection_path=a.selection, selection_pin=a.selection_sha256,
                   original=a.original, parent=a.parent, registry=a.registry,
                   request_pin=a.request_sha256, snapshot_commit=a.snapshot_commit,
                   snapshot_repository=a.snapshot_repository)
    with a.out.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print("OVERLAY_WITNESS_PROPOSAL", len(report["review_candidate_parents"]),
          "outstanding_if_approved", len(report["outstanding_if_approved"]),
          "cohort adopted", False)


if __name__ == "__main__":
    main()
