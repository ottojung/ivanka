"""Execute one immutable lane of selected-input benchmark tasks.

Each small batch is sealed by the existing guarded controller and checked by
independent readback before the next batch. Never repeat an ambiguous attempt,
alter a selection, or infer success from the controller exit code.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from benchmarks.expanded import calibration_readback as calibration  # noqa: E402
from benchmarks.expanded import p1_synthetic_readback as original  # noqa: E402
from benchmarks.expanded import p1_selected_execution as selected  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402
from scripts import core_parallel_campaign as core  # noqa: E402

SCHEMA = "ivanka.p1.selected-execution-lane.v1"
RECEIPT = "ivanka.p1.selected-execution-batch.v1"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(path, pin):
    p = Path(path)
    require(p.is_absolute() and p.resolve() == p and p.is_file()
            and core.sha(p) == pin, "pinned file identity differs")
    return json.loads(p.read_bytes())


def validate(doc, inventory):
    require(doc["schema"] == SCHEMA and doc["qualification_claim"] is False
            and inventory["schema"] == selected.SCHEMA and inventory["all_witnessed"]
            and inventory["cohort_adopted"] is False, "invalid selected lane")
    require(re.fullmatch(r"[a-zA-Z0-9_-]+",doc["owner"]) is not None,
            "invalid owner")
    require(1 <= doc["slots"] <= 3 and doc["batches"], "invalid lane size")
    require(type(doc.get("require_novel_frozen_grants", False)) is bool,
            "invalid frozen grant novelty policy")
    wait=doc.get("admission_wait_seconds",600)
    require(type(wait) is int and 60 <= wait <= 3600,"invalid bounded prelaunch wait")
    known = set(inventory["original_candidate_cases"])
    replacements = {x["case"]:x for x in inventory["replacement_candidate_cases"]}
    rival_groups = {(g["tool"],g["plan_sha256"]):g
                    for g in inventory["replacement_rival_pending_groups"]}
    seen = set()
    for b in doc["batches"]:
        tool = b["tool"]
        require(re.fullmatch(r"[0-9a-f]{40}",b["source"]) is not None
                and re.fullmatch(r"[0-9a-f]{64}",b["image"]) is not None,
                "invalid source/image")
        require(core.sha(b["runner_path"]) == b["runner_sha256"]
                and core.sha(b["receipt_path"]) == b["receipt_sha256"],
                "launcher or receipt drift")
        cases = core.validated_cases(",".join(b["cases"]))
        require(len(cases) <= 16, "oversized batch")
        if b["kind"] == "original":
            require(tool == "ivanka" and set(cases) <= known
                    and b.get("plan_path") is None, "wrong original roster")
        else:
            require(b["kind"] == "replacement" and
                    core.sha(b["plan_path"]) == b["plan_sha256"], "invalid replacement plan")
            require(all(c in replacements and
                        replacements[c]["plan_sha256"] == b["plan_sha256"] for c in cases),
                    "wrong replacement roster")
            if tool != "ivanka":
                g = rival_groups[(tool,b["plan_sha256"])]
                require(set(cases) <= set(g["cases"]) and
                        all(b[k] == g[k] for k in ("source","image","receipt_path",
                                                   "receipt_sha256","plan_path")),
                        "wrong frozen rival contract")
        for c in cases:
            key = (tool,c)
            require(key not in seen,"duplicate lane task")
            seen.add(key)
    return seen


def command(doc, b, path, root, index):
    args = [sys.executable,str(BASE/"scripts/core_parallel_campaign.py"),
            "--runner",b["runner_path"],"--runner-sha256",b["runner_sha256"],
            "--image",b["image"],"--commit",b["source"],"--receipt",b["receipt_path"],
            "--receipt-sha256",b["receipt_sha256"],"--cases",",".join(b["cases"]),
            "--owner",f'{doc["owner"]}-{index:04d}',"--out",str(path),
            "--lease-root",str(root),"--priority","1","--slots",str(doc["slots"]),
            "--python",sys.executable,"--armed"]
    wait=str(doc.get("admission_wait_seconds",600))
    if b["kind"] == "original":
        args += ["--original-admission-wait-seconds",wait]
    else:
        args += ["--calibration-plan",b["plan_path"],"--calibration-plan-sha256",
                 b["plan_sha256"]]
        if b["tool"] != "ivanka":
            args += ["--calibration-rival",b["tool"]]
            if doc.get("require_novel_frozen_grants", False):
                args += ["--register-calibration-version", "--pregrant-wait-seconds", wait]
            else:
                args += ["--admission-wait-seconds", wait]
        else:
            args += ["--admission-wait-seconds", wait]
    return args


def readback(doc, b, path, index, *, require_sealed=False):
    camp = path/"campaign.json"
    c = json.loads(camp.read_bytes())
    require(c["owner"] == f'{doc["owner"]}-{index:04d}' and c["armed"]
            and c["candidate_image"] == b["image"]
            and c["candidate_source_commit"] == b["source"]
            and c["runner_sha256"] == b["runner_sha256"]
            and c["receipt_sha256"] == b["receipt_sha256"]
            and c["explicit_case_list"] == b["cases"], "campaign identity drift")
    summary = json.loads((path/"controller-summary.json").read_bytes())
    rows = summary["controllers"]
    require([r["case"] for r in rows] == b["cases"]
            and all(r["status"] == "controller_terminal" for r in rows),
            "nonterminal or refused controller; explicit recovery required")
    if b["kind"] == "original":
        records, status = original.collect([r["evidence_root"] for r in rows],
                                           b["source"],b["image"],evaluate=False,
                                           require_sealed=require_sealed)
        require({x["id"] for x in records} == set(b["cases"]),
                "missing original terminal readback")
        report = {"records":records,"summary":status}
    else:
        report = calibration.collect(path,campaign_sha=core.sha(camp),
            plan_path=Path(b["plan_path"]),plan_sha=b["plan_sha256"],
            parent_root=Path(original.DEFAULT_DATA),tool=b["tool"],
            source=b["source"],image=b["image"],receipt_sha=b["receipt_sha256"])
        require(not report["pending"] and
                {r["case"] for r in report["records"]} == set(b["cases"]),
                "missing replacement terminal readback")
    return report


def run(doc, out, root, pin, *, execute=subprocess.run, verify=readback):
    out.mkdir(mode=0o700,exist_ok=True)
    require(out.resolve()==out and not out.is_symlink(),"invalid lane output")
    with resource_pool.locked(out/"lane.lock",blocking=False):
        binding = out/"lane.json"
        want = {"schema":SCHEMA,"plan_sha256":pin,"owner":doc["owner"],
                "qualification_claim":False}
        if binding.exists():
            require(json.loads(binding.read_bytes()) == want,"lane binding drift")
        else:
            resource_pool._create(binding,want)
        for i,b in enumerate(doc["batches"]):
            if (out/"DRAIN").exists() or (out/"DRAIN").is_symlink():
                print("LANE_DRAINED",i,flush=True)
                return 2
            path = out/f"batch-{i:04d}"
            receipt = out/f"receipt-{i:04d}.json"
            evidence = out/f"readback-{i:04d}.json"
            if receipt.exists():
                r=json.loads(receipt.read_bytes())
                require(r == {"schema":RECEIPT,"plan_sha256":pin,"batch":i,
                    "readback_sha256":core.sha(evidence),
                    "summary_sha256":core.sha(path/"controller-summary.json"),
                    "campaign_sha256":core.sha(path/"campaign.json"),
                    "qualification_claim":False},"batch receipt drift")
                continue
            if not path.exists():
                require(not evidence.exists(),"orphan readback evidence")
                print("LANE_DISPATCH",i,b["tool"],b["kind"],len(b["cases"]),flush=True)
                execute(command(doc,b,path,root,i),cwd=BASE,check=False)
            # Reuse only an independently verified terminal batch. An incomplete
            # directory blocks the lane rather than silently launching it twice.
            report=verify(doc,b,path,i)
            if evidence.exists():
                require(json.loads(evidence.read_bytes()) == report,"readback drift")
            else:
                resource_pool._create(evidence,report)
            resource_pool._create(receipt,{"schema":RECEIPT,"plan_sha256":pin,"batch":i,
                "readback_sha256":core.sha(evidence),
                "summary_sha256":core.sha(path/"controller-summary.json"),
                "campaign_sha256":core.sha(path/"campaign.json"),"qualification_claim":False})
            print("LANE_SEALED",i,len(b["cases"]),flush=True)
        print("LANE_COMPLETE",len(doc["batches"]),flush=True)
        return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--root",type=Path,default=Path(core.runner.DEFAULT_LEASE_ROOT))
    p.add_argument("--armed",action="store_true")
    a=p.parse_args()
    doc=pinned(a.plan,a.plan_sha256)
    inv=pinned(doc["inventory_path"],doc["inventory_sha256"])
    tasks=validate(doc,inv)
    print("LANE_PREFLIGHT",len(tasks),len(doc["batches"]),flush=True)
    if not a.armed:return 0
    return run(doc,a.out,a.root,a.plan_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
