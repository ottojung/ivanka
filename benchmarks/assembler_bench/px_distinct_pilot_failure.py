"""Keep the pre-index pilot failure distinct from the canonical failed arm.

Only a hash-authenticated pilot, image, launcher and log chain can authorize
the historical snapshot. Never graft kernel or RSS readings onto another
execution merely because the assembler and sample alias are the same.
"""
import copy
import json
import re

from . import px_cohort_scheduler as sched
from . import uncovered_legacy_pilots as legacy

KEY = "previous_pilot_failure"
SHA = re.compile(r"[0-9a-f]{64}\Z")
SCHEMA = "ivanka.px.distinct-pilot-failure.v1"
PIN_KEYS = ("source_commit", "adapter_commit", "image_sha256")
SHARED = ("canonical_alias", "cohort", "canonical_manifest_sha256",
          "reference_panel_sha256", "score_origin", "input_sha256")


def digest(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def is_pilot(case):
    return (case.get("outcome") == "failure" and case.get("score") is None
            and digest(case.get("run_receipt_sha256"))
            and all(case.get(k) is None for k in PIN_KEYS)
            and "attempt" not in case)


def validate(case, pilot_sha):
    """Public-side structural and identity proof; no private paths."""
    proof = case.get(KEY)
    if proof is None:
        return
    if (not isinstance(proof, dict)
            or set(proof) != {"schema", "case", "pilot_receipt_sha256",
                              "pilot_run_log_sha256", "canonical_receipt_sha256",
                              "canonical_run_log_sha256"}
            or proof.get("schema") != SCHEMA
            or proof.get("pilot_receipt_sha256") != pilot_sha
            or not all(digest(proof[k]) for k in proof if k.endswith("_sha256"))
            or proof["pilot_run_log_sha256"] == proof["canonical_run_log_sha256"]):
        raise ValueError("invalid distinct pilot failure proof")
    prior = proof["case"]
    if (not isinstance(prior, dict) or not is_pilot(prior)
            or KEY in prior or "failed_attempt_kernel" in prior
            or case.get("outcome") != "failure" or case.get("score") is not None
            or case.get("runtime_seconds") is not None
            or prior.get("launcher_seconds") is not None
            or not prior.get("failure_reason") or not case.get("failure_reason")
            or not digest(prior.get("paired_input_sha256"))
            or any(prior.get(k) != case.get(k) for k in SHARED)):
        raise ValueError("distinct pilot failure identity differs")


def preserve(root, assembler, old, canonical, receipt):
    """Authenticate both executions before choosing the canonical cohort arm."""
    if not is_pilot(old) or assembler is None:
        return None
    tool = assembler["id"]
    cohort = "physical" if old["cohort"] == "real" else old["cohort"]
    proof = assembler["pilot"]
    pilot_sha = proof["pilot_receipt_sha256"]
    image_sha = proof["image_receipt_sha256"]
    def require(condition):
        if not condition:
            raise ValueError("distinct legacy pilot failure is not authenticated")
    require(digest(pilot_sha) and digest(image_sha)
            and proof["outcomes"][cohort] == "failure"
            and all(canonical.get(k) == assembler.get(k) == receipt.get(k)
                    for k in PIN_KEYS)
            and all(old.get(k) == canonical.get(k) for k in SHARED))
    pilot_path = legacy._matching(root, "receipts/pilot-" + tool + "-*.json", pilot_sha)
    pilot = json.loads(pilot_path.read_bytes())
    image_path = legacy._matching(root, "receipts/image-" + tool + "-*.json", image_sha)
    image = json.loads(image_path.read_bytes())
    arm = pilot[cohort]
    require(pilot["schema"] == "ivanka.exploratory.pilot.receipt.v1"
            and image["schema"] == "ivanka.exploratory.image.receipt.v1"
            and pilot["tool_id"] == image["tool_id"] == tool
            and pilot["image_receipt_sha256"] == image_sha
            and all(pilot[k] == image[k] == canonical[k] for k in PIN_KEYS)
            and arm["status"] == "failure" and arm.get("failure_reason")
            and (arm.get("canonical_alias") or arm.get("alias")) == receipt["alias"]
            and arm["canonical_manifest_sha256"] == old["canonical_manifest_sha256"]
            and arm["source_input_sha256"] == old["paired_input_sha256"]
            and arm["run_receipt_sha256"] == old["run_receipt_sha256"])
    runner = legacy._matching(root, "run-" + tool + "-*.json", arm["run_receipt_sha256"])
    state = json.loads(runner.read_bytes())
    cleanup = state.get("pilot_cleanup") or {}
    log = runner.with_suffix(".log")
    require(state["tool"] == tool and state["mode"] == "pilot"
            and state["status"] == "failed" and type(state["exit_code"]) is int
            and state["exit_code"] != 0 and cleanup.get("container_removed") is True
            and cleanup.get("fresh_absence_check") is True
            and not state.get("pilot_cleanup_error")
            and state.get("peak_rss_bytes") == old.get("peak_rss_bytes")
            and legacy._within(log, root)
            and state["log_sha256"] == arm["run_log_sha256"] == legacy.sha(log)
            and receipt["runner_receipt_sha256"] != state["log_sha256"])
    bound = sched.arm_from_receipt(root, sched.receipt_id(receipt))
    require(bound is not None and sched.verify_receipt(root, bound) == receipt
            and receipt["outcome"] == "failure")
    result = dict(canonical, **{KEY: {
        "schema": SCHEMA, "case": copy.deepcopy(old),
        "pilot_receipt_sha256": pilot_sha,
        "pilot_run_log_sha256": state["log_sha256"],
        "canonical_receipt_sha256": sched.sha256_file(sched.receipt_path(root, bound)),
        "canonical_run_log_sha256": receipt["runner_receipt_sha256"],
    }})
    validate(result, pilot_sha)
    return result


def verify_existing(root, assembler, old, candidate, receipt):
    """Idempotence: independently reproduce the full historical binding."""
    if KEY not in old:
        return False
    rebuilt = preserve(root, assembler, old[KEY]["case"], candidate, receipt)
    if rebuilt != old:
        raise ValueError("distinct pilot failure evidence changed")
    return True


def archive_binding(old, canonical, pilot, pilot_sha, tool):
    """An archived canonical row must retain its already-proven prior pilot."""
    if KEY not in old:
        return False
    validate(old, pilot_sha)
    prior = old[KEY]["case"]
    cohort = "physical" if prior["cohort"] == "real" else prior["cohort"]
    block = (pilot or {}).get(cohort) or {}
    if ({k: v for k, v in old.items() if k != KEY} != canonical
            or (pilot or {}).get("schema") != "ivanka.exploratory.pilot.receipt.v1"
            or pilot.get("tool_id") != tool
            or any(pilot.get(k) != canonical.get(k) for k in PIN_KEYS)
            or block.get("status") != "failure"
            or block.get("run_receipt_sha256") != prior["run_receipt_sha256"]
            or block.get("run_log_sha256") != old[KEY]["pilot_run_log_sha256"]
            or (block.get("canonical_alias") or block.get("alias")) != "PX-" + prior["canonical_alias"]
            or block.get("canonical_manifest_sha256") != prior["canonical_manifest_sha256"]
            or block.get("source_input_sha256") != prior["paired_input_sha256"]):
        raise ValueError("archived distinct pilot failure differs")
    return True
