"""Read-only proposal for a very specific historical collateral observer race.

A proven-exited non-leader in a foreign pilot caused a measurement failure.
The own pilot's unsupported-lease observation must lie strictly inside its
matching stop-retirement/release window. This is correlation, not direct
evidence that readiness was withdrawn. Proposals never authorize recovery or launch.
An explicit pinned operator review may separately admit a verified retry.
"""
import argparse
import json
import math
from pathlib import Path

from benchmarks.fail_closed_guard import lease, teardown, watchdog
from .p0_watchdog_collateral import closed_pilot, event_digest, MAX_CLOSE_LAG_SECONDS
from .p0_physical_evidence import batch_rows, read_json
from .gate_metrics import successful
from .p1_full464_controller import sha256

SCHEMA = "ivanka.p0.exited-member-incident-proposal.v1"


def is_time(x):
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
               and e.get("proof") == proof and is_time(e.get("at_utc"))
               and start <= e["at_utc"] < end]
    if len(retired) != 1:
        return None
    own_errors = [e for e in observations if e.get("result") == "fail_closed"
                  and (e.get("worker") == ident or e.get("cid") == cid)]
    if len(own_errors) != 1:
        return None
    race = own_errors[0]
    if (race.get("worker") != ident or race.get("cid") is not None
            or race.get("reason") != "unsupported_lease"
            or race.get("lease_state") != "unsupported"
            or race.get("action") != "none" or race.get("observations") != {}
            or race.get("teardown") is not None or not is_time(race.get("at_utc"))
            or not retired[0]["at_utc"] < race["at_utc"] < end):
        return None
    near = [e for e in observations if e.get("result") == "fail_closed"
            and e is not race and is_time(e.get("at_utc"))
            and start <= e["at_utc"] <= end
            and end - e["at_utc"] <= MAX_CLOSE_LAG_SECONDS]
    if len(near) != 1:
        return None
    event = near[0]
    foreign = closed_pilot(events, event.get("cid"))
    if (foreign is None or event.get("cid") == cid
            or event.get("action") != "teardown"
            or event.get("reason") != "measurement_unavailable"
            or event.get("lease_state") != "bound"
            or event.get("worker") != foreign[0]["lease"]
            or event.get("durable_start") != foreign[0]["at_utc"]
            or not foreign[0]["at_utc"] <= event["at_utc"] <= foreign[1]["at_utc"]
            <= retired[0]["at_utc"]):
        return None
    obs = event.get("observations") or {}
    detail = obs.get("measurement_detail") or {}
    pid = detail.get("pid")
    leader = foreign[0].get("pid")
    if (type(pid) is not int or type(leader) is not int or pid <= 0 or leader <= 0
            or pid == leader or detail.get("pid_field") != pid
            or detail.get("scope") != "member" or detail.get("state") != "Z"
            or detail.get("exit_proven") is not True
            or detail.get("record_present") is not True
            or detail.get("identity_hash_present") is not True
            or detail.get("pid_ns_present") is not True
            or detail.get("rss_present") is not False
            or detail.get("structural_unavailable") is not False
            or type(detail.get("starttime")) is not int or detail["starttime"] <= 0
            or any(detail.get(k) is not None for k in
                   ("stat_first_error", "stat_second_error", "status_error"))):
        return None
    identity = (obs.get("controller") or {}).get("identity") or {}
    observed = identity.get("observed") or {}
    beat = obs.get("heartbeat") or {}
    if (observed.get("identity_matches") is not True
            or observed.get("present") is not True
            or beat.get("cid") != event["cid"] or beat.get("pid") != observed.get("pid")
            or not is_time(beat.get("age_seconds"))
            or not 0 <= beat["age_seconds"] <= watchdog.DEFAULT_HEARTBEAT_MAX_AGE):
        return None
    return {"own_cid": cid, "own_lease": ident,
            "own_active_event_sha256": event_digest(own[0]),
            "own_stop_retired_event_sha256": event_digest(retired[0]),
            "own_release_event_sha256": event_digest(own[1]),
            "own_race_event_sha256": event_digest(race),
            "foreign_cid": event["cid"], "foreign_lease": event["worker"],
            "foreign_decision_sha256": event_digest(event),
            "foreign_release_event_sha256": event_digest(foreign[1]),
            "own_close_lag_seconds": end - event["at_utc"],
            "interpretation": "consistent_with_foreign_exited_member_withdrawal",
            "historical_marker_observed_directly": False,
            "launch_authorized": False, "recovery_authorized": False}


