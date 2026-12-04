"""Read-only, source-bound proposals for collateral withdrawal on exact RSS limit.

A real measured limit on a different, independently closed pilot can coincide
with watchdog_failed in a healthy peer. Attribution is correlation; the
readiness marker was not observed directly. No automatic retry or qualification.
"""
import argparse
import json
import math
from pathlib import Path

from benchmarks.fail_closed_guard import lease, teardown, watchdog
from .p0_watchdog_collateral import closed_pilot, event_digest, MAX_CLOSE_LAG_SECONDS
from .p0_physical_evidence import batch_rows, read_json
from .p1_full464_controller import sha256
from .p1_physical_score import score_final_max
from .gate_metrics import successful

SCHEMA = "ivanka.p0.rss-collateral-proposal.v1"
# A stale state-less audit read may finish just after the matching release.
# It cannot have acted on a container and is bounded by one observer interval.
AUDIT_TAIL_SECONDS = 0.5


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def correlate(row, events, observations):
    result, guard = row["result"], row["guard"]
    proof = guard.get("teardown") or {}
    cid = proof.get("cid")
    if (guard.get("status") != "fail_closed" or result.get("status") != "failed"
            or result.get("error") != "watchdog_failed"
            or result.get("guard_error") != "watchdog_failed"
            or any(result.get(k) is not None for k in ("score", "returncode", "exit_code"))
            or not teardown.valid_proof(proof, cid)):
        return None
    own = closed_pilot(events, cid, own=True)
    if own is None or own[1]["proof"] != proof:
        return None
    start, end = own[0]["at_utc"], own[1]["at_utc"]
    ident = own[0]["lease"]
    retired = [e for e in events if e.get("event") == "stop_retired"
               and e.get("lease") == ident and e.get("cid") == cid
               and lease._owner_of(e) == lease._owner_of(own[0])
               and e.get("proof") == proof and finite(e.get("at_utc"))
               and start <= e["at_utc"] < end]
    if len(retired) != 1:
        return None
    own_errors = [e for e in observations if e.get("result") == "fail_closed"
                  and (e.get("worker") == ident or e.get("cid") == cid)]
    race = None
    if own_errors:
        if len(own_errors) != 1:
            return None
        race = own_errors[0]
        if (race.get("worker") != ident or race.get("cid") is not None
                or race.get("reason") != "unsupported_lease"
                or race.get("lease_state") != "unsupported"
                or race.get("action") != "none" or race.get("observations") != {}
                or race.get("teardown") is not None or not finite(race.get("at_utc"))
                or not retired[0]["at_utc"] < race["at_utc"] <= end + AUDIT_TAIL_SECONDS):
            return None
    near = [e for e in observations if e.get("result") == "fail_closed"
            and e is not race and finite(e.get("at_utc"))
            and start <= e["at_utc"] <= end
            and end - e["at_utc"] <= MAX_CLOSE_LAG_SECONDS]
    if len(near) != 1:
        return None
    event = near[0]
    foreign = closed_pilot(events, event.get("cid"))
    if (foreign is None or event.get("cid") == cid
            or event.get("action") != "teardown"
            or event.get("reason") != "observed_rss_limit"
            or event.get("lease_state") != "bound"
            or event.get("worker") != foreign[0]["lease"]
            or event.get("durable_start") != foreign[0]["at_utc"]
            or not foreign[0]["at_utc"] <= event["at_utc"] <= foreign[1]["at_utc"]
            <= retired[0]["at_utc"]):
        return None
    obs = event.get("observations") or {}
    bound = obs.get("bound") or {}
    sample = bound.get("sample_diagnostic") or {}
    ident_obs = (bound.get("identity") or {}).get("observed") or {}
    pid = foreign[0].get("pid")
    fp = foreign[0].get("fingerprint")
    rss, limit = bound.get("rss"), event.get("rss_limit_bytes")
    if (type(rss) is not int or type(limit) is not int or limit != watchdog.RSS_LIMIT
            or rss <= limit or type(pid) is not int or pid <= 0
            or not isinstance(fp, list) or len(fp) != 2
            or bound.get("pid") != pid
            or sample.get("sample_after_inspect") is not True
            or sample.get("first_pid") != pid or sample.get("second_pid") != pid
            or ident_obs.get("identity_matches") is not True
            or ident_obs.get("present") is not True or ident_obs.get("pid") != pid
            or [ident_obs.get("starttime"), ident_obs.get("pid_ns")] != fp):
        return None
    controller = ((obs.get("controller") or {}).get("identity") or {}).get("observed") or {}
    beat = obs.get("heartbeat") or {}
    if (controller.get("identity_matches") is not True or controller.get("present") is not True
            or beat.get("cid") != event["cid"] or beat.get("pid") != controller.get("pid")
            or not finite(beat.get("age_seconds"))
            or not 0 <= beat["age_seconds"] <= watchdog.DEFAULT_HEARTBEAT_MAX_AGE):
        return None
    return {"own_cid": cid, "own_lease": ident,
            "own_active_event_sha256": event_digest(own[0]),
            "own_stop_retired_event_sha256": event_digest(retired[0]),
            "own_release_event_sha256": event_digest(own[1]),
            "own_audit_race_sha256": event_digest(race) if race else None,
            "foreign_cid": event["cid"], "foreign_lease": event["worker"],
            "foreign_decision_sha256": event_digest(event),
            "foreign_release_event_sha256": event_digest(foreign[1]),
            "foreign_rss_bytes": rss, "foreign_limit_bytes": limit,
            "own_close_lag_seconds": end - event["at_utc"],
            "interpretation": "consistent_with_foreign_rss_limit_withdrawal",
            "historical_marker_observed_directly": False,
            "launch_authorized": False, "recovery_authorized": False}


