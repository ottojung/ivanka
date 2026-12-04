"""Conservative read-only retry proposals for collateral watchdog withdrawal.

A generic watchdog failure is never automatically eligible. Establish that
the exact own pilot was active, then closed with a matching absence proof;
a distinct, fully closed foreign pilot incurred a real wall-limit decision
immediately before the own failure. No own teardown decision may exist.
This is historical incident attribution, not proof of a live readiness
marker or authorization to launch or replace a measured result.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from benchmarks.fail_closed_guard import binding, lease, teardown, watchdog
from .p0_physical_evidence import batch_rows, read_json
from .p1_full464_controller import sha256

SCHEMA="ivanka.p0.watchdog-collateral-proposal.v1"
MAX_CLOSE_LAG_SECONDS=10.0


def event_digest(event):
    return hashlib.sha256(json.dumps(event,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def closed_pilot(events,cid,*,own=False):
    """Return one immutable active-to-released pilot binding, or None."""
    if not isinstance(cid,str) or not binding.CID.fullmatch(cid):
        return None
    scoped=[e for e in events if e.get("cid")==cid]
    ids={e.get("lease") or e.get("lease_id") for e in scoped}
    if len(ids)!=1 or None in ids:
        return None
    ident=ids.pop()
    history=[e for e in events if e.get("lease")==ident]
    active=[e for e in history if e.get("state")=="active" and e.get("mode")=="pilot"
            and e.get("cid")==cid]
    close=lease.latest(history).get(ident,{})
    if (len(active)!=1 or close.get("state")!="released" or close.get("cid")!=cid
            or lease._owner_of(active[0])!=lease._owner_of(close)):
        return None
    start,end=active[0].get("at_utc"),close.get("at_utc")
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (start,end)) or end<=start:
        return None
    proof=close.get("proof")
    if own:
        valid=teardown.valid_proof(proof,cid) and proof.get("method")=="exact_cid_inspect"
    else:
        valid=watchdog._valid_closed_pilot_proof(proof,cid)
    if not valid:
        return None
    return active[0],close


def correlate(row, events, observations):
    result,guard=row["result"],row["guard"]
    proof=guard.get("teardown") or {}
    cid=proof.get("cid")
    if (guard.get("status")!="fail_closed" or result.get("status")!="failed"
            or result.get("error")!="watchdog_failed" or result.get("guard_error")!="watchdog_failed"
            or any(result.get(k) is not None for k in ("score","returncode","exit_code"))
            or not teardown.valid_proof(proof,cid)):
        return None
    own=closed_pilot(events,cid,own=True)
    if own is None or own[1]["proof"]!=proof:
        return None
    start,end=own[0]["at_utc"],own[1]["at_utc"]
    if any(e.get("result")=="fail_closed" and
           (e.get("cid")==cid or e.get("worker")==own[0]["lease"]) for e in observations):
        return None
    # Narrow time correlation, not permission to reinterpret any unrelated
    # observer fault. Multiple foreign fail-closed decisions are ambiguous.
    near=[e for e in observations if e.get("result")=="fail_closed"
          and type(e.get("at_utc")) in (int,float)
          and start<=e["at_utc"]<=end and end-e["at_utc"]<=MAX_CLOSE_LAG_SECONDS]
    if len(near)!=1:
        return None
    event=near[0]
    foreign=closed_pilot(events,event.get("cid"))
    if (foreign is None or event.get("cid")==cid or event.get("action")!="teardown"
            or event.get("reason")!="wall_limit" or event.get("lease_state")!="bound"
            or event.get("worker")!=foreign[0]["lease"]
            or event.get("durable_start")!=foreign[0]["at_utc"]
            or event["at_utc"]-foreign[0]["at_utc"]<watchdog.DEFAULT_WALL_SECONDS
            or not event["at_utc"]<=foreign[1]["at_utc"]<=end):
        return None
    return {"own_cid":cid,"own_lease":own[0]["lease"],
            "own_active_event_sha256":event_digest(own[0]),
            "own_release_event_sha256":event_digest(own[1]),
            "foreign_cid":event["cid"],"foreign_lease":event["worker"],
            "foreign_decision_sha256":event_digest(event),
            "foreign_release_event_sha256":event_digest(foreign[1]),
            "own_close_lag_seconds":end-event["at_utc"],
            "interpretation":"consistent_with_foreign_watchdog_withdrawal",
            "historical_marker_observed_directly":False,
            "launch_authorized":False}


def proposals(batches,image,commit,snapshot,lease_sha,watchdog_sha,*,scorer=None):
    from .p1_physical_score import score_final_max
    scorer = scorer or score_final_max
    snapshot=Path(snapshot)
    paths={lease.path(snapshot):lease_sha,watchdog.evidence_path(snapshot):watchdog_sha}
    def check():
        if any(p.resolve()!=p or not p.is_file() or sha256(p)!=pin for p,pin in paths.items()):
            raise ValueError("immutable incident journal pin differs")
    check()
    events,observations=lease.events(snapshot),watchdog.read_evidence(snapshot)
    result=[]
    seen=set()
    for batch in batches:
        batch=Path(batch)
        for alias,fingerprint,arm in batch_rows(batch,image,commit,scorer=scorer):
            if alias in seen:
                raise ValueError("duplicate candidate alias")
            seen.add(alias)
            if arm.get("error")!="watchdog_failed":
                continue
            p=batch/("physical-canary-"+alias)/"case.json"
            row=read_json(p)
            proof=correlate(row,events,observations)
            if proof is not None:
                result.append({"alias":alias,"input_sha256":fingerprint,
                               "case_sha256":sha256(p),"batch":str(batch.resolve()),**proof})
    check()
    return {"schema":SCHEMA,"candidate_image":image,"candidate_commit":commit,
            "lease_journal_sha256":lease_sha,"watchdog_journal_sha256":watchdog_sha,
            "maximum_close_lag_seconds":MAX_CLOSE_LAG_SECONDS,
            "proposals":result,"qualification_claim":False}



def recover_reviewed(rows, batches, image, commit, *, incident, incident_sha,
                     snapshot, lease_sha, watchdog_sha, reviewer, retries,
                     scorer=None):
    """Explicitly review one correlated incident before accepting a retry.

    The original marker was not captured. Correlation is not a direct
    observation; the caller must choose this distinct, pinned incident
    route instead of silently broadening identity-loss recovery.
    """
    from .p0_physical_evidence import read_json, batch_rows
    from .p1_physical_score import score_final_max
    from .gate_metrics import successful
    scorer = scorer or score_final_max
    incident = Path(incident)
    if (not isinstance(reviewer, str) or not reviewer.strip()
            or incident.resolve() != incident or sha256(incident) != incident_sha):
        raise ValueError("explicit collateral incident review and digest required")
    declared = read_json(incident)
    selected = [Path(p["batch"]) for p in declared["proposals"]]
    if (not selected or len(set(selected)) != len(selected)
            or not set(selected) <= {Path(b).resolve() for b in batches}):
        raise ValueError("collateral incident is not bound to original measured batches")
    actual = proposals(selected, image, commit, snapshot, lease_sha, watchdog_sha,
                       scorer=scorer)
    if actual != declared or sha256(incident) != incident_sha:
        raise ValueError("collateral incident reproduction differs")
    approved = {p["alias"]: p for p in actual["proposals"]}
    by_alias = {row["id"]: row for row in rows}
    recovered = []
    for batch, pin in retries:
        batch = Path(batch)
        if batch.resolve() != batch or sha256(batch/"results.jsonl") != pin:
            raise ValueError("collateral retry ledger differs")
        measured = list(batch_rows(batch, image, commit, scorer=scorer))
        if len(measured) != 1:
            raise ValueError("collateral retry must be a singleton")
        alias, fingerprint, arm = measured[0]
        proof = approved.pop(alias, None)
        if proof is None or alias not in by_alias:
            raise ValueError("collateral retry lacks a reviewed original incident")
        old = by_alias[alias]
        original = list(batch_rows(Path(proof["batch"]), image, commit, scorer=scorer))
        if (len(original) != 1 or original[0][2] != old["results"]["ivanka"]
                or fingerprint != proof["input_sha256"]
                or fingerprint != old["input_sha256"] or not successful(arm)):
            raise ValueError("collateral retry is not a successful same-input recovery")
        p = batch/("physical-canary-"+alias)/"case.json"
        if read_json(p)["guard"]["teardown"]["cid"] == proof["own_cid"]:
            raise ValueError("collateral retry reused original container")
        by_alias[alias] = {**old, "results": {**old["results"], "ivanka": arm}}
        recovered.append({**proof, "reviewer": reviewer, "incident_sha256": incident_sha,
                          "retry_batch": str(batch), "retry_ledger_sha256": pin,
                          "retry_case_sha256": sha256(p)})
    return [by_alias[k] for k in sorted(by_alias)], recovered


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch",action="append",type=Path,required=True)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--lease-sha256",required=True)
    p.add_argument("--watchdog-sha256",required=True)
    p.add_argument("--image",required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=proposals(a.batch,a.image,a.commit,a.snapshot,a.lease_sha256,a.watchdog_sha256)
    with a.out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
    print("P0_WATCHDOG_COLLATERAL_PROPOSALS",len(result["proposals"]))


if __name__=="__main__":
    main()
