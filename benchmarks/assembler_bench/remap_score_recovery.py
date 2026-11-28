"""Auditable recovery of a diagnostic post-hoc score from retained evidence.

A guarded remap case can finish cleanly while its post-hoc scorer aborts on a
panel/parser defect. The terminal receipt must stay immutable and truthful.
This module derives a SEPARATE recovery record from retained artifacts only:
the exact final MAX CSV, the in-container timing record, the digest-pinned
reference panel and the receipt's own source/image pins. It never launches
MiCall, never edits a receipt and never affects any qualification input.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from . import remap_pilot_controller as ctl
from . import remap_runner as runner

RECOVERY_SCHEMA = "ivanka.remap-diagnostic.score-recovery.v1"


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def recover_score_from_retained(*, attempt_dir, receipt: dict, panel_path,
                                expected_panel_sha: str | None = None,
                                expected_source_commit: str | None = None) -> dict:
    """Recover a score from retained artifacts; fail closed on any drift."""
    attempt = Path(attempt_dir)
    expected = dict(receipt)
    declared = expected.pop("receipt_sha256", None)
    if declared != runner.digest(expected):
        raise ValueError("recovery requires an authentic terminal receipt")
    if (receipt.get("status") != "failed"
            or not str(receipt.get("failure_reason") or "").startswith(
                "posthoc_scoring_error:")):
        raise ValueError("recovery requires a post-hoc scoring failure receipt")
    if receipt.get("qualification_claim") != "NONE" or receipt.get("de_novo") is not False:
        raise ValueError("recovery is diagnostic-only")

    panel_pin = str(receipt.get("reference", {}).get("panel_sha256") or "")
    if expected_panel_sha is not None and expected_panel_sha != panel_pin:
        raise ValueError("recovery panel pin disagrees with receipt")
    panel_file = Path(panel_path)
    panel_obj = json.loads(panel_file.read_bytes())
    from benchmarks.reference_panel import panel_sha256
    if panel_sha256(panel_obj) != panel_pin:
        raise ValueError("recovery reference panel digest drift")

    source = receipt.get("source") or {}
    image = receipt.get("image") or {}
    if expected_source_commit is not None and expected_source_commit != source.get("commit"):
        raise ValueError("recovery source commit disagrees with receipt")
    if (source.get("commit") != runner.SOURCE_COMMIT
            or source.get("sample_py_sha256") != runner.SAMPLE_PY_SHA256
            or source.get("projects_json_sha256") != runner.PROJECTS_JSON_SHA256):
        raise ValueError("recovery source pins disagree with frozen base")
    if (image.get("id") != runner.IMAGE_ID
            or image.get("digest") != runner.IMAGE_DIGEST):
        raise ValueError("recovery image pins disagree with frozen image")

    conseq = attempt / "conseq.csv"
    conseq_bytes = conseq.read_bytes()
    conseq_sha = _sha256_bytes(conseq_bytes)
    if conseq_sha != (receipt.get("outputs") or {}).get("conseq_csv_sha256"):
        raise ValueError("recovery final MAX digest drift")
    timing_bytes = (attempt / "timing.json").read_bytes()
    timing = json.loads(timing_bytes)
    if timing.get("timing_origin") != "micall_in_container_monotonic_v1":
        raise ValueError("recovery timing origin drift")
    if timing.get("exit_code") != 0:
        raise ValueError("recovery requires a successful in-container exit")
    execution_bytes = (attempt / "execution.json").read_bytes()
    execution = json.loads(execution_bytes)
    if (execution.get("returncode") != 0
            or not execution.get("final_max_present")
            or execution.get("final_max_sha256") != conseq_sha):
        raise ValueError("recovery execution record does not attest a clean run")
    guarded_bytes = (attempt / "guarded-execution.json").read_bytes()
    guarded = json.loads(guarded_bytes)
    if (guarded.get("status") != "finished"
            or guarded.get("unmount_verified") is not True
            or not guarded.get("bound_cid")):
        raise ValueError("recovery guarded execution lacks clean completion")
    resource_guard = guarded.get("guard_receipt") or {}
    teardown = resource_guard.get("teardown") or {}
    if (teardown.get("container_removed") is not True
            or teardown.get("fresh_absence_check") is not True
            or teardown.get("cid") != resource_guard.get("bound_cid")):
        raise ValueError("recovery lacks exact-CID teardown proof")
    if receipt.get("guard_bounds") != runner.GUARD:
        raise ValueError("recovery guard bounds disagree with frozen guard")
    seconds = timing.get("seconds")
    if (type(seconds) not in (int, float) or isinstance(seconds, bool)
            or not math.isfinite(seconds)
            or not 0 < seconds <= runner.GUARD["wall_seconds"]):
        raise ValueError("recovery runtime is not finite and bounded")

    scoring = ctl._score_physical(
        attempt, panel_path=str(panel_file), panel_sha256=panel_pin)
    score = scoring.get("score")
    if (type(score) not in (int, float) or isinstance(score, bool)
            or not math.isfinite(score) or score < 0):
        raise ValueError("recovered score is not finite and non-negative")

    return {
        "schema": RECOVERY_SCHEMA,
        "qualification_claim": "NONE",
        "diagnostic_only": True,
        "no_rerun": True,
        "original_receipt_sha256": declared,
        "original_failure_reason": receipt["failure_reason"],
        "run_id": receipt["run_id"],
        "alias": receipt["alias"],
        "cohort": receipt["cohort"],
        "recovered_score": float(score),
        "recovered_seconds": float(seconds),
        "scoring_method": scoring.get("method"),
        "best_reference": scoring.get("best_reference"),
        "evidence_sha256": {
            "original_receipt": declared,
            "conseq_csv": conseq_sha,
            "timing_json": _sha256_bytes(timing_bytes),
            "execution_json": _sha256_bytes(execution_bytes),
            "guarded_execution_json": _sha256_bytes(guarded_bytes),
            "reference_panel": panel_pin,
        },
        "conseq_csv_sha256": conseq_sha,
        "timing_json_sha256": _sha256_bytes(timing_bytes),
        "execution_json_sha256": _sha256_bytes(execution_bytes),
        "guarded_execution_json_sha256": _sha256_bytes(guarded_bytes),
        "guard_bound_cid": resource_guard.get("bound_cid"),
        "guard_teardown": teardown,
        "panel_sha256": panel_pin,
        "source_commit": source["commit"],
        "sample_py_sha256": source["sample_py_sha256"],
        "projects_json_sha256": source["projects_json_sha256"],
        "image_id": image["id"],
        "image_digest": image["digest"],
        "in_container_exit_code": 0,
        "timing_origin": timing.get("timing_origin"),
    }
