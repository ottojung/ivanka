"""Keep superseded all-failed assembler versions separate from active results."""
import copy
import json

from . import px_cohort_scheduler as sched
from .px_version_archive import SCHEMA, archive_path


def _archived_failure(root, tool, case, old_image, entries):
    cohort = "physical" if case["cohort"] == "real" else case["cohort"]
    identifier = sched.receipt_id({"tool_id": tool, "cohort": cohort,
                                   "alias": "PX-" + case["canonical_alias"]})
    path = root / "receipts" / (identifier + ".json")
    if identifier not in entries or sched.sha256_file(path) != entries[identifier]:
        raise ValueError("historical public case lacks its archived receipt")
    receipt = json.loads(path.read_bytes())
    if (case.get("outcome") != "failure" or case.get("score") is not None
            or case.get("image_sha256") != old_image
            or receipt.get("tool_id") != tool or receipt.get("cohort") != cohort
            or receipt.get("alias") != "PX-" + case["canonical_alias"]
            or receipt.get("image_sha256") != old_image
            or receipt.get("outcome") != "failure" or receipt.get("terminal") is not True
            or receipt.get("failure_reason") != case.get("failure_reason")
            or receipt.get("input_sha256") != case.get("input_sha256")
            or receipt.get("adapter_commit") != case.get("adapter_commit")
            or receipt.get("source_commit") != case.get("source_commit")):
        raise ValueError("historical public case disagrees with archived failure")


def archive_failed_cases(root, report, item, new_image):
    """Retire only the old, receipt-proven failed version of a tool.

    The original public evidence survives verbatim under previous_versions.
    No old score may disappear; the new image starts with an empty case list.
    """
    tool, old_image = item["id"], item["image_sha256"]
    archive = archive_path(root, tool, old_image)
    marker_path = archive / "transition.json"
    marker = json.loads(marker_path.read_bytes())
    if (marker.get("schema") != SCHEMA or marker.get("tool_id") != tool
            or marker.get("previous_image_sha256") != old_image
            or marker.get("next_image_sha256") != new_image
            or marker.get("archive_index_sha256") != sched.sha256_file(sched.index_path(archive))):
        raise ValueError("new image lacks its bound failed-version transition")
    entries = sched._load_index(archive)
    for case in item.get("cases", []):
        _archived_failure(archive, tool, case, old_image, entries)
    # First validate every report cell; never erase a successful measurement.
    rows = [sample for run in report.get("runs", []) for sample in run["samples"]]
    if any(row.get("score", {}).get(tool) is not None
           or row.get("seconds", {}).get(tool) is not None for row in rows):
        raise ValueError("cannot reset a previously measured image")
    snapshot = {k: copy.deepcopy(item[k]) for k in (
        "source_commit", "adapter_commit", "source_branch", "source_url",
        "image_sha256", "pilot", "status", "cases") if k in item}
    snapshot["transition_sha256"] = sched.sha256_file(marker_path)
    snapshot["archive_index_sha256"] = marker["archive_index_sha256"]
    item.setdefault("previous_versions", []).append(snapshot)
    item["cases"] = []
    item["status"] = "pending"
    for row in rows:
        failures = row.get("failures", [])
        row.get("measurement_evidence", {}).pop(tool, None)
        row.get("diagnostics", {}).pop(tool, None)
        if tool not in failures:
            continue
        failures.remove(tool)
        if not failures:
            row["outcome"] = "success" if any(
                v is not None for v in row.get("score", {}).values()) else "pending"
