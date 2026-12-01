"""Retire an explicitly measured version while preserving its exact evidence."""
from . import px_cohort_scheduler as sched
from . import px_timing_semantics as timing
from .px_measured_history import check_snapshot


def case_key(case):
    return case["cohort"], case["canonical_alias"]


def row_key(run, row):
    alias, cohort = row["alias"], run["cohort"]
    if cohort == "combined":
        cohort = "real" if alias.startswith("R-") else "synthetic"
        alias = alias.split("-", 1)[-1]
    return cohort, alias


def check_case(old, expected):
    # No field may disappear or drift in a version change. Complex legacy
    # retry evidence that cannot be reconstructed exactly remains blocked.
    # Allow only the newly attested additive failure field, if a publisher
    # has not yet seen it. Preserve all prior fields byte-for-byte.
    if old != expected:
        from .px_failed_accounting import extend
        old_copy = dict(old)
        if not extend(old_copy, expected):
            raise ValueError("historical case differs from verified archive")
        return old_copy
    return old


def measured_cases(archive, marker, item, report):
    rows = check_snapshot(archive, marker)
    entries = sched._load_index(archive)
    # Recheck every archived receipt, not just the hash of its index.
    for case in rows:
        cohort = "physical" if case["cohort"] == "real" else case["cohort"]
        name = sched.receipt_id({"tool_id": item["id"], "cohort": cohort,
                                 "alias": "PX-" + case["canonical_alias"]})
        arm = sched.arm_from_receipt(archive, name)
        if arm is None:
            raise ValueError("historical snapshot lacks indexed receipt")
        receipt = sched.verify_receipt(archive, arm)
        for key in ("outcome", "image_sha256", "source_commit", "adapter_commit",
                    "input_sha256", "output_sha256", "failure_reason"):
            if receipt.get(key) != case.get(key):
                raise ValueError("historical snapshot differs from receipt: " + key)
    indexed = {case_key(c): c for c in rows}
    if len(indexed) != len(rows) or len(rows) != len(entries):
        raise ValueError("historical case snapshot incomplete or duplicated")
    for old in item.get("cases", []):
        expected = indexed.get(case_key(old))
        if expected is None:
            raise ValueError("historical case missing from verified archive")
        checked = check_case(old, expected)
        # Existing public readings survive verbatim, not reserialized with
        # new diagnostics. Unpublished terminal observations are added.
        indexed[case_key(old)] = checked
    tool = item["id"]
    for run in report.get("runs", []):
        for row in run["samples"]:
            score = row.get("score", {}).get(tool)
            seconds = row.get("seconds", {}).get(tool)
            failed = tool in row.get("failures", [])
            if score is None and seconds is None and not failed:
                continue
            case = indexed.get(row_key(run, row))
            if (case is None or score != case["score"]
                    or seconds != timing.comparable_seconds(case)
                    or failed != (case["outcome"] == "failure")):
                raise ValueError("historical report cell differs from archived case")
            proof = row.get("measurement_evidence", {}).get(tool, {})
            if proof.get("image_sha256") != item["image_sha256"]:
                raise ValueError("historical report image differs from archived case")
            if case.get("diagnostics") and row.get("diagnostics", {}).get(tool) != case["diagnostics"]:
                raise ValueError("historical report diagnostics differ from archived case")
    return [indexed[key] for key in sorted(indexed)]