def propose(batches, image, commit, snapshot, lease_sha, watchdog_sha, *, scorer=score_final_max):
    snapshot = Path(snapshot)
    pins = {lease.path(snapshot): lease_sha, watchdog.evidence_path(snapshot): watchdog_sha}
    def check():
        if any(p.resolve() != p or not p.is_file() or sha256(p) != pin
               for p, pin in pins.items()):
            raise ValueError("immutable RSS incident journal pin differs")
    check()
    events, observations = lease.events(snapshot), watchdog.read_evidence(snapshot)
    proposals, seen = [], set()
    for b in batches:
        batch = Path(b)
        if batch.resolve() != batch:
            raise ValueError("incident batch must be canonical")
        rows = list(batch_rows(batch, image, commit, scorer=scorer))
        if len(rows) != 1:
            raise ValueError("incident requires one original case per batch")
        alias, fingerprint, _ = rows[0]
        if alias in seen:
            raise ValueError("duplicate incident case")
        seen.add(alias)
        path = batch / ("physical-canary-" + alias) / "case.json"
        proof = correlate(read_json(path), events, observations)
        if proof:
            proposals.append({"alias": alias, "input_sha256": fingerprint,
                              "case_sha256": sha256(path), "batch": str(batch), **proof})
    check()
    return {"schema": SCHEMA, "candidate_image": image, "candidate_commit": commit,
            "lease_journal_sha256": lease_sha, "watchdog_journal_sha256": watchdog_sha,
            "proposals": proposals, "qualification_claim": False}


def recover_reviewed(rows, batches, image, commit, *, incident, incident_sha,
                     snapshot, lease_sha, watchdog_sha, reviewer, retries,
                     scorer=score_final_max):
    incident = Path(incident)
    if (not isinstance(reviewer, str) or not reviewer.strip()
            or incident.resolve() != incident or sha256(incident) != incident_sha):
        raise ValueError("explicit pinned RSS incident review required")
    declared = read_json(incident)
    originals = [Path(p["batch"]) for p in declared["proposals"]]
    if (not originals or len(set(originals)) != len(originals)
            or not set(originals) <= {Path(b).resolve() for b in batches}):
        raise ValueError("RSS incident not in original roster")
    actual = propose(originals, image, commit, snapshot, lease_sha, watchdog_sha, scorer=scorer)
    if actual != declared or sha256(incident) != incident_sha:
        raise ValueError("RSS incident reproduction differs")
    approved = {p["alias"]: p for p in actual["proposals"]}
    index = {r["id"]: r for r in rows}
    if len(index) != len(rows):
        raise ValueError("duplicate original roster")
    audit = []
    for b, pin in retries:
        batch = Path(b)
        if batch.resolve() != batch or sha256(batch/"results.jsonl") != pin:
            raise ValueError("RSS retry ledger differs")
        new = list(batch_rows(batch, image, commit, scorer=scorer))
        if len(new) != 1:
            raise ValueError("RSS retry must be singleton")
        alias, fingerprint, arm = new[0]
        proof = approved.pop(alias, None)
        row = index.get(alias)
        if proof is None or row is None:
            raise ValueError("RSS retry lacks original reviewed incident")
        old = list(batch_rows(Path(proof["batch"]), image, commit, scorer=scorer))
        if (fingerprint != proof["input_sha256"] or fingerprint != row["input_sha256"]
                or old != [(alias, fingerprint, row["results"]["ivanka"])]
                or not successful(arm)):
            raise ValueError("RSS retry is not successful same-input recovery")
        case = batch/("physical-canary-"+alias)/"case.json"
        cid = read_json(case)["guard"]["teardown"]["cid"]
        if cid in (proof["own_cid"], proof["foreign_cid"]):
            raise ValueError("RSS retry reused incident container")
        if sha256(batch/"results.jsonl") != pin:
            raise ValueError("RSS retry ledger changed during verification")
        index[alias] = {**row, "results": {**row["results"], "ivanka": arm}}
        audit.append({**proof, "reviewer": reviewer, "incident_sha256": incident_sha,
                      "retry_batch": str(batch), "retry_ledger_sha256": pin,
                      "retry_case_sha256": sha256(case), "retry_cid": cid,
                      "reviewed_recovery_accepted": True})
    return [index[k] for k in sorted(index)], audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", action="append", type=Path, required=True)
    for name in ("snapshot", "out"):
        p.add_argument("--"+name, type=Path, required=True)
    for name in ("image", "commit", "lease-sha256", "watchdog-sha256"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    doc = propose(a.batch, a.image, a.commit, a.snapshot, a.lease_sha256, a.watchdog_sha256)
    with a.out.open("x") as f:
        json.dump(doc, f, sort_keys=True, indent=2)
        f.write("\n")
    print("P0_RSS_COLLATERAL_PROPOSALS",len(doc["proposals"]))


if __name__ == "__main__":
    main()
