#!/usr/bin/env python3
"""Run a serial development campaign and one proven no-spawn recovery.

The ordinary controller owns admission and publication registration. A
nonzero result is not retry authority: only the existing strict capacity
refusal proof can construct the fresh successor. Never rerun a started
arm, reuse a grant, mutate an old receipt, or claim qualification.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402
from scripts import p1_development_campaign as campaign  # noqa: E402
from scripts import p1_development_capacity_recovery as recovery  # noqa: E402

SCHEMA = "ivanka.p1.resilient-development-campaign.v1"


def fresh(path):
    return path.is_absolute() and path.resolve() == path and recovery.absent(path)


def launch(manifest, pin, out, wait):
    return subprocess.run(
        [sys.executable, str(BASE / "scripts/p1_development_campaign.py"),
         "--manifest", str(manifest), "--manifest-sha256", pin,
         "--out", str(out), "--slots", "1",
         "--admission-wait-seconds", str(wait), "--armed"],
        cwd=BASE, check=False).returncode


def run(manifest, pin, out, wait, *, execute=launch, prove=recovery.prepare):
    """At most two closed serial campaigns, with explicit immutable lineage."""
    out = Path(out)
    lock = out.with_name(out.name + "-resilient.lock")
    campaign.d.require(out.is_absolute() and out.resolve() == out and out.parent.is_dir()
                       and not lock.is_symlink(), "invalid campaign root")
    with resource_pool.locked(lock, blocking=False):
        return run_locked(manifest, pin, out, wait, execute=execute, prove=prove)


def run_locked(manifest, pin, out, wait, *, execute, prove):
    dest = out.with_name(out.name + "-capacity-recovery")
    receipt = out.with_name(out.name + "-resilient.json")
    campaign.d.require(all(fresh(p) for p in (out, dest, receipt))
                       and out.parent.is_dir(), "fresh canonical campaign paths required")
    campaign.d.require(type(wait) is int and 1 <= wait <= 3600, "invalid wait bound")
    # Validate manifest bytes before any launch; the normal campaign does
    # the complete source/artifact/input and live guard preflight again.
    doc = recovery.read_pinned(manifest, pin)
    campaign.d.require(doc.get("schema") == campaign.SCHEMA, "not a development manifest")
    first = execute(manifest, pin, out, wait)
    result = {"schema": SCHEMA, "qualification_claim": False,
              "first": {"manifest_sha256": pin, "out": str(out), "returncode": first},
              "recovery": None}
    status = first
    if first != 0:
        summary = out / "controller-summary.json"
        try:
            summary = campaign.d.regular_path(summary)
            summary_pin = campaign.d.r.sha256(summary)
            proof = prove(manifest, pin, summary, summary_pin, dest)
            new_manifest = dest / "manifest.json"
            new_pin = proof["manifest_sha256"]
            campaign.d.require(proof["qualification_claim"] is False
                               and proof["prior_manifest_sha256"] == pin
                               and proof["prior_summary_sha256"] == summary_pin
                               and campaign.d.r.sha256(new_manifest) == new_pin,
                               "recovery proof identity differs")
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            result["recovery"] = {"status": "not_proven", "error": type(exc).__name__,
                                  "detail": str(exc)[:300]}
        else:
            # No third attempt: any failure in this fresh successor is
            # preserved and returned for explicit review.
            successor = dest / "execution"
            campaign.d.require(fresh(successor), "successor already exists")
            status = execute(new_manifest, new_pin, successor, wait)
            result["recovery"] = {"status": "executed", "prior_summary_sha256": summary_pin,
                                  "manifest_sha256": new_pin, "out": str(successor),
                                  "returncode": status}
    result["returncode"] = status
    resource_pool._create(receipt, result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return status


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--manifest-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--admission-wait-seconds", type=int, default=600)
    p.add_argument("--armed", action="store_true", required=True)
    a = p.parse_args(argv)
    return run(a.manifest, a.manifest_sha256, a.out, a.admission_wait_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
