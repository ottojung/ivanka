#!/usr/bin/env python3
"""Prepare a fresh single-slot suffix after a proven pre-launch capacity refusal.

No execution, grant creation, old evidence mutation, or recovery of launched
arms. This is nonqualifying development only.
"""
import argparse
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE/"benchmarks")]
from benchmarks.expanded import p1_development_overlay as d  # noqa: E402
from benchmarks.expanded import p1_development_readback as readback  # noqa: E402
from benchmarks.fail_closed_guard import lease, resource_pool  # noqa: E402
from scripts import p1_development_campaign as campaign  # noqa: E402


def read_pinned(path, digest):
    path = d.regular_path(path)
    d.require(d.SHA.fullmatch(digest) and d.r.sha256(path) == digest, "evidence pin differs")
    return json.loads(path.read_bytes())


def absent(path):
    return not path.exists() and not path.is_symlink()


def contents(path, names):
    d.require(path.is_dir() and not path.is_symlink()
              and path.resolve() == path
              and {p.name for p in path.iterdir()} == set(names), "unexpected evidence files")


def refusal(plan, pin):
    root = Path(plan["evidence_root"])
    contents(root, ["diagnostic.json", "prepared.json", "outputs"])
    contents(root/"outputs", ["bad_cycles.csv"])
    d.require(d.regular_path(root/"outputs/bad_cycles.csv").read_bytes() == b"tile,cycle\n",
              "unexpected output")
    prepared, *_ = d.prepare(plan, pin)
    d.require(readback.read(root/"prepared.json") == prepared, "prepared identity differs")
    expected = dict(schema=d.RESULT, development_only=True, qualification_claim=False,
                    truth_used_at_assembly_time=False, plan_sha256=pin,
                    prepared_sha256=d.r.sha256(root/"prepared.json"),
                    status="failed", error="parallel_capacity_unavailable",
                    guard_error="parallel_capacity_unavailable", guard_result=None,
                    teardown=None, returncode=None, score=None)
    expected.update({k:plan[k] for k in ("case","base_image","source_commit","artifact_sha256")})
    d.require(readback.read(root/"diagnostic.json") == expected, "not a pure capacity refusal")
    return d.r.sha256(root/"diagnostic.json"), prepared["operator_bindings"]


def check_unlaunched(owners, refusal_owner, bindings, events, claims, consumptions):
    d.require(not any(e.get("owner") in owners for e in events), "lease history exists")
    d.require(not any(c.get("lease_owner") in owners for c in claims), "resource claim exists")
    successors = {owner+"-capacity-retry1" for owner in owners}
    d.require(not any(e.get("owner") in successors for e in events+consumptions)
              and not any(c.get("lease_owner") in successors for c in claims),
              "successor already used")
    consumed = [e for e in consumptions if e.get("owner") in owners]
    d.require(len(consumed) == 1 and consumed[0].get("owner") == refusal_owner
              and consumed[0].get("schema") == "ivanka.p1.slot-consumption.v1"
              and all(consumed[0].get(k) == bindings[k] for k in ("cases_sha256","evidence_root")),
              "slot consumption differs")


