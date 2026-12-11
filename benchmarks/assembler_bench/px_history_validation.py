"""Validate both legacy failed-only and explicit measured version history."""
import math
import re

from .public_view import validate_case_evidence

SHA64 = re.compile(r"^[0-9a-f]{64}$")


def check_version(version):
    measured = "measured_cases_sha256" in version
    if measured and not SHA64.fullmatch(version["measured_cases_sha256"]):
        raise ValueError("invalid measured-history digest")
    seen = set()
    for case in version["cases"]:
        if case.get("image_sha256") != version["image_sha256"]:
            raise ValueError("historical case image differs from version")
        key = case.get("cohort"), case.get("canonical_alias")
        if key in seen:
            raise ValueError("duplicate case in historical image")
        seen.add(key)
        if not measured:
            if (case.get("outcome") != "failure" or case.get("score") is not None
                    or case.get("runtime_seconds") is not None):
                raise ValueError("failed-image history contains a measurement")
            from .px_failed_accounting import validate_history
            validate_history(case)
            continue
        if (case.get("source_commit") != version.get("source_commit")
                or case.get("adapter_commit") != version.get("adapter_commit")):
            raise ValueError("historical case source differs from version")
        if case.get("outcome") not in ("success", "failure"):
            raise ValueError("historical case is not terminal")
        validate_case_evidence(case, key[0], case.get("score_origin"))
        from .px_legacy_history import validate
        validate(case, version)
        from . import px_distinct_pilot_failure as distinct
        distinct.validate(case, version.get("previous_pilot_sha256"))
        if "failed_attempt_kernel" in case:
            from .px_failed_accounting import validate
            validate(case["failed_attempt_kernel"], case["outcome"])
        from .px_failed_accounting import validate_history
        validate_history(case)
        score = case.get("score")
        if score is not None and not math.isfinite(score):
            raise ValueError("invalid historical score")
        if case["outcome"] == "success" and not SHA64.fullmatch(case.get("output_sha256", "")):
            raise ValueError("historical success lacks output binding")
        if case["outcome"] == "failure" and case.get("runtime_seconds") is not None:
            raise ValueError("historical failure invents runtime")

    for observation in version.get("pilot_only_cases", []):
        if not measured:
            raise ValueError("pilot-only observation without measured archive")
        from .px_legacy_history import validate_pilot_only
        validate_pilot_only(observation, version)
        case = observation["case"]
        key = case["cohort"], case["canonical_alias"]
        if key in seen:
            raise ValueError("duplicate historical pilot-only observation")
        seen.add(key)
