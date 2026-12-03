"""Independent development-seed experiments, never same-truth calibration.

The next seed block is chosen before observing any assembler output. This is
an experiment only: adoption needs a separately reviewed cohort revision.
"""
import argparse
import json
from pathlib import Path
import re

from . import calibration_execution as cal
from .hxb2_truth import validate
from .synthetic import ACTIVE_FAMILIES, generate_case, fingerprint

SCHEMA = "ivanka.synthetic.fresh-seed-experiment.v1"
READBACK_SCHEMA = "ivanka.synthetic.fresh-seed-readback.v1"
STRIDE = 16
FIELDS = ("schema", "family", "nominal_fractions", "haplotype_count",
          "truth_model_revision", "read_model_revision", "score_model_revision",
          "quality_profile_sha256", "requested_normal_pairs",
          "fragment_sampling_model", "read_length", "low_depth_target_x",
          "read_files", "hidden_truth_file", "truth_is_evaluation_only")


def candidate_id(parent):
    match = re.fullmatch(r"([a-z0-9_]+)-s(00[0-9]|01[0-5])", parent)
    if not match or match[1] not in ACTIVE_FAMILIES:
        raise ValueError("not an original development case")
    return f"{match[1]}-s{int(match[2])+STRIDE:03d}"


def check_selection(path, sha, parents):
    if fingerprint(path) != sha:
        raise ValueError("selection digest differs")
    doc = cal.read(path)
    if (doc["schema"] != "ivanka.p1.admission-selection.v1"
            or doc["parent_cohort_sha256"] != cal.PARENT
            or doc["cohort_adopted"] is not False
            or doc["p1_pass"] is not False):
        raise ValueError("not an unadopted parent selection")
    rows = {r["parent"]: r for r in doc["rows"]}
    if len(rows) != len(doc["rows"]) or set(rows) != set(parents):
        raise ValueError("selection roster differs")
    for name, row in rows.items():
        if row["parent_sha256"] != parents[name]:
            raise ValueError("selection parent hashes differ")
    return rows


def check_case(parent_root, root, entry, parents, rows):
    parent = entry["parent_id"]
    name = candidate_id(parent)
    if (entry["case_id"] != name or rows[parent]["status"] != "outstanding"
            or rows[parent]["original_witnesses"] or rows[parent]["replacement"] is not None
            or entry["experiment_only"] is not True
            or entry["background_target_x"] != 0):
        raise ValueError("not an outstanding independent seed proposal")
    base, new = parent_root / parent, root / name
    if any(p.is_symlink() or p.resolve() != p for p in (base, new)):
        raise ValueError("noncanonical case folder")
    old_m, new_m = cal.read(base / "manifest.json"), cal.read(new / "manifest.json")
    if (entry["parent_sha256"] != parents[parent] or old_m["sha256"] != parents[parent]
            or entry["candidate_sha256"] != new_m["sha256"]
            or entry["parent_manifest_sha256"] != fingerprint(base / "manifest.json")
            or entry["candidate_manifest_sha256"] != fingerprint(new / "manifest.json")
            or old_m["seed"] + STRIDE != new_m["seed"]
            or name != f'{new_m["family"]}-s{new_m["seed"]:03d}'
            or any(old_m[k] != new_m[k] for k in FIELDS)
            or new_m["truth_is_evaluation_only"] is not True):
        raise ValueError("fresh seed manifest identity differs")
    for folder, hashes in ((base, old_m["sha256"]), (new, new_m["sha256"])):
        if set(hashes) != {cal.TRUTH, *cal.MATES}:
            raise ValueError("unexpected input roster")
        for rel, sha in hashes.items():
            p = folder / rel
            if p.resolve() != p or not p.is_file() or fingerprint(p) != sha:
                raise ValueError("fresh seed input bytes differ")
    if any(old_m["sha256"][rel] == new_m["sha256"][rel] for rel in new_m["sha256"]):
        raise ValueError("seed experiment did not generate independent inputs")
    validate(new)


def create(parent_root, root, selection, selection_sha, requested):
    parent_root, root, selection = (p.resolve() for p in (parent_root, root, selection))
    parents = cal.parent_rows(parent_root)
    rows = check_selection(selection, selection_sha, parents)
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("explicit unique original cases required")
    for parent in requested:
        candidate_id(parent)
        if rows[parent]["status"] != "outstanding":
            raise ValueError("original case already witnessed")
    root.mkdir(parents=True, exist_ok=False)
    entries = []
    for parent in sorted(requested):
        old = cal.read(parent_root / parent / "manifest.json")
        name = candidate_id(parent)
        new = generate_case(root, old["family"], old["seed"] + STRIDE,
                            old["requested_normal_pairs"])
        entry = {"parent_id": parent, "case_id": name, "experiment_only": True,
                 "background_target_x": 0, "parent_sha256": parents[parent],
                 "candidate_sha256": new["sha256"],
                 "parent_manifest_sha256": fingerprint(parent_root / parent / "manifest.json"),
                 "candidate_manifest_sha256": fingerprint(root / name / "manifest.json")}
        check_case(parent_root, root, entry, parents, rows)
        entries.append(entry)
    return {"schema": SCHEMA, "experiment_only": True, "cohort_adopted": False,
            "parent_cohort_sha256": cal.PARENT, "selection_path": str(selection),
            "selection_sha256": selection_sha, "candidate_root": str(root), "cases": entries}


def load(plan, digest, parent_root, requested=None):
    if (plan["schema"] != SCHEMA or plan["parent_cohort_sha256"] != cal.PARENT
            or plan["experiment_only"] is not True or plan["cohort_adopted"] is not False):
        raise ValueError("unknown seed experiment origin")
    parent_root = Path(parent_root).resolve()
    root = Path(plan["candidate_root"])
    selection = Path(plan["selection_path"])
    if any(not p.is_absolute() or p.resolve() != p for p in (root, selection)):
        raise ValueError("noncanonical seed experiment path")
    parents = cal.parent_rows(parent_root)
    rows = check_selection(selection, plan["selection_sha256"], parents)
    by_id = {r["case_id"]: r for r in plan["cases"]}
    if not by_id or len(by_id) != len(plan["cases"]):
        raise ValueError("duplicate or empty seed experiment")
    selected = list(by_id) if requested is None else list(requested)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= set(by_id):
        raise ValueError("unknown or duplicate seed experiment request")
    for name in selected:
        check_case(parent_root, root, by_id[name], parents, rows)
    return {"plan_sha256": digest, "candidate_root": str(root),
            "experiment_only": True, "cases": {name: by_id[name] for name in selected}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--selection", type=Path, required=True)
    p.add_argument("--selection-sha256", required=True)
    p.add_argument("--parents", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    plan = create(a.parent, a.root, a.selection, a.selection_sha256, a.parents.split(","))
    with a.out.open("x") as f:
        json.dump(plan, f, sort_keys=True, indent=2)
        f.write("\n")
    print("FRESH_SEED_EXPERIMENT", len(plan["cases"]), fingerprint(a.out))


if __name__ == "__main__":
    main()
