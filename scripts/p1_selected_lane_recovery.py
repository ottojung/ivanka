"""Prepare a new lane for a proven never-launched suffix of a stopped lane.

No auto-retries, no changes to the old lane or scientific outcomes. A stopped
batch may contain real terminal measurements, which remain independently
verifiable and must not be re-executed. Unknown partial attempts block recovery.
"""
import argparse
import json
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(BASE),str(BASE/"benchmarks")]
from scripts import p1_selected_queue as queue  # noqa: E402
from scripts import p1_preflight_recovery_proof as preflight  # noqa: E402
from benchmarks.expanded import calibration_readback as calibration  # noqa: E402
from benchmarks.expanded import p1_synthetic_readback as original  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402

SCHEMA="ivanka.p1.selected-lane-recovery.v1"


def require(ok,why):
    if not ok:
        raise ValueError(why)


def absent(path):
    return not path.exists() and not path.is_symlink()


def safe_unlaunched(row,home):
    """Accept only controller-classified no-dispatch with no attempt directory."""
    status=row["status"]
    if status in ("not_launched_after_failure","not_launched_after_local_drain",
                  "not_launched_after_infrastructure_error","admission_wait_expired"):
        return absent(home) and not row.get("deferred_attempts")
    if status=="global_preflight_refused":
        # The only permitted recovery is a known campaign-wide --check
        # refusal, before a request, grant or execution preparation.
        return (home.is_dir() and not home.is_symlink()
                and {p.name for p in home.iterdir()}=={"controller.log"}
                and queue.core.global_preflight_refusal(home/"controller.log")
                ==row.get("global_preflight_reason")
                and row.get("global_preflight_reason") in queue.core.GLOBAL_PREFLIGHT_ERRORS)
    return False


def verify_prefix(doc,b,path,index):
    c=json.loads((path/"campaign.json").read_bytes())
    require(c["owner"]==f'{doc["owner"]}-{index:04d}' and c["armed"] is True
            and c["explicit_case_list"]==b["cases"]
            and c["candidate_source_commit"]==b["source"]
            and c["candidate_image"]==b["image"]
            and c["receipt_sha256"]==b["receipt_sha256"]
            and c["runner_sha256"]==b["runner_sha256"],"stopped campaign identity differs")
    rows=json.loads((path/"controller-summary.json").read_bytes())["controllers"]
    require([r["case"] for r in rows]==b["cases"],"stopped campaign roster differs")
    measured=[];deferred=[];refusals=[]
    for row in rows:
        case=row["case"]
        if row["status"]=="controller_terminal":
            require(not deferred,"terminal execution after deferred suffix")
            result=Path(row["evidence_root"])
            require(result.resolve()==result and result.parent.is_relative_to(path/case)
                    and queue.core.terminal_summary_valid(result,case),
                    "terminal controller path or summary differs")
            measured.append(row)
        else:
            if row["status"] == "preflight_refused":
                refusals.append(preflight.proof(row,path/case,doc=doc,batch=b,
                                               index=index,campaign=c))
            else:
                require(safe_unlaunched(row,path/case),
                        f"{case}: ambiguous or started attempt; explicit recovery required")
            deferred.append(case)
    require(deferred,"no deferred suffix")
    if b["kind"]=="original":
        batches=[r["evidence_root"] for r in measured]
        records,_=original.collect(batches,b["source"],b["image"],evaluate=False)
        require({r["id"] for r in records}=={r["case"] for r in measured},
                "prior original terminal readback differs")
        report={"original_batches":batches,"calibration_readback":None}
    else:
        r=calibration.collect(path,campaign_sha=queue.core.sha(path/"campaign.json"),
            plan_path=Path(b["plan_path"]),plan_sha=b["plan_sha256"],
            parent_root=Path(original.DEFAULT_DATA),tool=b["tool"],source=b["source"],
            image=b["image"],receipt_sha=b["receipt_sha256"])
        require(set(r["pending"])==set(deferred) and
                {x["case"] for x in r["records"]}=={x["case"] for x in measured},
                "prior calibration terminal readback differs")
        report={"original_batches":[],"calibration_readback":r}
    if refusals:
        report["verified_preflight_refusals"]=refusals
    return deferred,report


def prepare(doc,root,pin,new_owner,*,verify=verify_prefix):
    require(doc["owner"]!=new_owner,"new recovery owner required")
    binding=json.loads((root/"lane.json").read_bytes())
    require(binding=={"schema":queue.SCHEMA,"plan_sha256":pin,"owner":doc["owner"],
                      "qualification_claim":False},"lane identity differs")
    # Lock is held by a live lane; never inspect an active writer as stopped.
    with resource_pool.locked(root/"lane.lock",blocking=False):
        for i,b in enumerate(doc["batches"]):
            p=root/f"batch-{i:04d}"
            receipt=root/f"receipt-{i:04d}.json"
            if receipt.is_file():
                r=json.loads(receipt.read_bytes())
                require(r=={"schema":queue.RECEIPT,"plan_sha256":pin,"batch":i,
                    "readback_sha256":queue.core.sha(root/f"readback-{i:04d}.json"),
                    "summary_sha256":queue.core.sha(p/"controller-summary.json"),
                    "campaign_sha256":queue.core.sha(p/"campaign.json"),
                    "qualification_claim":False},"prior lane receipt drift")
                continue
            require(all(absent(root/f"batch-{j:04d}") and absent(root/f"receipt-{j:04d}.json")
                        for j in range(i+1,len(doc["batches"]))),"non-prefix execution evidence")
            if absent(p):
                deferred=b["cases"];report={"original_batches":[],"calibration_readback":None}
                summary_sha=None
            else:
                deferred,report=verify(doc,b,p,i)
                summary_sha=queue.core.sha(p/"controller-summary.json")
            successor={**doc,"owner":new_owner,"batches":[{**b,"cases":deferred},
                                                        *doc["batches"][i+1:]],
                       "recovery":{"schema":SCHEMA,"prior_plan_sha256":pin,
                                   "prior_lane":str(root),"stopped_batch":i,
                                   "controller_summary_sha256":summary_sha}}
            return successor,report
    raise ValueError("lane already complete")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--lane",type=Path,required=True)
    p.add_argument("--new-owner",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    doc=queue.pinned(a.plan,a.plan_sha256)
    inv=queue.pinned(doc["inventory_path"],doc["inventory_sha256"])
    queue.validate(doc,inv)
    next_doc,report=prepare(doc,a.lane,a.plan_sha256,a.new_owner)
    seen=queue.validate(next_doc,inv)
    a.out.mkdir(mode=0o700)
    resource_pool._create(a.out/"successor-plan.json",next_doc)
    resource_pool._create(a.out/"prior-measured-prefix.json",report)
    print("RECOVERY_PREPARED_ONLY",len(seen),
          queue.core.sha(a.out/"successor-plan.json"),flush=True)


if __name__=="__main__":
    main()
