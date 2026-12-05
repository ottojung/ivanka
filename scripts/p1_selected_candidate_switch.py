"""Plan a new coherent candidate on the exact witnessed selection.

Preserve the prior spec and all rival lane descriptors. Never reuse a prior
candidate's terminal observations merely because native contigs are identical.
This is preparation only: validate exact build journals and portable pins,
then the guarded runner independently verifies image layers and live
admission before each arm.
"""
import argparse
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from scripts import p1_selected_queue as q  # noqa: E402
from benchmarks.expanded import calibration_readback as calibration  # noqa: E402
from benchmarks.expanded import p1_selected_readback as rb  # noqa: E402
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402


def ordered(cases, priority):
    q.require(len(cases)==len(set(cases)) and len(priority)==len(set(priority))
              and set(priority)<=set(cases), "invalid candidate priority roster")
    return [*priority, *sorted(set(cases)-set(priority))]


def chunks(cases, size):
    for i in range(0,len(cases),size):
        yield cases[i:i+size]


def candidate(receipt_path, receipt_pin, runner_path, runner_pin, *,
              portable_plan_path, portable_plan_pin):
    doc=q.pinned(receipt_path,receipt_pin)
    q.require(doc["schema"]==runner.PORTABLE_POSTBUILD_SCHEMA
              and doc["build_executed"] is True and doc["image_identity_verified"] is True
              and doc["image_digest"]==doc["portable_image"]
              and re.fullmatch(r"[0-9a-f]{64}",doc["image_digest"])
              and re.fullmatch(r"[0-9a-f]{40}",doc["source_commit"]),
              "not a pinned completed portable candidate receipt")
    plan=q.pinned(portable_plan_path,portable_plan_pin)
    runner.verify_portable_plan(plan)
    q.require(doc["prebuild_plan_sha256"]==portable_plan_pin,
              "candidate receipt prebuild plan differs")
    rows=[row for row in plan["candidates"] if row["source_commit"]==doc["source_commit"]]
    q.require(len(rows)==1,"candidate not uniquely planned")
    row=rows[0]
    q.require(all(doc[k]==row[k] for k in ("native_binary_sha256",
              "portable_binary_sha256","portable_binary_path")),
              "candidate portable receipt differs")
    runner.verify_portable_binary(row["portable_binary_path"],row["source_commit"],plan=plan)
    ref=doc["copy_overlay_result"]
    runner.verify_copy_overlay_result(ref["path"],expected_sha=ref["sha256"],
        expected_plan_sha=ref["plan_sha256"],expected_image=doc["image_digest"],
        expected_labels=runner.expected_portable_labels(row))
    r=Path(runner_path)
    q.require(r.is_absolute() and r.resolve()==r and r.is_file()
              and q.core.sha(r)==runner_pin,"candidate launcher drift")
    return {"tool":"ivanka","source":doc["source_commit"],"image":doc["image_digest"],
            "runner_path":str(r),"runner_sha256":runner_pin,
            "receipt_path":str(receipt_path),"receipt_sha256":receipt_pin}


