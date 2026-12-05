"""Read-only operational observation of exact selected-input lanes.

A running service is not evidence of progress. Report sealed batches, actual
terminal controller files, and live claim identities separately. Never repair
claims, restart arms, or claim qualification.
"""
import argparse
import json
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from scripts import p1_selected_queue as queue  # noqa: E402
from scripts.benchmark_liveness_observer import read_previous, write_status  # noqa: E402
from benchmarks.assembler_bench.build_drain_claim import observe  # noqa: E402
from benchmarks.fail_closed_guard import heartbeat, proc, resource_pool  # noqa: E402
from benchmarks.fail_closed_guard.errors import GuardExceeded  # noqa: E402

SCHEMA = "ivanka.p1.selected-liveness.v1"
STALE = 45 * 60


def claim_owners(root):
    owners=[]
    table=proc.snapshot()
    for p in sorted(resource_pool._directory(root).glob("*.json")):
        try:
            row=json.loads(p.read_bytes())
            ident=row["controller"]
            try:
                live=heartbeat.identity(ident["pid"],table)==ident
            except GuardExceeded:
                live=False
            owners.append({"owner":row["lease_owner"],"controller_live":live})
        except (OSError,ValueError,KeyError,TypeError):
            # Missing or transitioning claim is not a live-owner assertion.
            continue
    return owners


def terminal_marker(root):
    """Read the one terminal marker for either supported service naming convention."""
    stem=root.name.removesuffix("-queue")
    paths=[root.with_name(stem+suffix) for suffix in ("-service-terminal","-terminal")]
    present=[p for p in paths if p.exists() or p.is_symlink()]
    queue.require(len(present)<=1,"ambiguous service terminal marker")
    if not present:
        return None
    path=present[0]
    queue.require(path.is_file() and not path.is_symlink(),"invalid service terminal marker")
    raw=path.read_text().strip()
    if raw=="maintenance-timeout":
        return raw
    queue.require(raw.isascii() and raw.isdecimal() and len(raw)<=3,
                  "invalid service return code")
    return int(raw)


