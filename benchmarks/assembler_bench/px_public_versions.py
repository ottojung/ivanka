"""Keep superseded assembler versions separate from active results."""
import copy
import json

from . import px_cohort_scheduler as sched
from .px_version_archive import SCHEMA, MEASURED_SCHEMA, archive_path


def _archived_failure(root, tool, case, old_image, entries):
    cohort = "physical" if case["cohort"] == "real" else case["cohort"]
    identifier = sched.receipt_id({"tool_id": tool, "cohort": cohort,
                                   "alias": "PX-" + case["canonical_alias"]})
    path = root / "receipts" / (identifier + ".json")
    if identifier not in entries or sched.sha256_file(path) != entries[identifier]:
        raise ValueError("historical public case lacks its archived receipt")
    receipt = json.loads(path.read_bytes())
    from . import px_failed_history as failed_history
    failed_history.validate(case)
    # A history-bearing row publishes an earlier attempt at top level, while
    # the archived canonical receipt is the newest attempt.
    observed = failed_history.latest(case)
    if (case.get("outcome") != "failure" or case.get("score") is not None
            or case.get("image_sha256") != old_image
            or receipt.get("tool_id") != tool or receipt.get("cohort") != cohort
            or receipt.get("alias") != "PX-" + case["canonical_alias"]
            or receipt.get("image_sha256") != old_image
            or receipt.get("outcome") != "failure" or receipt.get("terminal") is not True
            or receipt.get("attempt", 1) != observed.get("attempt", 1)
            or receipt.get("failure_reason") != observed.get("failure_reason")
            or receipt.get("input_sha256") != observed.get("input_sha256")
            or receipt.get("adapter_commit") != observed.get("adapter_commit")
            or receipt.get("source_commit") != observed.get("source_commit")):
        raise ValueError("historical public case disagrees with archived failure")


def archive_failed_cases(root, report, item, new_image):
    """Retire the old, receipt-proven version of a tool.

    The original public evidence survives verbatim under previous_versions.
    A measured predecessor requires the explicit measured transition marker.
    The new image starts with an empty active case list.
    """
    tool, old_image = item["id"], item["image_sha256"]
    archive = archive_path(root, tool, old_image)
    marker_path = archive / "transition.json"
    marker = json.loads(marker_path.read_bytes())
    if (marker.get("schema") not in (SCHEMA, MEASURED_SCHEMA) or marker.get("tool_id") != tool
            or marker.get("previous_image_sha256") != old_image
            or marker.get("next_image_sha256") != new_image
            or marker.get("archive_index_sha256") != sched.sha256_file(sched.index_path(archive))):
        raise ValueError("new image lacks its bound version transition")
    entries = sched._load_index(archive)
    rows = [sample for run in report.get("runs", []) for sample in run["samples"]]
    measured = marker["schema"] == MEASURED_SCHEMA
    if measured:
        from .px_measured_public import measured_cases
        history, pilot_only = measured_cases(archive, marker, item, report)
    else:
        for case in item.get("cases", []):
            _archived_failure(archive, tool, case, old_image, entries)
        if any(row.get("score", {}).get(tool) is not None
               or row.get("seconds", {}).get(tool) is not None for row in rows):
            raise ValueError("cannot reset a previously measured image")
        history = item.get("cases", [])
    snapshot = {k: copy.deepcopy(item[k]) for k in (
        "source_commit", "adapter_commit", "source_branch", "source_url",
        "image_sha256", "pilot", "status", "cases") if k in item}
    snapshot["cases"] = copy.deepcopy(history)
    if measured:
        if pilot_only:
            snapshot["pilot_only_cases"] = copy.deepcopy(pilot_only)
        snapshot["measured_cases_sha256"] = marker["measured_cases_sha256"]
        if marker.get("previous_pilot_sha256"):
            snapshot["previous_pilot_sha256"] = marker["previous_pilot_sha256"]
    snapshot["transition_sha256"] = sched.sha256_file(marker_path)
    snapshot["archive_index_sha256"] = marker["archive_index_sha256"]
    item.setdefault("previous_versions", []).append(snapshot)
    item["cases"] = []
    item["status"] = "pending"
    for row in rows:
        failures = row.get("failures", [])
        if measured:
            for key in ("score", "seconds"):
                if tool in row.get(key, {}):
                    row[key][tool] = None
        row.get("measurement_evidence", {}).pop(tool, None)
        row.get("diagnostics", {}).pop(tool, None)
        was_failed = tool in failures
        if was_failed:
            failures.remove(tool)
        if (measured or was_failed) and not failures:
            row["outcome"] = "success" if any(
                v is not None for v in row.get("score", {}).values()) else "pending"
