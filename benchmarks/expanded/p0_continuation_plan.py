"""Read-only exact physical continuation after a natural local campaign drain."""
import argparse
import json
from pathlib import Path

from .p0_physical_evidence import ROSTER, batch_rows, campaign_batches, read_json
from .p1_full464_controller import sha256
from .gate_metrics import successful

SCHEMA = "ivanka.p0.drained-continuation.v1"
PREFIX = "physical-canary-"


def collect(root, *, campaign_sha, summary_sha, image, commit, target):
    """Keep authenticated terminal successes and failures separate from unlaunched cases."""
    root = Path(root)
    if root.resolve() != root or not root.is_dir():
        raise ValueError("campaign root must be canonical")
    manifest = root / "campaign.json"
    summary = root / "controller-summary.json"
    if (manifest.is_symlink() or summary.is_symlink()
            or sha256(manifest) != campaign_sha or sha256(summary) != summary_sha):
        raise ValueError("campaign or summary digest differs")
    batches = campaign_batches(root, campaign_sha, image, commit)
    case_list = read_json(manifest)["explicit_case_list"]
    controller = read_json(summary)["controllers"]
    if (len(controller) != len(case_list)
            or [r["case"] for r in controller] != case_list):
        raise ValueError("controller summary roster differs")
    if (not target or len(set(target)) != len(target)
            or not set(target) <= {PREFIX + a for a in ROSTER}
            or not set(case_list) <= set(target)):
        raise ValueError("target must contain exact original physical roster")
    terminals = {}
    for b in batches:
        rows = list(batch_rows(b, image, commit))
        if len(rows) != 1:
            raise ValueError("expected terminal singleton")
        alias, fingerprint, arm = rows[0]
        case = PREFIX + alias
        if case in terminals:
            raise ValueError("duplicate terminal case")
        terminals[case] = {"case": case, "input_sha256": fingerprint,
                          "batch": str(b), "ledger_sha256": sha256(b/"results.jsonl"),
                          "success": successful(arm), "status": arm["status"]}
    completed, failed, unlaunched, blocked = [], [], [], []
    for row in controller:
        case = row["case"]
        if case in terminals:
            if row["status"] != "controller_terminal" or row.get("evidence_root") != str(root/case/"result"):
                raise ValueError("terminal controller provenance differs")
            entry = terminals.pop(case)
            (completed if entry["success"] else failed).append(entry)
        elif row["status"] == "not_launched_after_local_drain":
            # No case directory, not even a preflight receipt, may be hidden
            # under a supposedly never-launched controller entry.
            if (root/case).exists() or (root/case).is_symlink():
                raise ValueError("unlaunched case has filesystem evidence")
            unlaunched.append(case)
        else:
            blocked.append({"case": case, "status": row["status"]})
    if terminals:
        raise ValueError("terminal receipt missing controller row")
    new_cases = [case for case in target if case not in case_list]
    if sha256(manifest) != campaign_sha or sha256(summary) != summary_sha:
        raise ValueError("campaign changed during readback")
    return {"schema": SCHEMA, "campaign": str(root), "campaign_sha256": campaign_sha,
            "controller_summary_sha256": summary_sha, "candidate_image": image,
            "candidate_source_commit": commit, "target": list(target),
            "successful": completed, "failed_requires_review": failed,
            "blocked_requires_review": blocked, "never_launched": unlaunched,
            "new_cases": new_cases, "ordered_cases": unlaunched + new_cases,
            "qualification_claim": False, "launch_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("campaign", "out"):
        p.add_argument("--"+name, type=Path, required=True)
    for name in ("campaign-sha256", "summary-sha256", "image", "commit"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    # Preserve the original experimental order, then append the rest of the
    # fixed 198-case physical roster in deterministic alias order.
    previous = read_json(a.campaign/"campaign.json")["explicit_case_list"]
    target = previous + [PREFIX+x for x in sorted(ROSTER) if PREFIX+x not in previous]
    report = collect(a.campaign,campaign_sha=a.campaign_sha256,summary_sha=a.summary_sha256,
                     image=a.image,commit=a.commit,target=target)
    with a.out.open("x") as f:
        json.dump(report,f,sort_keys=True,indent=2); f.write("\n")
    print("P0_CONTINUATION",len(report["successful"]),len(report["failed_requires_review"]),
          len(report["blocked_requires_review"]),len(report["ordered_cases"]))


if __name__ == "__main__":
    main()
