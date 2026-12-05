"""Reclaim disposable files from independently verified development diagnostics."""
import argparse
import json
from pathlib import Path

from benchmarks.expanded import p1_development_readback as readback
from benchmarks.expanded import p1_development_overlay as d
from benchmarks.fail_closed_guard import teardown
from benchmarks.retained_artifacts import (
    deletion_plan, native_artifacts, seal_terminal_evidence, terminal_retire,
)


def retire(plan_path, pin):
    measured = readback.verify(plan_path, pin)
    plan = readback.read(Path(plan_path))
    root = Path(plan["evidence_root"])
    arm = root / "outputs"
    d.require(arm.resolve() == arm and arm.is_dir(), "invalid output root")
    env = d.r.pinned_podman_env(d.r.SHARED_PX_BOUNDARY["storage_conf"])
    cid = measured["cid"]

    def dead():
        return teardown._inspected(env, cid) is False

    d.require(dead(), "exact development container still present")
    deletion_plan(arm)
    hashes = measured["output_sha256"]
    sources = {**hashes, "plan_sha256": pin,
               "diagnostic_sha256": measured["diagnostic_sha256"]}
    evidence = {
        "metrics": {"outputs": {k: {"sha256": v} for k, v in hashes.items()}},
        "native_outputs": native_artifacts(arm),
        "development_only": True, "qualification_claim": False,
    }
    receipt = arm / "terminal_evidence.json"
    if not receipt.exists():
        seal_terminal_evidence(arm, evidence, sources)
    report = terminal_retire(arm, evidence_path=receipt, container_dead=dead,
                             source_hashes=sources, compress_tables=False)
    d.require(readback.verify(plan_path, pin) == measured,
              "post-retention diagnostic readback differs")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--plan-sha256", required=True)
    a = p.parse_args()
    print(json.dumps(retire(a.plan, a.plan_sha256), sort_keys=True))


if __name__ == "__main__":
    main()
