"""Read-back of the founder-authorized H140 rival RAM re-measurement plan.

One named frozen rival re-runs on one unchanged original synthetic case, and
that single run's kernel memory peak is its counted RAM on the row.  The plan
never creates a new mixture or widens calibration: only the recorded case and
its exact tool roster are authorized, the case must still be an unchanged
original parent, and every digest-bound field is re-derived from the parent
cohort bytes rather than trusted.
"""
from pathlib import Path

from . import calibration_execution as cal
from .reconstructable_calibration import fingerprint

SCHEMA = "ivanka.synthetic.rival-ram-remeasure.v1"
DECISION = "founder-2026-12-17T02:07:41Z-re-measure-h140-rivals"
ALLOWED = {"equal_strains-s011": ("haploflow", "megahit", "spades")}


def check_case(parent_root, entry, parents):
    case = entry.get("case_id")
    if (case not in ALLOWED or entry.get("parent_id") != case
            or entry.get("tools") != list(ALLOWED[case])
            or entry.get("decision") != DECISION
            or entry.get("background_target_x") != 0):
        raise ValueError("not an authorized rival RAM re-measurement")
    folder = parent_root / case
    if folder.is_symlink() or folder.resolve() != folder:
        raise ValueError("noncanonical re-measurement case folder")
    digest = fingerprint(folder / "manifest.json")
    hashes = cal.read(folder / "manifest.json")["sha256"]
    if (hashes != parents[case] or entry.get("parent_sha256") != hashes
            or entry.get("candidate_sha256") != hashes
            or entry.get("parent_manifest_sha256") != digest
            or entry.get("candidate_manifest_sha256") != digest
            or set(hashes) != {cal.TRUTH, *cal.MATES}):
        raise ValueError("re-measurement input identity differs")
    for name, sha in hashes.items():
        path = folder / name
        if path.is_symlink() or not path.is_file() or fingerprint(path) != sha:
            raise ValueError("re-measurement input bytes differ")


def load(plan, digest, parent_root, requested=None):
    parent_root = Path(parent_root).resolve()
    root = plan.get("candidate_root")
    if (plan.get("schema") != SCHEMA or plan.get("decision") != DECISION
            or plan.get("parent_cohort_sha256") != cal.PARENT
            or not isinstance(root, str) or not Path(root).is_absolute()
            or Path(root).resolve() != parent_root):
        raise ValueError("unknown rival RAM re-measurement origin")
    rows = plan.get("cases")
    if (not isinstance(rows, list) or not rows
            or not all(isinstance(row, dict) for row in rows)):
        raise ValueError("duplicate or empty re-measurement plan")
    by_id = {row.get("case_id"): row for row in rows}
    if None in by_id or len(by_id) != len(rows):
        raise ValueError("duplicate or empty re-measurement plan")
    selected = list(by_id) if requested is None else list(requested)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= set(by_id):
        raise ValueError("unknown or duplicate re-measurement request")
    parents = cal.parent_rows(parent_root)
    for case in selected:
        check_case(parent_root, by_id[case], parents)
    return {"plan_sha256": digest, "candidate_root": str(parent_root),
            "cases": {case: by_id[case] for case in selected}}
