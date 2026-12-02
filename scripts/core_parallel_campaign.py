#!/usr/bin/env python3
"""Run an operator-approved core campaign via independent shared-pool grants.

Each exact candidate/case gets its own manifest, grant, evidence directory
and controller lease. There is no global STOP or exclusive worker wait.
This launcher is deliberately separate from scientific scoring/readback.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validated_cases(text):
    cases = text.split(",")
    if (not cases or len(set(cases)) != len(cases)
            or any(not re.fullmatch(r"[a-zA-Z0-9_-]+", case) for case in cases)):
        raise ValueError("explicit unique safe case IDs required")
    return cases


def check_manifest(path, *, case, image, commit, owner, contract, grant, calibration_sha=None, rival=None):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError("missing prepared manifest")
    doc = json.loads(p.read_bytes())
    if (doc.get("candidate_source_commit") != commit
            or doc.get("candidate_image") != image
            or doc.get("candidate_image_contract", {}).get("image_digest") != image
            or doc.get("explicit_case_list") != [case]
            or doc.get("owner") != owner
            or doc.get("parallel_contract") != contract
            or doc.get("paths", {}).get("slot_auth") != str(grant)
            or doc.get("spawned") is not False
            or doc.get("truth_used_at_assembly_time") is not False
            or doc.get("calibration", {}).get("plan_sha256") != calibration_sha
            or doc.get("calibration_rival") != rival):
        raise ValueError("prepared core manifest differs from exact request")
    return doc


def issue_grant(doc, *, slot, case, out, expires):
    grant = runner.parallel_slot_path(slot)
    grant.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # The checked manifest refers to a separate preparation directory.
    # Bind the exact fresh execution root, not the check directory.
    case_sha = hashlib.sha256(json.dumps([case], sort_keys=True).encode()).hexdigest()
    bindings = runner.slot_bindings(doc, case_sha)
    bindings["evidence_root"] = str(Path(out).resolve())
    bindings["image"] = doc["candidate_image_contract"]["image_digest"]
    record = dict(schema="ivanka.p1.operator-slot.v1", slot=slot,
                  expires_utc=expires, **bindings)
    resource_pool._create(grant, record)
    runner.verify_operator_slot(slot, path=grant, **bindings)
    return grant


def run_one(a, case, contract):
    home = a.out / case
    home.mkdir(mode=0o700)
    slot = a.owner + "-" + case + "-" + secrets.token_hex(8)
    owner = a.owner + "-" + case
    grant = runner.parallel_slot_path(slot)
    if sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256:
        raise ValueError("pinned campaign launcher/receipt drift")
    base = [a.python, str(a.runner), "--image", a.image, "--commit", a.commit,
            "--owner", owner, "--cases", case, "--parallel-priority", str(a.priority),
            "--watchdog-path", str(a.lease_root / ".watchdog-alive.json"),
            "--storage-conf", str(a.lease_root / "storage.conf"),
            "--lock", str(a.lease_root / ".global-worker.lock"),
            "--lease-root", str(a.lease_root), "--stop", runner.DEFAULT_STOP,
            "--slot", slot]
    rival = None
    if a.calibration_rival is not None:
        rival = {"tool": a.calibration_rival, "attestation_sha256": a.receipt_sha256}
        base += ["--calibration-rival", a.calibration_rival,
                 "--frozen-rival-attestation", str(a.receipt),
                 "--frozen-rival-attestation-sha256", a.receipt_sha256]
    else:
        base += ["--portable-postbuild-receipt", str(a.receipt),
                 "--portable-postbuild-receipt-sha256", a.receipt_sha256]
    if a.calibration_plan is not None:
        if sha(a.calibration_plan) != a.calibration_plan_sha256:
            raise ValueError("pinned calibration plan drift")
        base += ["--calibration-plan", str(a.calibration_plan),
                 "--calibration-plan-sha256", a.calibration_plan_sha256]
    check = home / "check"
    result = home / "result"
    with (home / "controller.log").open("x") as log:
        preflight = subprocess.run(base + ["--check", "--out", str(check)],
                                   stdout=log, stderr=subprocess.STDOUT)
        if preflight.returncode:
            return {"case": case, "status": "preflight_refused",
                    "returncode": preflight.returncode}
        doc = check_manifest(check / "prepared_manifest.json", case=case,
                             image=a.image, commit=a.commit, owner=owner,
                             contract=contract, grant=grant,
                             calibration_sha=a.calibration_plan_sha256, rival=rival)
        if not a.armed:
            return {"case": case, "status": "prepared"}
        if sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256:
            raise ValueError("pinned campaign launcher/receipt drift")
        issue_grant(doc, slot=slot, case=case, out=result,
                    expires=int(time.time()) + 3600)
        requested = time.time()
        request = {"schema": "ivanka.core.parallel-request.v1", "case": case,
                   "owner": owner, "requested_utc": requested,
                   "prepared_manifest_sha256": sha(check / "prepared_manifest.json"),
                   "parallel_contract": contract}
        resource_pool._create(home / "request.json", request)
        child = subprocess.run(base + ["--armed", "--out", str(result)],
                               stdout=log, stderr=subprocess.STDOUT)
    return {"case": case, "status": "controller_terminal",
            "returncode": child.returncode, "requested_utc": requested,
            "terminal_utc": time.time(), "evidence_root": str(result)}


def run_many(cases, slots, worker):
    """Launch a bounded ordered campaign; retain independent controller errors."""
    def attempt(case):
        try:
            return worker(case)
        except Exception as exc:
            # A controller failure is not a scientific result. Other exact
            # requests can finish naturally; report this case as unresolved.
            return {"case": case, "status": "controller_error",
                    "error": type(exc).__name__, "returncode": 1}
    with ThreadPoolExecutor(max_workers=slots) as pool:
        yield from pool.map(attempt, cases)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runner", type=Path, required=True)
    p.add_argument("--runner-sha256", required=True)
    p.add_argument("--image", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--receipt-sha256", required=True)
    p.add_argument("--cases", required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--lease-root", type=Path,
                   default=Path(runner.DEFAULT_LEASE_ROOT))
    p.add_argument("--priority", type=int, choices=(0, 1, 2), required=True)
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--armed", action="store_true")
    p.add_argument("--calibration-plan", type=Path, default=None)
    p.add_argument("--calibration-plan-sha256", default=None)
    p.add_argument("--calibration-rival", default=None)
    a = p.parse_args(argv)
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", a.owner):
        p.error("safe owner identity required")
    cases = validated_cases(a.cases)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit) or not re.fullmatch(r"[0-9a-f]{64}", a.image):
        p.error("exact immutable source and image required")
    if sha(a.runner) != a.runner_sha256 or sha(a.receipt) != a.receipt_sha256:
        p.error("exact launcher and receipt hash required")
    if ((a.calibration_plan is None) != (a.calibration_plan_sha256 is None)
            or (a.calibration_plan is not None and sha(a.calibration_plan) != a.calibration_plan_sha256)):
        p.error("exact calibration plan and digest required")
    if a.calibration_rival is not None:
        from benchmarks.expanded.calibration_rival import RIVALS, ATTESTATION_SHA256
        if (a.calibration_plan is None or a.calibration_rival not in RIVALS
                or a.receipt_sha256 != ATTESTATION_SHA256):
            p.error("frozen rival requires a pinned calibration-only request")
    a.parallel_priority = a.priority
    contract = runner.parallel_contract(a)
    budget, _ = resource_pool.read_budget(a.lease_root)
    a.out.mkdir(mode=0o700)
    resource_pool._create(a.out / "campaign.json", {
        "schema": "ivanka.core.parallel-campaign.v1", "owner": a.owner,
        "candidate_source_commit": a.commit, "candidate_image": a.image,
        "explicit_case_list": cases, "parallel_contract": contract,
        "runner_sha256": a.runner_sha256, "receipt_sha256": a.receipt_sha256,
        "armed": a.armed, "calibration_plan_sha256": a.calibration_plan_sha256,
        "calibration_rival": a.calibration_rival})
    rows = []
    # Every worker gets independent grants and directories. Exact shared-pool
    # admission remains authoritative even if an unrelated core producer races.
    for row in run_many(cases, budget.core_slots, lambda case: run_one(a, case, contract)):
        rows.append(row)
        print(json.dumps(row, sort_keys=True), flush=True)
    resource_pool._create(a.out / "controller-summary.json", {"controllers": rows})
    return int(any(r.get("returncode", 0) != 0 for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
