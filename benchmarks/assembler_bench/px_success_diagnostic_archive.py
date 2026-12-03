"""Lossless maintenance of unscored diagnostics of proven successful PX arms."""
import logging
from pathlib import Path

from benchmarks.retained_artifacts import _load_sealed_evidence, _verify_metrics
from fail_closed_guard import resource_pool
from . import px_attempt_retention as proof
from . import px_cohort_scheduler as sched
from . import px_failure_diagnostic_archive as archive
from .px_retention import (_arm_from_receipt, _observed_dead, _verified_json,
                           arm_output_dir, diagnostics_complete)


def bind(root, receipt_path, reports, leases, dead):
    record = proof._read(receipt_path)
    arm = _arm_from_receipt(record)
    if (record.get("outcome") != "success" or record.get("failure_reason") is not None
            or receipt_path != sched.receipt_path(root, arm)
            or sched.verify_receipt(root, arm) != record):
        raise ValueError("not an exact terminal success")
    ident = sched.receipt_id(arm)
    claim = resource_pool._path(root, "px:" + ident)
    if claim.exists() or claim.is_symlink():
        raise ValueError("target has an outstanding resource claim")
    output = arm_output_dir(root, arm)
    if output.resolve() != output or not output.is_dir():
        raise ValueError("unsafe output directory")
    scratch = output / "scratch"
    if scratch.exists() or scratch.is_symlink():
        raise ValueError("scratch has not been retired")
    cid, binding = proof._bound_report(root, record, reports, leases, allow_success=True)
    sources = {"receipt": proof._sha(receipt_path),
               "launcher_log": record["runner_receipt_sha256"],
               "launcher_container_id": cid}
    for path in (root / "results" / (ident + "-results.json"),
                 root / "diagnostics" / (ident + ".json")):
        proof._regular(path)
        proof._regular(Path(str(path) + ".sha256"))
        value = _verified_json(path)
        if not isinstance(value, dict):
            raise ValueError("missing attested result")
        if path.parent.name == "diagnostics" and (
                not diagnostics_complete(value)
                or value.get("output_sha256") != record["output_sha256"]):
            raise ValueError("diagnostic evidence mismatch")
        sources[path.name] = proof._sha(path)
    seal = output / "terminal_evidence.json"
    evidence = _load_sealed_evidence(seal, sources)
    metrics = evidence["metrics"]
    outputs = metrics["outputs"]
    if (evidence.get("launcher_container_id") != cid or "failure" in evidence
            or outputs[sched.MAX_ARTIFACT].get("sha256") != record["output_sha256"]
            or not dead(root, cid)):
        raise ValueError("terminal success seal or dead-container proof differs")
    _verify_metrics(metrics, output)
    return output, {"receipt": sources["receipt"], "seal": proof._sha(seal),
                    "cid": cid, "scored_outputs": sorted(outputs), **binding}


def after_parallel_terminal(root, arm):
    """Best effort; never change an execution outcome."""
    root = Path(root).resolve()
    try:
        receipt = sched.verify_receipt(root, arm)
        if not receipt or receipt.get("outcome") != "success":
            return
        output = arm_output_dir(root, arm)
        if output.resolve() != output or not output.is_dir() or not archive.candidates(output):
            return
        archive.archive_receipt(root, sched.receipt_path(root, arm), apply=True,
                                emit=lambda line: logging.info("PX success archive %s", line),
                                dead=_observed_dead, success=True)
    except archive.REFUSALS as exc:
        logging.warning("PX success archive deferred %s: %s", sched.receipt_id(arm), exc)
