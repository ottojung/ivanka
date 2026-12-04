"""Explicitly reviewed scratch-loss incidents, never automatic retries.

A missing intermediate during a documented external deletion window is
consistent with scratch loss, not proof of who deleted it. Bind the original
failure and its raw log/timing receipts; require a separate reviewed same-input
successful attempt. No score, resource, or general failure policy changes.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re

from .calibration_execution import MATES
from .gate_metrics import successful
from .p0_physical_evidence import batch_rows, read_json
from .p1_full464_controller import sha256
from .p1_physical_score import score_final_max

SCHEMA = "ivanka.p0.scratch-loss-incident.v1"
MISSING = re.compile(r"FileNotFoundError: \[Errno 2\] No such file or directory: '/results/scratch/(trimmed[12]\.fastq)'")
STAMP = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d{3}\[")


def timestamp(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset().total_seconds() != 0:
        raise ValueError("incident window must be UTC")
    return t


def proof(batch, image, commit, start, end, *, scorer=score_final_max):
    start, end = timestamp(start), timestamp(end)
    if not 0 < (end-start).total_seconds() <= 300:
        raise ValueError("scratch incident window must be narrow")
    batch = Path(batch)
    if batch.resolve() != batch:
        raise ValueError("scratch incident batch must be canonical")
    arms = list(batch_rows(batch, image, commit, scorer=scorer))
    if len(arms) != 1:
        raise ValueError("scratch incident requires singleton failure")
    alias, fingerprint, arm = arms[0]
    folder = batch / ("physical-canary-" + alias)
    row = read_json(folder / "case.json")
    guard = row["guard"]
    if (arm.get("status") != "failed" or arm.get("error") != "ValueError: invalid in-container timing"
            or guard.get("status") != "completed" or arm.get("guard_error") is not None
            or arm.get("exit_code") != 1 or arm.get("returncode") != 1
            or arm.get("container_dead") is not True or arm.get("score") is not None
            or guard["teardown"].get("method") != "exact_cid_inspect"):
        raise ValueError("not the reviewed scratch-loss failure shape")
    checked = timestamp(guard["teardown"]["absence_proof"]["checked_at_utc"])
    if not start <= checked <= end:
        raise ValueError("teardown outside incident window")
    source = arm["source_hashes"]
    if set(row["case_hashes"]) != set(MATES) or any(source.get(m) != row["case_hashes"][m] for m in MATES):
        raise ValueError("scratch incident input pin differs")
    pins = {}
    for name in ("podman.log", "timing.json"):
        p = folder / name
        if p.is_symlink() or not p.is_file() or sha256(p) != source.get(name):
            raise ValueError("scratch incident raw receipt differs")
        pins[name] = source[name]
    timing = read_json(folder / "timing.json")
    seconds = timing.get("seconds")
    if (timing.get("exit_code") != 1 or timing.get("timing_origin") != "micall_in_container_monotonic_v1"
            or type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds <= 0):
        raise ValueError("scratch incident timing differs")
    log = (folder / "podman.log").read_text()
    missing = set(MISSING.findall(log))
    errors = [line for line in log.splitlines() if line.startswith("FileNotFoundError:")]
    if len(missing) != 1 or not errors or any(not MISSING.fullmatch(line) for line in errors):
        raise ValueError("scratch incident log lacks exact missing intermediate")
    merge = log.find("Running merge_for_entropy")
    g2p = log.find("Running fastq_g2p")
    absent = log.find("FileNotFoundError:")
    if not 0 <= merge < g2p < absent:
        raise ValueError("scratch incident stage order differs")
    timestamps = [datetime.fromisoformat(m.group(1)).replace(tzinfo=timezone.utc)
                  for line in log.splitlines() if (m := STAMP.match(line))]
    if not timestamps or not all(start <= t <= end for t in timestamps):
        raise ValueError("scratch incident log outside reviewed UTC window")
    if any(sha256(folder / n) != p for n, p in pins.items()):
        raise ValueError("scratch incident changed during verification")
    return {"alias": alias, "batch": str(batch), "input_sha256": fingerprint,
            "case_sha256": sha256(folder / "case.json"), "ledger_sha256": sha256(batch / "results.jsonl"),
            "cid": guard["teardown"]["cid"], "raw_receipt_sha256": pins,
            "missing_intermediate": next(iter(missing)), "interpretation": "consistent_with_external_scratch_deletion",
            "deletion_observed_directly": False, "launch_authorized": False}


def proposal(batch, image, commit, start, end, *, scorer=score_final_max):
    return {"schema": SCHEMA, "candidate_image": image, "candidate_commit": commit,
            "window_start_utc": start, "window_end_utc": end,
            "failure": proof(batch, image, commit, start, end, scorer=scorer),
            "qualification_claim": False}


def recover_reviewed(rows, batches, image, commit, *, incident, incident_sha, reviewer, retry, scorer=score_final_max):
    incident = Path(incident)
    if not isinstance(reviewer, str) or not reviewer.strip() or incident.resolve() != incident or sha256(incident) != incident_sha:
        raise ValueError("explicit pinned scratch incident review required")
    declared = read_json(incident)
    original = Path(declared["failure"]["batch"])
    if original not in {Path(b).resolve() for b in batches}:
        raise ValueError("scratch incident not in original roster")
    actual = proposal(original, image, commit, declared["window_start_utc"], declared["window_end_utc"], scorer=scorer)
    if declared != actual or sha256(incident) != incident_sha:
        raise ValueError("scratch incident reproduction differs")
    p = actual["failure"]
    batch, pin = Path(retry[0]), retry[1]
    if batch.resolve() != batch or sha256(batch / "results.jsonl") != pin:
        raise ValueError("scratch retry ledger differs")
    arms = list(batch_rows(batch, image, commit, scorer=scorer))
    original_arms = list(batch_rows(original, image, commit, scorer=scorer))
    by_alias = {r["id"]: r for r in rows}
    if len(arms) != 1 or len(original_arms) != 1 or p["alias"] not in by_alias:
        raise ValueError("scratch retry must be singleton of original roster")
    alias, fingerprint, arm = arms[0]
    old = by_alias[p["alias"]]
    if (alias != p["alias"] or fingerprint != p["input_sha256"] or fingerprint != old["input_sha256"]
            or old["results"]["ivanka"] != original_arms[0][2] or not successful(arm)):
        raise ValueError("scratch retry is not successful same-input recovery")
    case = batch / ("physical-canary-" + alias) / "case.json"
    if read_json(case)["guard"]["teardown"]["cid"] == p["cid"]:
        raise ValueError("scratch retry reused original container")
    by_alias[alias] = {**old, "results": {**old["results"], "ivanka": arm}}
    return [by_alias[k] for k in sorted(by_alias)], [{**p, "reviewer": reviewer, "incident_sha256": incident_sha,
        "retry_batch": str(batch), "retry_ledger_sha256": pin, "retry_case_sha256": sha256(case)}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("batch", "image", "commit", "start", "end", "out"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    result = proposal(args.batch, args.image, args.commit, args.start, args.end)
    with Path(args.out).open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True); f.write("\n")
    print("SCRATCH_LOSS_PROPOSAL", result["failure"]["alias"])


if __name__ == "__main__":
    main()
