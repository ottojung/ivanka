#!/usr/bin/env python3
"""Bounded, nonqualifying development overlay campaign using exact plans.

Every arm has its own immutable plan, consumed operator grant and fresh
evidence directory. The shared guard, not the advisory capacity hint, owns
admission. Stop new work after any unsealed/refused arm; never kill a live
arm or reuse a plan or grant. No formal qualification matrix is emitted.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from benchmarks.expanded import p1_development_overlay as d  # noqa: E402
from benchmarks.expanded import p1_development_readback as readback  # noqa: E402
from benchmarks.expanded import p1_development_retention as retention  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402
from scripts.core_parallel_campaign import capacity_hint, retained_watchdog_refusal, run_many  # noqa: E402

SCHEMA = "ivanka.p1.development-campaign.v1"
RECEIPT = "ivanka.p1.development-campaign-readback.v1"


def load_manifest(path, digest):
    path = d.regular_path(path)
    d.require(d.SHA.fullmatch(digest) and d.r.sha256(path) == digest,
              "campaign manifest digest differs")
    doc = json.loads(path.read_bytes())
    d.require(set(doc) == {"schema", "plans"} and doc["schema"] == SCHEMA
              and isinstance(doc["plans"], list) and doc["plans"],
              "invalid development campaign manifest")
    plans = []
    for row in doc["plans"]:
        d.require(set(row) == {"path", "sha256"}, "invalid campaign entry")
        p = d.regular_path(row["path"])
        plan = d.load_plan(p, row["sha256"])
        prepared, *_ = d.prepare(plan, row["sha256"])
        plans.append({"path":str(p), "sha256":row["sha256"],
                      "plan":plan, "prepared":prepared})
    for key in ("owner", "evidence_root"):
        d.require(len({p["plan"][key] for p in plans}) == len(plans),
                  "duplicate development " + key)
    keys = [(p["plan"]["source_commit"], p["plan"]["artifact_sha256"], p["plan"]["case"])
            for p in plans]
    d.require(len(set(keys)) == len(keys), "duplicate scientific development arm")
    return plans


def ready(root):
    root = Path(root)
    if any((root/x).exists() or (root/x).is_symlink()
           for x in ("STOP", "P1_BOUNDARY_CLAIM")):
        return False
    return capacity_hint(root)


def wait_ready(root, deadline, *, hint=ready, clock=time.monotonic, sleep=time.sleep,
               drain=lambda:False):
    while not drain() and clock() < deadline:
        if hint(root):
            return True
        sleep(1)
    return False


def issue(entry):
    plan = d.load_plan(entry["path"], entry["sha256"])
    d.require(plan == entry["plan"], "plan drift")
    prepared, *_ = d.prepare(plan, entry["sha256"])
    d.require(prepared == entry["prepared"], "preflight identity drift")
    slot = plan["owner"] + "-" + secrets.token_hex(8)
    grant = d.r.parallel_slot_path(slot)
    grant.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    bindings = prepared["operator_bindings"]
    record = dict(schema="ivanka.p1.operator-slot.v1", slot=slot,
                  expires_utc=int(time.time())+3600,
                  development_plan_sha256=entry["sha256"], **bindings)
    resource_pool._create(grant, record)
    d.r.verify_operator_slot(slot, path=grant, **bindings)
    return slot


def run_entry(entry, evidence, *, wait_seconds, spawn=subprocess.run,
              admission=wait_ready, grant=issue, verify=readback.verify,
              hybrid_verify=readback.verify_hybrid,
              retire=retention.retire, drain=lambda:False,
              watchdog_check=retained_watchdog_refusal):
    plan = entry["plan"]
    case = plan["owner"]
    folder = evidence/case
    folder.mkdir(mode=0o700)
    result = {"case":case, "plan_sha256":entry["sha256"], "input_case":plan["case"],
              "source_commit":plan["source_commit"], "qualification_claim":False}
    root = Path(d.r.SHARED_PX_BOUNDARY["lease_root"])
    try:
        if not admission(root, time.monotonic()+wait_seconds, drain=drain):
            return {**result, "status":"controller_unsealed", "reason":"admission_wait_expired_or_drained",
                    "returncode":2}
        # Diagnose the existing shared authority before consuming a plan
        # or issuing a grant. The armed guard still decides admission.
        reason = watchdog_check(root)
        if reason is not None:
            return {**result, "status":"controller_unsealed",
                    "reason":"watchdog_preflight_refused", "error":reason,
                    "returncode":2}
        slot = grant(entry)
        cmd = [sys.executable, "-m", "benchmarks.expanded.p1_development_overlay",
               "--plan", entry["path"], "--plan-sha256", entry["sha256"],
               "--armed", "--slot", slot]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(BASE),str(BASE/"benchmarks"))))
        with (folder/"controller.log").open("x") as stream:
            child = spawn(cmd, cwd=BASE, env=env, stdout=stream, stderr=subprocess.STDOUT)
        if child.returncode != 0:
            return {**result, "status":"controller_unsealed", "reason":"diagnostic_not_success",
                    "returncode":child.returncode}
        measured = verify(entry["path"], entry["sha256"])
        d.require(measured["schema"] == "ivanka.p1.development-readback.v1"
                  and measured["qualification_claim"] is False
                  and measured["plan_sha256"] == entry["sha256"],
                  "diagnostic readback identity differs")
        p = folder/"readback.json"
        resource_pool._create(p, measured)
        report = retire(entry["path"], entry["sha256"])
        resource_pool._create(folder/"retention.json", report)
        legacy, hybrid = hybrid_verify(entry["path"], entry["sha256"])
        from benchmarks.expanded.p1_development_hybrid import SCHEMA as HYBRID_SCHEMA
        d.require(legacy == measured and hybrid["schema"] == HYBRID_SCHEMA
                  and hybrid["qualification_claim"] is False
                  and hybrid["plan_sha256"] == entry["sha256"]
                  and hybrid["diagnostic_sha256"] == measured["diagnostic_sha256"],
                  "hybrid readback identity differs")
        h = folder/"hybrid-readback.json"
        resource_pool._create(h, hybrid)
        return {**result,"status":"controller_terminal","returncode":0,
                "readback_sha256":d.r.sha256(p),"readback_path":str(p),
                "hybrid_readback_sha256":d.r.sha256(h),"hybrid_readback_path":str(h),
                "score":hybrid["score"],"ratio_to_best_rival":hybrid["ratio_to_best_rival"],
                "score_origin":hybrid["score_origin"],"alignment_status":hybrid["status"],
                "historical_max_score":measured["score"],
                "historical_max_ratio_to_best_rival":measured["ratio_to_best_rival"]}
    except Exception as exc:
        return {**result,"status":"controller_unsealed","reason":type(exc).__name__,
                "error":str(exc)[:300],"returncode":1}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--slots", required=True, type=int)
    parser.add_argument("--admission-wait-seconds", type=int, default=600)
    parser.add_argument("--armed", action="store_true")
    args = parser.parse_args(argv)
    out = args.out
    d.require(out.is_absolute() and out.resolve() == out and not out.exists(),
              "fresh canonical campaign evidence root required")
    plans = load_manifest(args.manifest, args.manifest_sha256)
    root = d.r.SHARED_PX_BOUNDARY["lease_root"]
    budget, budget_sha = resource_pool.read_budget(root)
    d.require(1 <= args.slots <= budget.core_slots and 1 <= args.admission_wait_seconds <= 3600,
              "invalid campaign slot or wait bound")
    record = {"schema":RECEIPT,"qualification_claim":False,
              "manifest_sha256":args.manifest_sha256,"armed":args.armed,
              "budget_sha256":budget_sha,"slots":args.slots,
              "plans":[{"owner":p["plan"]["owner"],"plan_sha256":p["sha256"]} for p in plans]}
    reason = retained_watchdog_refusal(root)
    if reason is not None:
        print(json.dumps({**record, "global_preflight_reason":reason},sort_keys=True))
        return 2
    if not args.armed:
        print(json.dumps(record,sort_keys=True))
        return 0
    out.mkdir(mode=0o700)
    resource_pool._create(out/"campaign.json",record)
    from benchmarks.assembler_bench.version_publication import register_if_installed
    register_if_installed("overlay",args.manifest,args.manifest_sha256)
    entries = {p["plan"]["owner"]:p for p in plans}
    def drain():
        return (out/"DRAIN").exists() or (out/"DRAIN").is_symlink()
    def worker(owner):
        return run_entry(entries[owner],out,wait_seconds=args.admission_wait_seconds,drain=drain)
    results = []
    with (out/"controllers.jsonl").open("x") as stream:
        for row in run_many(list(entries),args.slots,worker,drain=drain):
            results.append(row)
            stream.write(json.dumps(row,sort_keys=True)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
            print(json.dumps(row,sort_keys=True),flush=True)
    resource_pool._create(out/"controller-summary.json",{**record,"controllers":results})
    return int(any(r["returncode"] != 0 for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
