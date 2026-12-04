"""Review an exact same-image retry after a proven synthetic identity loss.

Both terminal receipts remain immutable. This diagnostic never replaces an
arm in a qualification matrix or interprets later success as proof of the
historical failure's cause. All inputs are checked by the ordinary readback.
"""
import argparse
import json
from pathlib import Path
import re

from . import p1_synthetic_readback as rb
from .p1_full464_controller import DEFAULT_DATA, DEFAULT_FROZEN, PINS, sha256
from .p1_synthetic_cohort import terminal_cid

SCHEMA = "ivanka.p1.identity-retry-proposal.v1"
REVIEW = "ivanka.p1.identity-retry-reviewed-diagnostic.v1"
SHA = re.compile(r"[0-9a-f]{64}")


def pinned_file(path, digest):
    path = Path(path)
    if (path.is_symlink() or not path.is_file() or not SHA.fullmatch(digest)
            or sha256(path) != digest):
        raise ValueError("retry evidence pin differs")
    return path


def known_inputs(data, frozen):
    path = Path(data) / "cohort.json"
    if sha256(path) != PINS["cohort.json"] or sha256(frozen) != PINS["phase-synthetic464/results.jsonl"]:
        raise ValueError("canonical cohort or frozen matrix differs")
    known = {r["id"]: r["sha256"] for r in rb.read(path)["cases"]}
    if len(known) != 464:
        raise ValueError("canonical roster differs")
    return known


def singleton(batch, source, image, known, data, *, frozen_hash):
    batch = Path(batch).resolve(strict=True)
    if not (batch/"summary.json").is_file() or (batch/"summary.json").is_symlink():
        raise ValueError("retry requires a terminal singleton summary")
    rows = rb.validate_batch(batch,source,image,known,frozen_hash)
    if len(rows) != 1:
        raise ValueError("retry requires one exact case")
    row = rows[0]
    if rb.read(batch/"prepared_manifest.json")["explicit_case_list"] != [row["case_id"]]:
        raise ValueError("retry batch must select one case")
    folder = batch/row["case_id"]
    if any(p.is_symlink() or not p.is_file() for p in
           (folder/"terminal_evidence.json",folder/"terminal_evidence.json.sha256")):
        raise ValueError("retry requires a sealed terminal receipt")
    verified = rb.verify_row(batch,row,source,image,data,known[row["case_id"]])
    receipt = rb.read(folder/"terminal_evidence.json")
    if receipt.get("sealed") is not True:
        raise ValueError("retry terminal evidence not sealed")
    return row, verified, {"case": row["case_id"], "input_sha256": row["input_sha256"],
        "batch": str(batch), "case_sha256": sha256(folder/"case.json"),
        "terminal_sha256": sha256(folder/"terminal_evidence.json"),
        "ledger_sha256": sha256(batch/"results.jsonl"), "cid": terminal_cid(row)}


def identity_loss(row, arm):
    guard = row["guard"]
    return (guard.get("status") == "fail_closed" and arm.get("status") == "failed"
            and arm.get("error") == "identity_lost"
            and arm.get("guard_error") == "identity_lost"
            and all(arm.get(k) is None for k in ("score","exit_code","returncode","guard_teardown_error"))
            and arm.get("per_truth") == {})


def proposal(batch, source, image, *, data=DEFAULT_DATA, frozen=DEFAULT_FROZEN):
    known = known_inputs(data,frozen)
    frozen_hash = PINS["phase-synthetic464/results.jsonl"]
    row, arm, proof = singleton(batch,source,image,known,data,frozen_hash=frozen_hash)
    if not identity_loss(row,arm):
        raise ValueError("original is not a verified identity loss")
    return {"schema":SCHEMA,"source":source,"image":image,
            "cohort_sha256":PINS["cohort.json"],"frozen_results_sha256":frozen_hash,
            "original":{**proof,"reason":"identity_lost"},
            "qualification_claim":False}


def review(path, pin, retry, retry_pin, reviewer, *, data=DEFAULT_DATA, frozen=DEFAULT_FROZEN):
    if not isinstance(reviewer,str) or not reviewer.strip():
        raise ValueError("explicit reviewer required")
    doc = rb.read(pinned_file(path,pin))
    if doc.get("schema") != SCHEMA:
        raise ValueError("unknown retry proposal")
    old = doc["original"]
    actual = proposal(old["batch"],doc["source"],doc["image"],data=data,frozen=frozen)
    if actual != doc:
        raise ValueError("original failure proof differs")
    retry = Path(retry).resolve(strict=True)
    pinned_file(retry/"results.jsonl",retry_pin)
    known = known_inputs(data,frozen)
    row, arm, proof = singleton(retry,doc["source"],doc["image"],known,data,
                               frozen_hash=doc["frozen_results_sha256"])
    if (proof["case"] != old["case"] or proof["input_sha256"] != old["input_sha256"]
            or proof["cid"] == old["cid"] or proof["batch"] == old["batch"]
            or proof["ledger_sha256"] != retry_pin):
        raise ValueError("retry is not a fresh same-input attempt")
    return {"schema":REVIEW,"proposal_sha256":pin,"reviewer":reviewer.strip(),
            "source":doc["source"],"image":doc["image"],"original":old,
            "retry":{**proof,"status":arm["status"],"score":arm.get("score"),"error":arm.get("error")},
            "successful_reexecution":arm["status"]=="success",
            "historical_cause_proven":False,"qualification_claim":False,
            "matrix_replaced":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    p=commands.add_parser("propose")
    p.add_argument("--batch",type=Path,required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--image",required=True)
    p=commands.add_parser("review")
    p.add_argument("--proposal",type=Path,required=True)
    p.add_argument("--proposal-sha256",required=True)
    p.add_argument("--retry",type=Path,required=True)
    p.add_argument("--retry-ledger-sha256",required=True)
    p.add_argument("--reviewer",required=True)
    for p in commands.choices.values():
        p.add_argument("--data",type=Path,default=Path(DEFAULT_DATA))
        p.add_argument("--frozen",type=Path,default=Path(DEFAULT_FROZEN))
        p.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    if a.command=="propose":
        doc=proposal(a.batch,a.source,a.image,data=a.data,frozen=a.frozen)
    else:
        doc=review(a.proposal,a.proposal_sha256,a.retry,a.retry_ledger_sha256,a.reviewer,
                   data=a.data,frozen=a.frozen)
    with a.out.open("x") as f:
        json.dump(doc,f,sort_keys=True,indent=2); f.write("\n")
    print(a.command,sha256(a.out),doc.get("successful_reexecution"))


if __name__=="__main__":
    main()