def propose(batch, image, commit, snapshot, lease_sha, watchdog_sha):
    snapshot = Path(snapshot)
    pins = {lease.path(snapshot): lease_sha, watchdog.evidence_path(snapshot): watchdog_sha}
    def check():
        if any(p.resolve() != p or not p.is_file() or sha256(p) != pin
               for p, pin in pins.items()):
            raise ValueError("immutable incident journal pin differs")
    check()
    events, observations = lease.events(snapshot), watchdog.read_evidence(snapshot)
    rows = list(batch_rows(batch, image, commit))
    if len(rows) != 1:
        raise ValueError("incident requires one authenticated original case")
    alias, fingerprint, _ = rows[0]
    path = batch / ("physical-canary-" + alias) / "case.json"
    proof = correlate(read_json(path), events, observations)
    check()
    return {"schema": SCHEMA, "candidate_image": image, "candidate_commit": commit,
            "lease_journal_sha256": lease_sha, "watchdog_journal_sha256": watchdog_sha,
            "proposals": ([{"alias": alias, "input_sha256": fingerprint,
                            "case_sha256": sha256(path), "batch": str(batch.resolve()),
                            **proof}] if proof else []),
            "qualification_claim": False}


def recover_reviewed(rows, batches, image, commit, *, incident, incident_sha,
                     snapshot, lease_sha, watchdog_sha, reviewer, retry,
                     scorer=None):
    """Reproduce the exact proposal and admit only a successful fresh-CID retry."""
    from .p1_physical_score import score_final_max
    scorer = scorer or score_final_max
    incident = Path(incident)
    if (not isinstance(reviewer, str) or not reviewer.strip()
            or incident.resolve() != incident or sha256(incident) != incident_sha):
        raise ValueError("explicit pinned exited-member review required")
    declared = read_json(incident)
    proposals = declared.get("proposals")
    if not isinstance(proposals, list) or len(proposals) != 1:
        raise ValueError("review requires one exact incident proposal")
    original = Path(proposals[0]["batch"])
    if original not in {Path(b).resolve() for b in batches}:
        raise ValueError("incident not in original roster")
    actual = propose(original, image, commit, snapshot, lease_sha, watchdog_sha)
    if actual != declared or sha256(incident) != incident_sha:
        raise ValueError("exited-member incident reproduction differs")
    proof = actual["proposals"][0]
    batch, pin = Path(retry[0]), retry[1]
    if batch.resolve() != batch or sha256(batch / "results.jsonl") != pin:
        raise ValueError("exited-member retry ledger differs")
    new = list(batch_rows(batch, image, commit, scorer=scorer))
    old = list(batch_rows(original, image, commit, scorer=scorer))
    index = {r["id"]: r for r in rows}
    if len(index) != len(rows) or len(new) != 1 or len(old) != 1:
        raise ValueError("retry requires unique singleton case")
    alias, fingerprint, arm = new[0]
    row = index.get(alias)
    if (row is None or alias != proof["alias"]
            or fingerprint != proof["input_sha256"] or fingerprint != row["input_sha256"]
            or old[0] != (alias, fingerprint, row["results"]["ivanka"])
            or not successful(arm)):
        raise ValueError("retry is not successful same-input recovery")
    case = batch / ("physical-canary-" + alias) / "case.json"
    cid = read_json(case)["guard"]["teardown"]["cid"]
    if cid == proof["own_cid"] or cid == proof["foreign_cid"]:
        raise ValueError("retry reused incident container")
    if sha256(batch / "results.jsonl") != pin:
        raise ValueError("retry ledger changed during verification")
    index[alias] = {**row, "results": {**row["results"], "ivanka": arm}}
    audit = {**proof, "reviewer": reviewer, "incident_sha256": incident_sha,
             "retry_batch": str(batch), "retry_ledger_sha256": pin,
             "retry_case_sha256": sha256(case), "retry_cid": cid,
             "reviewed_recovery_accepted": True}
    return [index[k] for k in sorted(index)], [audit]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("batch", "snapshot", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("image", "commit", "lease-sha256", "watchdog-sha256"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    doc = propose(a.batch, a.image, a.commit, a.snapshot, a.lease_sha256, a.watchdog_sha256)
    with a.out.open("x") as f:
        json.dump(doc, f, sort_keys=True, indent=2)
        f.write("\n")
    print("P0_EXITED_MEMBER_PROPOSALS", len(doc["proposals"]))


if __name__ == "__main__":
    main()
