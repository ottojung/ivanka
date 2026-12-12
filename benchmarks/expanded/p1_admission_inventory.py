"""Combine pinned admission audits without silently adopting calibrated inputs.

The result is a proposed source-bound selection, NOT a new validated cohort
or a P1 pass. Original successful witnesses always win over replacements.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from .p1_admission import AdmissionRegistry, METHOD, WITNESS_ROSTER, SHA, digest, meets
from .p1_full464_controller import input_fingerprint
from .calibration_execution import TRUTH, MATES, PARENT, parent_rows
from .calibration_readback import SCHEMA as READBACK_SCHEMA

SCHEMA = "ivanka.p1.admission-selection.v1"


def hash_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing regular readback file")
    return digest(path.read_bytes())


def read_pinned(path, expected):
    path = Path(path)
    data = path.read_bytes()
    if path.is_symlink() or digest(data) != expected:
        raise ValueError("readback digest differs")
    return json.loads(data)


def replacement(record, original, parent_hashes):
    """Validate witness counts, exact truth and distinct candidate read identity."""
    if record.get("status") != "verified":
        return None
    a = record["admission"]
    hashes = record["candidate_sha256"]
    tool = record["tool"]
    if (a["method"] != METHOD or tool not in WITNESS_ROSTER
            or a["truth_panel"] != original["truth_panel"]
            or a["truth_file_sha256"] != original["truth_file_sha256"]
            or a["output_sha256"] != record["covered_output_sha256"]
            or set(hashes) != {TRUTH, *MATES}
            or hashes[TRUTH] != parent_hashes[TRUTH]
            or any(hashes[m] == parent_hashes[m] for m in MATES)
            or not all(SHA.fullmatch(v) for v in hashes.values())
            or not all(SHA.fullmatch(record[k]) for k in
                       ("image","case_sha256","terminal_sha256","plan_sha256",
                        "candidate_manifest_sha256","covered_output_sha256"))):
        raise ValueError("calibration witness identity differs")
    truth_rows = a["truths"]
    if len(truth_rows) != len(original["truth_panel"]):
        raise ValueError("calibration witness truth roster differs")
    passes = True
    for p, t in zip(original["truth_panel"],truth_rows,strict=True):
        if t is None:
            passes = False
            continue
        if (t["length"] != p["length"] or t["truth_sha256"] != p["truth_sha256"]
                or not meets(t["length"],t["called"],t["matches"],t["columns"])
                or not SHA.fullmatch(t["consensus_sha256"])
                or not SHA.fullmatch(t["trace_sha256"])):
            raise ValueError("invalid calibrated truth witness")
    if a["pass"] is not passes or record["meets_admission"] is not passes:
        raise ValueError("calibration witness claim differs from counts")
    if not passes:
        return None
    if (type(record["depth"]) is not int or record["depth"] <= 0
            or record["case"] != f'{record["parent"]}-bg{record["depth"]}'):
        raise ValueError("invalid calibrated case recipe")
    identity = {}
    from . import calibration_rival as rivals
    if tool in rivals.PX_TOOLS:
        contract = rivals.verify_attested_identity(
            tool, record["image"], record["source_commit"],
            digest=record["px_identity"]["attestation_sha256"])
        if record["px_identity"] != rivals.px_witness_identity(contract):
            raise ValueError("PX replacement identity differs")
        identity = {"px_identity": record["px_identity"]}
    elif tool not in ("ivanka", *rivals.ORIGINAL_RIVALS):
        raise ValueError("unattested replacement comparator")
    return {**identity, "case": record["case"],"depth": record["depth"],
            "input_sha256": input_fingerprint(hashes), "sha256":hashes,
            "candidate_manifest_sha256":record["candidate_manifest_sha256"],
            "plan_sha256":record["plan_sha256"],"tool":tool,
            "image_sha256":record["image"],"output_sha256":a["output_sha256"],
            "case_sha256":record["case_sha256"],"terminal_sha256":record["terminal_sha256"],
            "evidence_root":record["evidence_root"],"truths":truth_rows}


def select(parent, original_path, original_sha, readbacks):
    """Select original or minimum-depth witnessed recipe without mixing data."""
    parents = parent_rows(Path(parent))
    registry = AdmissionRegistry(original_path, original_sha)
    if registry.cohort != PARENT or set(registry.cases) != set(parents):
        raise ValueError("original admission roster differs")
    candidates = {name: {} for name in parents}
    audited = {}
    for path, expected in readbacks:
        report = read_pinned(path,expected)
        if report["schema"] != READBACK_SCHEMA or report["tool"] not in WITNESS_ROSTER:
            raise ValueError("unknown calibrated readback (the candidate never witnesses)")
        audited[str(Path(path).resolve())] = expected
        for record in report["records"]:
            name = record["parent"]
            if (name not in parents or record["tool"] != report["tool"]
                    or record["plan_sha256"] != report["plan_sha256"]):
                raise ValueError("calibration readback source differs")
            w = replacement(record,registry.cases[name],parents[name])
            if w is None:
                continue
            key = (w["input_sha256"],w["tool"],w["image_sha256"])
            old = candidates[name].get(key)
            if old is not None and old != w:
                raise ValueError("conflicting duplicate calibration witness")
            candidates[name][key] = w
    rows = []
    for name, hashes in sorted(parents.items()):
        original = registry.cases[name]
        if (input_fingerprint(hashes) != original["input_sha256"]
                or hashes[TRUTH] != original["truth_file_sha256"]):
            raise ValueError("original witness does not bind parent")
        witnesses = sorted(t for t in original["witnesses"] if t in WITNESS_ROSTER)
        if witnesses:
            status, chosen = "original_witness",None
        elif candidates[name]:
            # Preserve the original case wherever possible; otherwise use the
            # smallest prespecified augmentation, not the highest Ivanka score.
            status, chosen = "replacement_witness",min(candidates[name].values(),
                key=lambda r:(r["depth"],r["input_sha256"],r["tool"],r["image_sha256"]))
        else:
            status, chosen = "outstanding",None
        rows.append({"parent":name,"parent_sha256":hashes,"status":status,
                     "original_witnesses":witnesses,
                     "replacement":chosen})
    counts = dict(Counter(r["status"] for r in rows))
    return {"schema":SCHEMA,"method":METHOD,"parent_cohort_sha256":PARENT,
            "original_admission_sha256":original_sha,"calibration_readback_sha256":audited,
            "counts":counts,"all_witnessed":not counts.get("outstanding"),
            "cohort_adopted":False,"p1_pass":False,"rows":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent",type=Path,required=True)
    p.add_argument("--original",type=Path,required=True)
    p.add_argument("--original-sha256",required=True)
    p.add_argument("--readback",nargs=2,action="append",default=[],metavar=("PATH","SHA256"))
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=select(a.parent,a.original,a.original_sha256,a.readback)
    with a.out.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2)
        f.write("\n")
    print("P1_ADMISSION_SELECTION",result["counts"],"cohort adopted",False)


if __name__=="__main__":
    main()
