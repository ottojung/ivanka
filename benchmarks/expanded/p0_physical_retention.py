"""Retain physical cohort evidence after a completed exact-CID teardown."""
from pathlib import Path

from benchmarks.fail_closed_guard.binding import CID
from benchmarks.fail_closed_guard.teardown import valid_proof, _inspected
from benchmarks.retained_artifacts import (
    RetentionGateError, native_artifacts, seal_terminal_evidence, terminal_retire,
)


def retain_completed(folder, row, env, *, inspect=_inspected):
    """Preserve the scored result and native evidence before scratch retirement."""
    folder = Path(folder)
    guard = row.get("guard") or {}
    proof = guard.get("teardown") or {}
    cid = proof.get("cid", "")
    result = row["result"]
    if (guard.get("status") != "completed" or result.get("status") != "success"
            or not CID.fullmatch(cid) or not valid_proof(proof, cid)
            or result.get("container_dead") is not True):
        raise RetentionGateError("physical terminal guard not proven")
    if "conseq.csv" not in result["output_sha256"]:
        raise RetentionGateError("physical scored output missing")
    source = result["source_hashes"]
    metrics = {"outputs": {name: {"sha256": digest}
                           for name, digest in result["output_sha256"].items()}}
    # Check the exact pinned-store CID, not a possibly recycled container name.
    def dead():
        return inspect(env, cid) is False
    if not dead():
        raise RetentionGateError("physical candidate still exists")
    evidence, _ = seal_terminal_evidence(folder, {
        "metrics": metrics, "candidate": result, "guard": guard,
        "native_outputs": native_artifacts(folder),
    }, source)
    return terminal_retire(folder, evidence_path=evidence,
                           container_dead=dead, source_hashes=source)
