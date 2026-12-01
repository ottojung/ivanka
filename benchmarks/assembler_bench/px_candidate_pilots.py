"""Validate exact guarded executions before preparing a replacement registry."""
import hashlib
import json

from fail_closed_guard import lease
from . import px_cohort_scheduler as sched, px_execution as ex
from . import px_timing_semantics as timing
from . import px_candidate_proof as proof


def bind_case(root, item, cohort, record):
    cases = ex.load_physical() if cohort == "physical" else ex.load_synthetic()
    case = next((c for c in cases if c.alias == record.get("alias")), None)
    proof.require(case is not None, "pilot alias is not a frozen case")
    hashes = case.input_hashes()
    proof.require(record.get("read_sha256") == hashes and record.get(
        "source_input_sha256") == hashlib.sha256(
            json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
        "pilot read-pair hashes differ")
    if cohort == "physical":
        identifier = sched.receipt_id(dict(tool_id=item["id"], cohort=cohort,
                                           alias=case.alias))
        arm = sched.arm_from_receipt(root, identifier)
        proof.require(arm is not None, "prior failed physical receipt missing")
        original = sched.verify_receipt(root, arm)
        image_proof = proof.read(item["image_evidence"]["path"])
        proof.require(original.get("outcome") == "failure"
                      and original.get("image_sha256") == image_proof.get("parent_image_sha256")
                      and original.get("source_commit") == image_proof.get("source_commit")
                      and original.get("adapter_commit") == image_proof.get("adapter_commit")
                      and record.get("selection") == "prior_failed_physical"
                      and original.get("input_sha256") == hashes
                      and record.get("original_image_sha256") == original.get("image_sha256")
                      and record.get("original_failed_receipt_sha256") ==
                      sched.sha256_file(sched.receipt_path(root, arm)),
                      "pilot does not bind the original failed physical observation")
    else:
        manifest = proof.read(sched.SYNTHETIC_COHORT)
        original = next(c for c in manifest["cases"] if c["id"] == case.source_id)
        expected = {mate: original["sha256"][f"reads/{mate}.fastq.gz"]
                    for mate in ("R1", "R2")}
        proof.require(hashes == expected and record.get("selection") ==
                      "first_untouched_synthetic"
                      and record.get("original_failed_receipt_sha256") is None,
                      "pilot does not bind the frozen synthetic input")
    return case


def verify_guard(root, item, record):
    path, state = proof.runner(root, item["id"], record.get("run_receipt_sha256"))
    cid = record.get("bound_cid")
    proof.require(isinstance(cid, str) and sched.SHA256.fullmatch(cid),
                  "invalid pilot container ID")
    cleanup = state.get("pilot_cleanup") or {}
    proof.require(state.get("tool") == item["id"] and state.get("mode") == "pilot"
                  and state.get("status") == "finished" and state.get("exit_code") == 0
                  and state.get("bound_cid") == cid
                  and cleanup.get("pilot_container_id") == cid
                  and cleanup.get("fresh_absence_check") is True
                  and not state.get("pilot_cleanup_error")
                  and state.get("lease_state") != "active_unreleased"
                  and record.get("fresh_absence_check") is True
                  and record.get("container_removed") == cleanup.get("container_removed")
                  and record.get("run_log_sha256") == state.get("log_sha256")
                  and sched.sha256_file(path.with_suffix(".log")) == state.get("log_sha256")
                  and record.get("peak_rss_bytes") == state.get("peak_rss_bytes")
                  and isinstance(state.get("kernel_accounting"), dict)
                  and record.get("kernel_accounting") == state.get("kernel_accounting"),
                  "guarded pilot receipt or cleanup differs")
    event = lease.latest(lease.events(root)).get(path.stem.removeprefix("run-"), {})
    proof.require(event.get("state") == "released" and event.get("cid") == cid
                  and event.get("proof") == cleanup, "pilot lease not proven released")
    return path, state


def verify(root, staging, item, cohort, launch_source, *, events_log=None, name=None):
    image = item["image_sha256"]
    path = staging / f"pilot-{image[:16]}-{cohort}.json"
    proof.require(path.is_file() and not path.is_symlink(), "pilot receipt missing or unsafe")
    record = proof.read(path)
    proof.require(record.get("status") == "success"
                  and record.get("recorded_status") == "finished"
                  and record.get("recorded_exit_code") == 0
                  and record.get("failure_reason") is None
                  and record.get("image_sha256") == image,
                  "pilot is not a successful execution of the replacement image")
    case = bind_case(root, item, cohort, record)
    run, state = verify_guard(root, item, record)
    if "container_name" in state:
        recorded_name = state["container_name"]
        proof.require(isinstance(recorded_name, str), "invalid pilot name")
        proof.require(name is None or name == recorded_name,
                      "explicit name differs from guarded receipt")
        name = recorded_name
    else:
        # Legacy receipts did not persist the token. Explicit names or the
        # historical event are accepted only if the exact argv digest matches.
        name = name or proof.name_from_events(events_log, record["bound_cid"], item["id"])
    output = staging / "pilot-outputs" / image / cohort
    argv_sha = proof.verify_command(root, item["id"], image, case, output,
                                    launch_source, name, run, state)
    final = ex.final_max(output)
    proof.require(final is not None and final.is_file() and not final.is_symlink()
                  and final.resolve().is_relative_to(output.resolve())
                  and sched.sha256_file(final) == record.get("output_sha256"),
                  "pilot final MAX artifact differs")
    clock = timing.parse_clock((output / "timing.json").read_bytes())
    proof.require(clock is not None and clock == (record.get("seconds"),
                                                  record.get("timing")),
                  "pilot timer evidence differs")
    manifest = (sched.PHYSICAL_MANIFEST_SHA256 if cohort == "physical"
                else sched.SYNTHETIC_COHORT_SHA256)
    return dict(record, canonical_alias=case.alias,
                canonical_manifest_sha256=manifest,
                conseq_sha256=record["output_sha256"],
                pilot_container_removed=True, candidate_receipt_sha256=sched.sha256_file(path),
                argv_sha256=argv_sha, container_name=name)
