"""Prove an interrupted watchdog preflight issued no execution authority."""
import json
from pathlib import Path
import re

from benchmarks.fail_closed_guard import lease, resource_pool
from scripts import core_parallel_campaign as core

REASONS = frozenset(("watchdog_failed", "watchdog_unavailable"))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def absent(path):
    return not path.exists() and not path.is_symlink()


def ordinary(path):
    return path.is_file() and not path.is_symlink() and path.resolve() == path


def proof(row, home, *, doc, batch, index, campaign):
    """Accept only a canonical stopped --check and no grant/lease history.

    The caller holds the stopped lane lock and has verified the campaign's
    exact identity. This does not change the old refusal or issue a new slot.
    Any ambiguous attempt, different reason or inconsistent binding refuses.
    """
    require(row.get("status") == "preflight_refused"
            and row.get("returncode") == 2 and not row.get("deferred_attempts")
            and not any(k in row for k in ("evidence_root", "requested_utc", "child_returncode")),
            "not a no-dispatch preflight refusal")
    require(home.is_dir() and home.resolve() == home
            and {p.name for p in home.iterdir()} == {"controller.log", "check"},
            "preflight attempt has execution artifacts")
    check = home / "check"
    manifest_path = check / "prepared_manifest.json"
    log = home / "controller.log"
    require(check.is_dir() and check.resolve() == check
            and {p.name for p in check.iterdir()} == {manifest_path.name}
            and ordinary(manifest_path) and ordinary(log) and log.stat().st_size <= 16384,
            "preflight proof files differ")
    lines = log.read_text().splitlines()
    errors = [line.split(": error: gate failed closed: live watchdog readiness failed: ", 1)[1]
              for line in lines if ": error: gate failed closed: live watchdog readiness failed: " in line]
    require(len(errors) == 1 and errors[0] in REASONS
            and lines[-1].endswith(": error: gate failed closed: live watchdog readiness failed: " + errors[0]),
            "not a known exact watchdog readiness refusal")
    case = row["case"]
    owner = f'{doc["owner"]}-{index:04d}-{case}'
    preliminary = json.loads(manifest_path.read_bytes())
    grant = Path(preliminary["paths"]["slot_auth"])
    auth = core.runner.SLOT_AUTH_ROOT
    root = Path(core.runner.DEFAULT_LEASE_ROOT)
    require(grant.parent == auth / "parallel-grants" and grant.resolve() == grant
            and re.fullmatch(r"[0-9a-f]{64}\.json", grant.name)
            and absent(grant), "preflight grant exists or has wrong identity")
    rival = None if batch["tool"] == "ivanka" else {
        "tool": batch["tool"], "attestation_sha256": batch["receipt_sha256"]}
    manifest = core.check_manifest(manifest_path, case=case, image=batch["image"],
        commit=batch["source"], owner=owner, contract=campaign["parallel_contract"],
        grant=grant, calibration_sha=batch.get("plan_sha256"), rival=rival)
    require(manifest["paths"]["evidence_root"] == str(check)
            and manifest["paths"]["lease_root"] == str(root)
            and manifest["paths"]["lock"] == str(root / ".global-worker.lock"),
            "preflight manifest path binding differs")
    ledger = auth / core.runner.SLOT_LEDGER_NAME
    require(ordinary(ledger), "operator ledger unavailable")
    with resource_pool.locked(auth / core.runner.SLOT_AUTH_LOCK.name):
        for line in ledger.read_text().splitlines():
            event = json.loads(line)
            require(event["schema"] == "ivanka.p1.slot-consumption.v1",
                    "operator ledger schema differs")
            require(event["slot_sha256"] != grant.stem and event["owner"] != owner,
                    "preflight slot was consumed")
        require(absent(grant), "preflight grant appeared")
    with resource_pool.locked(root / ".resource-pool.lock"):
        require(not any(lease._owner_of(e) == owner or e.get("lease") == owner
                        for e in lease.events(root)), "preflight lease history exists")
        _, digest = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(), "claim directory unavailable")
        for path in directory.iterdir():
            claim, _ = resource_pool._parse(path, digest)
            require(claim["lease_owner"] != owner and claim["lease_id"] != owner,
                    "preflight claim exists")
    require(absent(home / "request.json") and absent(home / "result"),
            "preflight execution appeared")
    return {"case": case, "owner": owner, "reason": errors[0],
            "log_sha256": core.sha(log), "manifest_sha256": core.sha(manifest_path),
            "slot_sha256": grant.stem, "execution_authority_absent": True}