def lane_status(doc, root, pin, claims, previous, now, maintenance):
    total=sum(len(b["cases"]) for b in doc["batches"])
    out={"planned_arms":total,"sealed_arms":0,"sealed_batches":0,
         "unsealed_terminal_controllers":0,"live_claims":[],
         "qualification_claim":False}
    warnings=[]
    if root.exists():
        binding=queue.pinned(root/"lane.json",queue.core.sha(root/"lane.json"))
        queue.require(binding=={"schema":queue.SCHEMA,"plan_sha256":pin,
                               "owner":doc["owner"],"qualification_claim":False},
                      "lane binding differs")
        for i,b in enumerate(doc["batches"]):
            path=root/f"batch-{i:04d}"
            receipt=root/f"receipt-{i:04d}.json"
            if receipt.is_file():
                r=json.loads(receipt.read_bytes())
                queue.require(r=={"schema":queue.RECEIPT,"plan_sha256":pin,"batch":i,
                    "readback_sha256":queue.core.sha(root/f"readback-{i:04d}.json"),
                    "summary_sha256":queue.core.sha(path/"controller-summary.json"),
                    "campaign_sha256":queue.core.sha(path/"campaign.json"),
                    "qualification_claim":False},"lane receipt differs")
                out["sealed_batches"]+=1
                out["sealed_arms"]+=len(b["cases"])
                continue
            out["current_batch"]=i
            out["current_batch_arms"]=len(b["cases"])
            if path.is_dir():
                summary=path/"controller-summary.json"
                if summary.is_file():
                    rows=json.loads(summary.read_bytes())["controllers"]
                    out["controller_statuses"]={r["case"]:r["status"] for r in rows}
                    if any(r["status"]!="controller_terminal" for r in rows):
                        warnings.append("controller_batch_blocked")
                # Only count controller terminal summaries, not directory count.
                for case in b["cases"]:
                    home=path/case
                    results=[home/"result",*(q/"result" for q in home.glob("retry-*"))]
                    out["unsealed_terminal_controllers"]+=int(any(
                        queue.core.terminal_summary_valid(r,case) for r in results))
            break
    # A successor may extend the predecessor's owner string. Match only
    # exact campaign-and-case identities, not a shared textual prefix.
    owners={f'{doc["owner"]}-{i:04d}-{case}'
            for i,b in enumerate(doc["batches"]) for case in b["cases"]}
    out["live_claims"]=sorted({c["owner"] for c in claims if c["owner"] in owners
                              and c["controller_live"]})
    code=terminal_marker(root)
    if code is not None:
        out["service_returncode"]=code
    drain=root/"DRAIN"
    out["drain_requested"]=drain.exists() or drain.is_symlink()
    current=(root/f'batch-{out["current_batch"]:04d}') if "current_batch" in out else None
    clean_boundary=(current is not None and root.exists()
                    and not current.exists() and not current.is_symlink())
    if out["sealed_arms"]==total:
        out["status"]="complete"
    elif (code==2 and out["drain_requested"] and not out["live_claims"]
          and clean_boundary and "controller_batch_blocked" not in warnings):
        out["status"]="drained"
    elif out.get("service_returncode",0)!=0 or "controller_batch_blocked" in warnings:
        out["status"]="blocked"
        warnings.append("lane_blocked")
    elif out["live_claims"]:
        out["status"]="executing"
    elif not root.exists():
        out["status"]="not_launched"
    elif maintenance.get("status")!="clear":
        out["status"]="maintenance_wait"
    else:
        out["status"]="between_arms_or_waiting"
    keys=("sealed_arms","unsealed_terminal_controllers")
    unchanged=all(out[k]==previous.get(k) for k in keys)
    out["last_progress_epoch"]=previous.get("last_progress_epoch",now) if unchanged else now
    out["unchanged_seconds"]=max(0,now-out["last_progress_epoch"])
    if out["status"] in ("executing","between_arms_or_waiting") and out["unchanged_seconds"]>=STALE:
        warnings.append("no_observed_progress")
    out["warnings"]=warnings
    return out


def collect(spec, root, previous, now):
    inv=queue.pinned(spec["inventory_path"],spec["inventory_sha256"])
    maintenance=observe(root,now)
    claims=claim_owners(root)
    lanes={}
    errors=[]
    seen_paths=set()
    for lane in spec["lanes"]:
        try:
            doc=queue.pinned(lane["plan_path"],lane["plan_sha256"])
            queue.require(doc["inventory_path"]==spec["inventory_path"]
                          and doc["inventory_sha256"]==spec["inventory_sha256"],
                          "lane inventory differs")
            queue.validate(doc,inv)
            name=doc["owner"]
            queue.require(name not in lanes and lane["out"] not in seen_paths,
                          "duplicate lane identity")
            seen_paths.add(lane["out"])
            lanes[name]=lane_status(doc,Path(lane["out"]),lane["plan_sha256"],claims,
                                    previous.get("lanes",{}).get(name,{}),now,maintenance)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            errors.append({"lane":lane["out"],"error":type(exc).__name__,"detail":str(exc)[:200]})
    return {"schema":SCHEMA,"observed_epoch":now,"maintenance":maintenance,
            "lanes":lanes,"errors":errors,"qualification_claim":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spec",type=Path,required=True)
    p.add_argument("--spec-sha256",required=True)
    p.add_argument("--status",type=Path,required=True)
    p.add_argument("--root",type=Path,default=Path(queue.core.runner.DEFAULT_LEASE_ROOT))
    p.add_argument("--once",action="store_true")
    a=p.parse_args()
    while True:
        spec=queue.pinned(a.spec,a.spec_sha256)
        report=collect(spec,a.root,read_previous(a.status),int(time.time()))
        write_status(a.status,report)
        if a.once:
            print(json.dumps(report,sort_keys=True))
            return
        time.sleep(60)


if __name__=="__main__":
    main()
