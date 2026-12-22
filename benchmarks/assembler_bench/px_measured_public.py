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


def check_case(old, expected, *, pilot=None, tool=None, pilot_sha=None,
               receipt_sha256=None):
    from . import px_distinct_pilot_failure as distinct
    if distinct.archive_binding(old, {k:v for k,v in expected.items() if k != distinct.KEY},
                                pilot, pilot_sha, tool):
        return old
    if old == expected:
        return old
    from .px_failed_accounting import KEY
    if KEY in expected and KEY not in old and old == {
            k: v for k, v in expected.items() if k != KEY}:
        return expected
    from .px_legacy_history import preserve
    return preserve(old, expected, pilot, tool, pilot_sha, receipt_sha256)


def pilot_snapshot(archive, marker, item):
    sha = marker.get("previous_pilot_sha256")
    if sha is None:
        return None
    from .px_version_archive import _read, _candidate
    old = _read(archive / "registry-before.json")
    if (sched.sha256_file(archive / "registry-before.json") != marker["previous_registry_sha256"]
            or _candidate(old, item["id"])["pilot_evidence"]["sha256"] != sha
            or sched.sha256_file(archive / "pilot-before.json") != sha):
        raise ValueError("old pilot snapshot changed")
    return _read(archive / "pilot-before.json")


def covered_reading(run, row, tool, proof):
    """The covered score a migrated report preserves as a diagnostic.

    The default metric is now the uncovered final consensus, so a migrated
    row's primary score is a different reading than the archived covered
    score. The preserved covered diagnostic is the comparable value; the
    one independently reproduced legacy truth correction is applied exactly
    as in the publication join.
    """
    covered = (row.get("diagnostics") or {}).get(tool, {}).get(
        "covered_alignment_score")
    correction = proof.get("legacy_covered_truth_correction")
    if correction is not None:
        from .uncovered_legacy_pilots import check_correction
        cohort, alias = row_key(run, row)
        covered = check_correction(cohort, alias, tool, correction, covered)
    return covered


def measured_cases(archive, marker, item, report):
    rows = check_snapshot(archive, marker)
    entries = sched._load_index(archive)
    # Recheck every archived receipt, not just the hash of its index.
    receipt_shas = {}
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
        receipt_shas[case_key(case)] = sched.sha256_file(
            sched.receipt_path(archive, arm))
    indexed = {case_key(c): c for c in rows}
    if len(indexed) != len(rows) or len(rows) != len(entries):
        raise ValueError("historical case snapshot incomplete or duplicated")
    prior = {case_key(c): c for c in item.get("cases", [])}
    if len(prior) != len(item.get("cases", [])):
        raise ValueError("duplicate historical public case")
    pilot = pilot_snapshot(archive, marker, item)
    pilot_only = {}
    for old in prior.values():
        expected = indexed.get(case_key(old))
        if expected is None:
            from .px_legacy_history import pilot_only as preserve_pilot
            pilot_only[case_key(old)] = preserve_pilot(
                old, item, pilot, marker.get("previous_pilot_sha256"))
            continue
        checked = check_case(old, expected, pilot=pilot, tool=item["id"],
                             pilot_sha=marker.get("previous_pilot_sha256"),
                             receipt_sha256=receipt_shas.get(case_key(old)))
        from .px_distinct_pilot_failure import KEY as PILOT_FAILURE
        if PILOT_FAILURE in checked:
            cohort = "physical" if checked["cohort"] == "real" else checked["cohort"]
            name = sched.receipt_id(dict(tool_id=item["id"], cohort=cohort,
                                         alias="PX-" + checked["canonical_alias"]))
            arm = sched.arm_from_receipt(archive, name)
            receipt = sched.verify_receipt(archive, arm)
            proof = checked[PILOT_FAILURE]
            if (proof["canonical_receipt_sha256"] != sched.sha256_file(sched.receipt_path(archive, arm))
                    or proof["canonical_run_log_sha256"] != receipt["runner_receipt_sha256"]):
                raise ValueError("archived canonical failure identity differs")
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
            key = row_key(run, row)
            case = prior.get(key, indexed.get(key))
            proof = row.get("measurement_evidence", {}).get(tool, {})
            # A migrated report carries the uncovered primary metric and the
            # original covered reading as a diagnostic. Compare like with like;
            # a non-migrated report still has the covered primary score.
            migrated = run.get("alignment_revision") == "uncovered_whole_seed_max_v1"
            reading = covered_reading(run, row, tool, proof) if migrated else score
            if (case is None or reading != case["score"]
                    or seconds != timing.comparable_seconds(case)
                    or failed != (case.get("outcome") == "failure")):
                raise ValueError("historical report cell differs from archived case")
            if proof.get("image_sha256") != item["image_sha256"]:
                # Legacy pilot rows had assembler-level identity only.
                previous = indexed.get(key, {}).get("previous_publication") or {}
                roster = next((r.get("provenance", {}) for r in run.get("roster", [])
                               if r["id"] == tool), {})
                if (key not in pilot_only and previous.get("kind") != "legacy_pilot"
                        or proof.get("image_sha256") is not None
                        or roster.get("image_sha256") != item["image_sha256"]
                        or proof.get("read_sha256") != case["read_sha256"]
                        or proof.get("paired_input_sha256") != case["paired_input_sha256"]):
                    raise ValueError("historical report image differs from archived case")
            diagnostics = row.get("diagnostics", {}).get(tool)
            if case.get("diagnostics"):
                if migrated:
                    # The migration enriches diagnostics. Every archived
                    # reading must survive verbatim; extra fields are new
                    # presentation, never a replacement for old evidence.
                    if not isinstance(diagnostics, dict) or any(
                            k not in diagnostics or diagnostics[k] != v
                            for k, v in case["diagnostics"].items()):
                        raise ValueError("historical report diagnostics differ from archived case")
                elif diagnostics != case["diagnostics"]:
                    raise ValueError("historical report diagnostics differ from archived case")
    return ([indexed[key] for key in sorted(indexed)],
            [pilot_only[key] for key in sorted(pilot_only)])
