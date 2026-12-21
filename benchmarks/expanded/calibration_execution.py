"""Bind a new synthetic calibration arm without reusing parent measurements."""
import argparse
import json
from pathlib import Path
import re

from .reconstructable_calibration import DEPTHS, MATES, PARENT, REGISTRY, VERSION, fingerprint
from .p1_admission import METHOD as ADMISSION_METHOD

SCHEMA = "ivanka.synthetic.calibration-execution.v1"
TRUTH = "hidden-truth/haplotypes.fasta"


def read(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("calibration source absent or symlink")
    return json.loads(path.read_text())


def parent_rows(root):
    path = root / "cohort.json"
    if fingerprint(path) != PARENT:
        raise ValueError("calibration parent cohort differs")
    rows = read(path)["cases"]
    result = {row["id"]: row["sha256"] for row in rows}
    if len(result) != 464 or len(rows) != 464:
        raise ValueError("calibration parent roster differs")
    return result


def validate_case(parent_root, candidate_root, entry, parents):
    """Verify the actual new read bytes and preserved truth, not parent digests."""
    parent, case, depth = (entry[k] for k in ("parent_id", "case_id", "background_target_x"))
    if (not re.fullmatch(r"[a-z0-9_]+-s[0-9]{3}", parent)
            or depth not in DEPTHS or case != f"{parent}-bg{depth}"):
        raise ValueError("invalid calibration case identity")
    base = parent_root / parent
    folder = candidate_root / case
    if base.is_symlink() or folder.is_symlink():
        raise ValueError("calibration case directory is a symlink")
    old = read(base / "manifest.json")
    new = read(folder / "manifest.json")
    hashes = entry["candidate_sha256"]
    old_hashes = parents[parent]
    c = new["calibration"]
    if (old["sha256"] != old_hashes or entry["parent_sha256"] != old_hashes
            or fingerprint(base / "manifest.json") != entry["parent_manifest_sha256"]
            or fingerprint(folder / "manifest.json") != entry["candidate_manifest_sha256"]
            or c["schema"] != VERSION or c["status"] != "unwitnessed_candidate"
            or c["parent_id"] != parent or c["parent_sha256"] != old_hashes
            or c["background_target_x"] != depth or new["sha256"] != hashes
            or set(hashes) != {TRUTH, *MATES} or set(old_hashes) != set(hashes)
            or hashes[TRUTH] != old_hashes[TRUTH]
            or any(hashes[m] == old_hashes[m] for m in MATES)):
        raise ValueError("calibration manifest identity differs")
    for key in ("family", "seed", "nominal_fractions", "hidden_truth_file",
                "haplotype_count", "truth_model_revision", "score_model_revision",
                "truth_is_evaluation_only"):
        if new[key] != old[key]:
            raise ValueError("calibration changed parent science: " + key)
    counts = c["background_pairs_per_truth"]
    if (new["hidden_truth_file"] != TRUTH or new["truth_is_evaluation_only"] is not True
            or len(counts) != old["haplotype_count"]
            or any(type(n) is not int or n < 0 for n in counts)
            or new["pairs"] != old["pairs"] + sum(counts)
            or new["sampled_haplotype_pairs"] != [a+b for a,b in zip(old["sampled_haplotype_pairs"], counts, strict=True)]):
        raise ValueError("calibration mixture metadata differs")
    for root, expected in ((base, old_hashes), (folder, hashes)):
        for name, digest in expected.items():
            p = root / name
            if p.is_symlink() or not p.is_file() or fingerprint(p) != digest:
                raise ValueError("calibration input bytes differ")
    return folder, hashes


def audit_origin(audit):
    return (audit.get("source_registry_sha256") == REGISTRY
            or (audit.get("admission_method") == ADMISSION_METHOD
                and re.fullmatch(r"[0-9a-f]{64}", audit.get("source_registry_sha256", ""))))


def create_plan(parent_root, candidate_root, *, depth=DEPTHS[0], parent_ids=None):
    if depth not in DEPTHS:
        raise ValueError("not a predeclared calibration depth")
    if parent_ids is not None and (not parent_ids or len(set(parent_ids)) != len(parent_ids)):
        raise ValueError("explicit nonempty unique calibration parents required")
    parent_root, candidate_root = parent_root.resolve(), candidate_root.resolve()
    parents = parent_rows(parent_root)
    source = candidate_root / "plan.json"
    audit = read(source)
    if (audit["schema"] != VERSION or audit["parent_cohort_sha256"] != PARENT
            or not audit_origin(audit)
            or len(audit["rows"]) != 464 or {r["id"] for r in audit["rows"]} != set(parents)):
        raise ValueError("calibration source audit differs")
    rows = []
    for r in audit["rows"]:
        if r["parent_sha256"] != parents[r["id"]]:
            raise ValueError("calibration audit parent differs")
        if r["status"] != "calibrate" or (parent_ids is not None and r["id"] not in parent_ids):
            continue
        parent = r["id"]
        case = f"{parent}-bg{depth}"
        candidate = candidate_root / case / "manifest.json"
        row = {"case_id": case, "parent_id": parent, "background_target_x": depth,
               "parent_sha256": parents[parent], "candidate_sha256": read(candidate)["sha256"],
               "parent_manifest_sha256": fingerprint(parent_root / parent / "manifest.json"),
               "candidate_manifest_sha256": fingerprint(candidate)}
        validate_case(parent_root, candidate_root, row, parents)
        rows.append(row)
    if not rows or (parent_ids is not None and {r["parent_id"] for r in rows} != set(parent_ids)):
        raise ValueError("missing or ineligible calibration parents")
    return {"schema": SCHEMA, "source_audit_sha256": fingerprint(source),
            "parent_cohort_sha256": PARENT, "source_registry_sha256": audit["source_registry_sha256"],
            "candidate_root": str(candidate_root), "cases": rows}


def load_plan(path, digest, parent_root, requested=None):
    """Load the operator-pinned plan and reverify selected actual inputs."""
    if not digest or fingerprint(path) != digest:
        raise ValueError("calibration execution plan digest differs")
    plan = read(path)
    from . import fresh_seed_experiment, rival_ram_remeasure
    if plan["schema"] == fresh_seed_experiment.SCHEMA:
        return fresh_seed_experiment.load(plan, digest, parent_root, requested)
    if plan["schema"] == rival_ram_remeasure.SCHEMA:
        return rival_ram_remeasure.load(plan, digest, parent_root, requested)
    if (plan["schema"] != SCHEMA or plan["parent_cohort_sha256"] != PARENT
            or not re.fullmatch(r"[0-9a-f]{64}", plan["source_registry_sha256"])):
        raise ValueError("calibration execution plan origin differs")
    root = Path(plan["candidate_root"])
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("calibration candidate root must be canonical")
    source = root / "plan.json"
    if fingerprint(source) != plan["source_audit_sha256"]:
        raise ValueError("calibration source audit digest differs")
    audit = read(source)
    if (audit["schema"] != VERSION or audit["parent_cohort_sha256"] != PARENT
            or not audit_origin(audit)
            or audit["source_registry_sha256"] != plan["source_registry_sha256"]):
        raise ValueError("calibration audit origin differs")
    parents = parent_rows(Path(parent_root))
    by_parent = {r["id"]: r for r in audit["rows"]}
    by_id = {r["case_id"]: r for r in plan["cases"]}
    if len(by_id) != len(plan["cases"]) or not by_id:
        raise ValueError("calibration execution plan duplicate or empty")
    selected = list(by_id) if requested is None else list(requested)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= set(by_id):
        raise ValueError("unknown or duplicate calibration request")
    for case in selected:
        row = by_id[case]
        if by_parent[row["parent_id"]]["status"] != "calibrate":
            raise ValueError("calibration parent is not outstanding")
        validate_case(Path(parent_root), root, row, parents)
    return {"plan_sha256": digest, "candidate_root": str(root),
            "cases": {case: by_id[case] for case in selected}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--candidates", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--depth", type=int, choices=DEPTHS, default=DEPTHS[0])
    p.add_argument("--parents", help="comma-separated explicit parent IDs")
    a = p.parse_args()
    plan = create_plan(a.parent, a.candidates, depth=a.depth,
                       parent_ids=a.parents.split(",") if a.parents else None)
    with a.out.open("x") as f:
        json.dump(plan, f, sort_keys=True, indent=2)
        f.write("\n")
    print("CALIBRATION_EXECUTION_PLAN", len(plan["cases"]), fingerprint(a.out))


if __name__ == "__main__":
    main()
