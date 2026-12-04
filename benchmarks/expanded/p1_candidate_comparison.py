"""Compare independently verified P1 readbacks, never a mixed-version gate.

The two input matrices and summaries must be explicitly pinned. Their
original readback must have been authenticated by p1_synthetic_readback.
Only matched input identities and unchanged frozen rivals may be compared.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from benchmarks.weighted_alignment import ROSTER, covered_arm
from .gate_metrics import successful
from .p1_full464_controller import PINS

SCHEMA = "ivanka.p1.matched-candidate-diagnostic.v1"
READBACK = "ivanka.p1.guarded-synthetic-readback.v1"
REVISION = "covered_unweighted_p1_v1"
SHA = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")


def pinned(path, digest):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not SHA.fullmatch(digest):
        raise ValueError("missing or invalid readback pin")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("readback pin differs")
    return data


def index(rows, summary):
    source, image = summary["candidate_source_commit"], summary["candidate_image"]
    if (summary["schema"] != READBACK or summary["alignment_revision"] != REVISION
            or not COMMIT.fullmatch(source) or not SHA.fullmatch(image)
            or summary["cohort_sha256"] != PINS["cohort.json"]
            or summary["frozen_results_sha256"] != PINS["phase-synthetic464/results.jsonl"]
            or summary["release_qualified"] is not False):
        raise ValueError("unexpected readback identity")
    found = {}
    for row in rows:
        name, arms, provenance = row["id"], row["results"], row["provenance"]
        if (name in found or row["cohort"] != "synthetic"
                or not SHA.fullmatch(row["input_sha256"])
                or provenance["candidate_image"] != image
                or provenance["candidate_source_commit"] != source
                or provenance["frozen_results_sha256"] != summary["frozen_results_sha256"]
                or provenance["original_arms_rerun"] is not False
                or set(arms) != set(ROSTER) or arms["ivanka"]["sha256"] != image):
            raise ValueError("readback row identity differs")
        found[name] = row
    if (len(found) != summary["attempted"]
            or sum(r["results"]["ivanka"]["status"] == "success" for r in rows) != summary["successful"]
            or len(set(summary["remaining"])) != len(summary["remaining"])
            or set(found) & set(summary["remaining"])
            or len(found) + len(summary["remaining"]) != 464
            or summary["all_attempted"] != (not summary["remaining"])):
        raise ValueError("readback roster differs")
    return found


def load(root, matrix_sha, summary_sha):
    root = Path(root)
    rows = [json.loads(line) for line in pinned(root/"matrix.jsonl", matrix_sha).splitlines() if line]
    summary = json.loads(pinned(root/"summary.json", summary_sha))
    return index(rows, summary), {
        "candidate_source_commit": summary["candidate_source_commit"],
        "candidate_image": summary["candidate_image"],
        "matrix_sha256": matrix_sha, "summary_sha256": summary_sha,
        "attempted": summary["attempted"],
        "roster": sorted(set(summary["remaining"]) | {r["id"] for r in rows}),
    }


def measured(arm):
    arm = covered_arm(arm, "synthetic")
    if not successful(arm):
        return None
    if not 0 <= arm["score"] <= 10000:
        raise ValueError("covered P1 score out of range")
    return arm["score"]


def compare(current, incumbent):
    rows = []
    for name in sorted(set(current) | set(incumbent)):
        a, b = current.get(name), incumbent.get(name)
        if a is None or b is None:
            rows.append({"id": name, "status": "current_missing" if a is None else "incumbent_missing"})
            continue
        if (any(a[k] != b[k] for k in ("input_sha256", "family", "truth_validation"))
                or {k:v for k,v in a["results"].items() if k != "ivanka"}
                != {k:v for k,v in b["results"].items() if k != "ivanka"}):
            raise ValueError("matched input or frozen rivals differ: " + name)
        x, y = (measured(r["results"]["ivanka"]) for r in (a,b))
        row = {"id": name, "family": a["family"], "current_score": x, "incumbent_score": y}
        if x is None or y is None:
            row["status"] = "both_unavailable" if x is None and y is None else (
                "current_unavailable" if x is None else "incumbent_unavailable")
        else:
            rivals = [v for k, arm in a["results"].items() if k != "ivanka"
                      and (v := measured(arm)) is not None]
            best = max(rivals) if rivals else None
            row.update(status="paired", delta=x-y, best_available_rival=best,
                       current_floor=None if best is None else 10*x >= 9*best,
                       incumbent_floor=None if best is None else 10*y >= 9*best)
        rows.append(row)
    pairs = [r for r in rows if r["status"] == "paired"]
    deltas = [r["delta"] for r in pairs]
    from collections import Counter
    return {"schema": SCHEMA, "status_counts": dict(Counter(r["status"] for r in rows)),
            "paired": len(pairs), "wins": sum(d>0 for d in deltas),
            "losses": sum(d<0 for d in deltas), "ties": sum(d==0 for d in deltas),
            "mean_delta": math.fsum(deltas)/len(deltas) if deltas else None,
            "new_floor_passes": sum(r["current_floor"] is True and r["incumbent_floor"] is False for r in pairs),
            "new_floor_failures": sum(r["current_floor"] is False and r["incumbent_floor"] is True for r in pairs),
            "qualification_claim": False, "promotion_claim": False, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ("current", "incumbent"):
        parser.add_argument("--"+side, type=Path, required=True)
        for kind in ("matrix", "summary"):
            parser.add_argument(f"--{side}-{kind}-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    cur, cp = load(a.current,a.current_matrix_sha256,a.current_summary_sha256)
    old, op = load(a.incumbent,a.incumbent_matrix_sha256,a.incumbent_summary_sha256)
    if cp.pop("roster") != op.pop("roster"):
        raise ValueError("readback cohort rosters differ")
    if cp["candidate_image"] == op["candidate_image"] or cp["candidate_source_commit"] == op["candidate_source_commit"]:
        raise ValueError("two distinct candidate sources and images required")
    report = compare(cur,old)
    report.update(current=cp,incumbent=op)
    with a.out.open("x") as f:
        json.dump(report,f,sort_keys=True,indent=2); f.write("\n")
    print("P1_MATCHED",report["paired"],"wins",report["wins"],"losses",report["losses"],"ties",report["ties"])


if __name__ == "__main__":
    main()