def prepare(manifest, manifest_pin, summary, summary_pin, destination):
    old = read_pinned(manifest, manifest_pin)
    result = read_pinned(summary, summary_pin)
    folder = Path(summary).parent
    header = {k:v for k,v in result.items() if k != "controllers"}
    d.require(readback.read(folder/"campaign.json") == header
              and result["schema"] == campaign.RECEIPT and result["armed"] is True
              and result["qualification_claim"] is False and result["slots"] == 1
              and result["manifest_sha256"] == manifest_pin
              and old["schema"] == campaign.SCHEMA, "not the exact closed serial campaign")
    d.require(len(old["plans"]) == len(result["controllers"]) == len(result["plans"]),
              "incomplete campaign")
    ledger = [json.loads(line) for line in d.regular_path(folder/"controllers.jsonl").read_text().splitlines()]
    d.require(ledger == result["controllers"], "campaign journal differs")
    finished, remaining, refused = [], [], None
    for item, controller, header_item in zip(old["plans"], result["controllers"], result["plans"], strict=True):
        pin = item["sha256"]
        plan = read_pinned(item["path"], pin)
        owner = plan["owner"]
        d.require(d.valid_fields(plan) and plan["schema"] == d.SCHEMA
                  and header_item == {"owner":owner,"plan_sha256":pin}
                  and controller["case"] == owner, "arm identity differs")
        status = controller["status"]
        if status == "controller_terminal":
            d.require(refused is None and controller["returncode"] == 0
                      and controller["plan_sha256"] == pin, "terminal after refusal")
            path = Path(controller["readback_path"])
            d.require(path == folder/owner/"readback.json", "readback location differs")
            measured = read_pinned(path, controller["readback_sha256"])
            d.require(measured == readback.verify(item["path"], pin)
                      and measured["qualification_claim"] is False, "terminal readback differs")
            if "hybrid_readback_path" in controller or "hybrid_readback_sha256" in controller:
                hybrid_path = Path(controller["hybrid_readback_path"])
                d.require(hybrid_path == folder/owner/"hybrid-readback.json",
                          "hybrid readback location differs")
                hybrid = read_pinned(hybrid_path, controller["hybrid_readback_sha256"])
                legacy, current = readback.verify_hybrid(item["path"], pin)
                d.require(legacy == measured and hybrid == current
                          and hybrid["qualification_claim"] is False
                          and controller["score"] == hybrid["score"]
                          and controller["score_origin"] == hybrid["score_origin"]
                          and controller["ratio_to_best_rival"] == hybrid["ratio_to_best_rival"],
                          "hybrid terminal readback differs")
            finished.append({"owner":owner,"readback_sha256":controller["readback_sha256"]})
        elif status == "controller_unsealed":
            d.require(refused is None and controller["returncode"] == 1
                      and controller["reason"] == "diagnostic_not_success"
                      and controller["plan_sha256"] == pin, "unsupported failed arm")
            digest, bindings = refusal(plan, pin)
            refused = {"owner":owner,"diagnostic_sha256":digest,"bindings":bindings}
            remaining.append((plan,pin))
        else:
            d.require(refused is not None and status == "not_launched_after_infrastructure_error"
                      and controller["returncode"] == 2 and absent(Path(plan["evidence_root"]))
                      and absent(folder/owner), "ambiguous unfinished arm")
            remaining.append((plan,pin))
    d.require(refused is not None and remaining, "no recoverable refusal")
    owners = {p["owner"] for p,_ in remaining}
    d.require(len(owners) == len(remaining), "duplicate remaining owner")
    root = Path(d.r.SHARED_PX_BOUNDARY["lease_root"])
    with resource_pool.locked(root/".resource-pool.lock", shared=True):
        events = lease.events(root)
        claims = [readback.read(p) for p in resource_pool._directory(root).glob("*.json")]
        with resource_pool.locked(d.r.SLOT_AUTH_LOCK, shared=True):
            consumptions = [json.loads(line) for line in d.regular_path(
                d.r.SLOT_AUTH_ROOT/d.r.SLOT_LEDGER_NAME).read_text().splitlines() if line.strip()]
        check_unlaunched(owners, refused["owner"], refused["bindings"], events, claims, consumptions)
    dest = Path(destination)
    d.require(dest == folder.with_name(folder.name+"-capacity-recovery")
              and dest.is_absolute() and dest.resolve() == dest and absent(dest),
              "destination must be the fresh deterministic recovery sibling")
    dest.mkdir(mode=0o700)
    entries, lineage = [], []
    for i,(plan,pin) in enumerate(remaining):
        next_plan = {**plan, "owner":plan["owner"]+"-capacity-retry1",
                     "evidence_root":str(dest/f"evidence-{i}")}
        d.require(not plan["owner"].endswith("-capacity-retry1"), "only one retry per arm")
        path = dest/f"plan-{i}.json"
        resource_pool._create(path, next_plan)
        next_pin = d.r.sha256(path)
        d.prepare(d.load_plan(path,next_pin),next_pin)
        entries.append({"path":str(path),"sha256":next_pin})
        lineage.append({"prior_plan_sha256":pin,"successor_plan_sha256":next_pin})
    resource_pool._create(dest/"manifest.json", {"schema":campaign.SCHEMA,"plans":entries})
    receipt = {"schema":"ivanka.p1.development-capacity-recovery.v1",
               "qualification_claim":False,"prior_manifest_sha256":manifest_pin,
               "prior_summary_sha256":summary_pin,"completed":finished,"refused":refused,
               "lineage":lineage,"manifest_sha256":d.r.sha256(dest/"manifest.json")}
    resource_pool._create(dest/"recovery.json", receipt)
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--summary",type=Path,required=True)
    p.add_argument("--summary-sha256",required=True)
    p.add_argument("--out",type=Path,required=True)
    a = p.parse_args()
    print(json.dumps(prepare(a.manifest,a.manifest_sha256,a.summary,a.summary_sha256,a.out),sort_keys=True))


if __name__ == "__main__":
    main()
