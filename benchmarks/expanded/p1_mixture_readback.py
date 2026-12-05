"""Versioned post-execution projection. Original MAX evidence stays immutable.

Call only after original execution/input/image verification. Related synthetic
rows use the count profile; unavailable mixture evidence is never a MAX score.
"""
import copy
import json
from pathlib import Path

from benchmarks import mixture_alignment as m
from benchmarks.compressed_tables import TableError
from benchmarks.weighted_alignment import covered_arm
from .p1_full464_controller import DEFAULT_DATA, PINS, input_fingerprint, sha256

FROZEN = Path("/workspace/micall-frozen-seven-20261117/phase-synthetic464")
ORIGIN = m.REVISION


def original_data():
    root=Path(DEFAULT_DATA)
    p=root/"cohort.json"
    if sha256(p)!=PINS["cohort.json"]:
        raise ValueError("canonical cohort drift")
    return root,{x["id"]:x["sha256"] for x in json.loads(p.read_bytes())["cases"]}


def project_rows(rows, *, inventory=None):
    """Return derived covered rows; do not mutate terminal evidence."""
    if not any(isinstance(r,dict) and r.get("cohort")=="synthetic"
               and r.get("family") in m.RELATED for r in rows):
        return copy.deepcopy(rows)
    root,known=original_data()
    choices={r["parent"]:r for r in (inventory or {}).get("replacement_candidate_cases",[])}
    result=[]
    for row in rows:
        if not isinstance(row,dict) or row.get("cohort")!="synthetic" or row.get("family") not in m.RELATED:
            result.append(copy.deepcopy(row))
            continue
        name=row["id"]
        replacement=row.get("selected_input")
        if replacement:
            choice=choices[name]
            if replacement!=choice["case"] or row["input_sha256"]!=choice["input_sha256"]:
                raise ValueError("replacement input drift")
            data=Path(choice["candidate_root"])/replacement
            hashes=choice["candidate_sha256"]
        else:
            data=root/name
            hashes=known[name]
            if row["input_sha256"]!=input_fingerprint(hashes):
                raise ValueError("original input drift")
        manifest=json.loads((data/"manifest.json").read_bytes())
        if manifest["sha256"]!=hashes:
            raise ValueError("mixture manifest drift")
        truth=data/manifest["hidden_truth_file"]
        if not m.related(manifest,truth):
            raise ValueError("related family differs")
        arms={}
        for tool,arm in row["results"].items():
            old=covered_arm(arm,"synthetic")
            if old.get("status") not in ("success","alignment_unavailable"):
                arms[tool]=old
                continue
            # Original rivals are immutable frozen execution records. The
            # selected candidate and replacements use the verified mount.
            mounts=[x.removesuffix(":/results:rw") for x in old.get("argv",[])
                    if x.endswith(":/results:rw")]
            folder=FROZEN/name/tool if not replacement and tool!="ivanka" else (
                Path(mounts[0]) if len(mounts)==1 else None)
            new={**old,"score_origin":ORIGIN,"historical_max_score":old.get("score")}
            new.pop("per_truth",None)
            try:
                if old["status"]!="success" or folder is None:
                    raise ValueError("covered source unavailable")
                pin=old["final_dominant"]["conseq_csv_sha256"]
                uncovered=(old.get("uncovered_alignment") or {}).get("uncovered",{}).get("output_sha256")
                sealed=folder/"terminal_evidence.json"
                outputs={}
                if sealed.is_file():
                    if sha256(sealed)!=(folder/"terminal_evidence.json.sha256").read_text().strip():
                        raise ValueError("terminal seal drift")
                    evidence=json.loads(sealed.read_bytes())
                    outputs=evidence["metrics"]["outputs"]
                    if outputs["conseq.csv"]["sha256"]!=pin:
                        raise ValueError("terminal covered binding differs")
                proof=m.evaluate(folder,manifest,truth,covered_pin=pin,uncovered_pin=uncovered,
                                 nuc_pin=outputs.get("nuc.csv",{}).get("sha256"),
                                 insertion_pin=outputs.get("insertions.csv",{}).get("sha256"))
                new.update(score=proof["covered"]["score"],mixture_alignment=proof)
            except (OSError, ValueError, KeyError, TypeError, TableError) as exc:
                new.update(status="alignment_unavailable",execution_status="success",score=None,
                           alignment_unavailable=str(exc)[:200])
            arms[tool]=new
        result.append({**copy.deepcopy(row),"alignment_revision":ORIGIN,"results":arms})
    return result