def plan(prior, inv, contract, owner, original_priority=(), replacement_priority=()):
    q.require(prior["schema"]==rb.SCHEMA and prior["qualification_claim"] is False,
              "invalid prior selected-readback specification")
    q.require(inv["schema"]==q.selected.SCHEMA and inv["all_witnessed"] is True
              and inv["cohort_adopted"] is False, "invalid witnessed inventory")
    q.require(contract["source"]!=prior["candidate_source"]
              and contract["image"]!=prior["candidate_image"],
              "new candidate must have distinct source and image")
    q.require(re.fullmatch(r"[a-zA-Z0-9_-]+",owner) is not None,"invalid successor owner")
    rivals=set(q.selected.comparator_contracts())
    old_owners=set()
    retained=[]
    for lane in prior["lanes"]:
        doc=q.pinned(lane["plan_path"],lane["plan_sha256"])
        q.require(doc["inventory_path"]==prior["inventory_path"]
                  and doc["inventory_sha256"]==prior["inventory_sha256"],"lane inventory differs")
        q.validate(doc,inv)
        q.require(doc["owner"] not in old_owners,"duplicate prior lane owner")
        old_owners.add(doc["owner"])
        tools={b["tool"] for b in doc["batches"]}
        if tools=={"ivanka"}:
            q.require(all(b["source"]==prior["candidate_source"] and b["image"]==prior["candidate_image"]
                          for b in doc["batches"]),"mixed prior candidate image")
        else:
            q.require(tools<=rivals,"mixed candidate and rival lane")
            retained.append(lane)
    calibration_reports=[]
    for report in prior["calibration_readbacks"]:
        doc=q.pinned(report["path"],report["sha256"])
        q.require(doc["schema"]==calibration.SCHEMA,"unknown calibration readback")
        if doc["tool"]=="ivanka":
            q.require(all(r["source_commit"]==prior["candidate_source"]
                          and r["image"]==prior["candidate_image"] for r in doc["records"]),
                      "mixed prior candidate calibration")
        else:
            q.require(doc["tool"] in rivals,"nonqualifying calibration tool")
            calibration_reports.append(report)
    originals=ordered(inv["original_candidate_cases"],list(original_priority))
    replacements={r["case"]:r for r in inv["replacement_candidate_cases"]}
    q.require(len(replacements)==len(inv["replacement_candidate_cases"])
              and len({r["parent"] for r in replacements.values()})==len(replacements),
              "duplicate replacement")
    q.require(not set(originals)&{r["parent"] for r in replacements.values()},
              "original/replacement parent overlap")
    replacement=ordered(list(replacements),list(replacement_priority))
    base={"schema":q.SCHEMA,"qualification_claim":False,
          "inventory_path":prior["inventory_path"],"inventory_sha256":prior["inventory_sha256"],
          "slots":1,"admission_wait_seconds":1800}
    original={"owner":owner+"-original",**base,"batches":[
        {**contract,"kind":"original","cases":cs} for cs in chunks(originals,8)]}
    groups={}
    for case in replacement:
        row=replacements[case]
        groups.setdefault((row["plan_path"],row["plan_sha256"]),[]).append(case)
    repl={"owner":owner+"-replacement",**base,"batches":[
        {**contract,"kind":"replacement","plan_path":path,"plan_sha256":pin,"cases":cs}
        for (path,pin),cases in groups.items() for cs in chunks(cases,4)]}
    for lane in (original,repl):
        q.require(lane["owner"] not in old_owners,"successor owner collision")
        q.validate(lane,inv)
    spec={**prior,"candidate_source":contract["source"],"candidate_image":contract["image"],
          "original_batches":[],"calibration_readbacks":calibration_reports,"lanes":retained}
    return spec,original,repl


def write_prepared(out,spec,original,replacement):
    q.require(out.is_absolute() and out.resolve()==out and not out.exists(),
              "new candidate switch requires fresh evidence root")
    out.mkdir(mode=0o700)
    for label,doc in (("original",original),("replacement",replacement)):
        path=out/(label+"-plan.json")
        resource_pool._create(path,doc)
        spec["lanes"].append({"plan_path":str(path),"plan_sha256":q.core.sha(path),
                              "out":str(out/(label+"-queue"))})
    p=out/"selected-readback-spec.json"
    resource_pool._create(p,spec)
    return q.core.sha(p)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior-spec",type=Path,required=True)
    p.add_argument("--prior-spec-sha256",required=True)
    p.add_argument("--runner",type=Path,required=True)
    p.add_argument("--runner-sha256",required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--receipt-sha256",required=True)
    p.add_argument("--portable-plan",type=Path,required=True)
    p.add_argument("--portable-plan-sha256",required=True)
    p.add_argument("--owner",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--priority-original",default="")
    p.add_argument("--priority-replacement",default="")
    a=p.parse_args()
    prior=q.pinned(a.prior_spec,a.prior_spec_sha256)
    inv=q.pinned(prior["inventory_path"],prior["inventory_sha256"])
    contract=candidate(a.receipt,a.receipt_sha256,a.runner,a.runner_sha256,
        portable_plan_path=a.portable_plan,portable_plan_pin=a.portable_plan_sha256)
    spec,original,replacement=plan(prior,inv,contract,a.owner,
        [x for x in a.priority_original.split(",") if x],
        [x for x in a.priority_replacement.split(",") if x])
    pin=write_prepared(a.out,spec,original,replacement)
    from benchmarks.assembler_bench.version_publication import register_if_installed
    register_if_installed("selected",a.out/"selected-readback-spec.json",pin,preferred=True)
    print("CANDIDATE_SWITCH_PREPARED_ONLY",sum(len(b["cases"]) for b in original["batches"]),
          sum(len(b["cases"]) for b in replacement["batches"]),pin,flush=True)


if __name__=="__main__":
    main()
