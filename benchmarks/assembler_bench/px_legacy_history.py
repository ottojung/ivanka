"""Narrow, receipt-bound historical publication formats, not new measurements."""
import math
import re

from . import px_timing_semantics as timing
from . import px_failed_accounting as failed

SHA64 = re.compile(r"^[0-9a-f]{64}$")
KEY = "previous_publication"
RAM = {"peak_ram_method", "peak_ram_method_version", "peak_ram_scope",
       "peak_ram_observed_mib", "peak_ram_unavailable_reason", "peak_rss_bytes"}


def attempt_metadata(old, canonical):
    """Older cases lacked an explicit attempt number or null runtime."""
    missing = set(canonical) - set(old)
    allowed = {"attempt", timing.RUNTIME_KEY, failed.KEY}
    return (old.get("outcome") == canonical.get("outcome")
            and old.get("outcome") in ("success", "failure")
            and (failed.KEY not in missing or old["outcome"] == "failure")
            and bool(missing) and missing <= allowed
            and (timing.RUNTIME_KEY not in missing or canonical.get(timing.RUNTIME_KEY) is None)
            and type(canonical.get("attempt")) is int
            and old == {k: v for k, v in canonical.items() if k not in missing})


def legacy_pilot_shape(old, canonical):
    """A pre-cohort pilot reading is distinct from the later cohort attempt."""
    shared = ("canonical_alias", "cohort", "canonical_manifest_sha256",
              "reference_panel_sha256", "score_origin", "score")
    identity = ("image_sha256", "source_commit", "adapter_commit", "outcome",
                timing.RUNTIME_KEY, "output_sha256")
    allowed = set(shared) | RAM | {"paired_input_sha256", "read_sha256",
                "diagnostics", "binding_receipts", timing.LAUNCHER_KEY, timing.ORIGIN_KEY}
    seconds = old.get(timing.LAUNCHER_KEY)
    return (canonical.get("outcome") == "success"
            and all(old.get(k) is None for k in identity)
            and set(old) <= allowed
            and all(old.get(k) == canonical.get(k) for k in shared)
            and old.get("read_sha256") == canonical.get("input_sha256")
            and bool(SHA64.fullmatch(old.get("paired_input_sha256", "")))
            and old.get(timing.ORIGIN_KEY) == timing.LEGACY_ORIGIN
            and type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0
            and type(old.get("binding_receipts")) is int and old["binding_receipts"] >= 3
            and old.get("peak_ram_observed_mib") is None
            and old.get("peak_rss_bytes") is None
            and isinstance(old.get("diagnostics"), dict)
            and set(old["diagnostics"]) <= RAM
            and old["diagnostics"].get("peak_ram_observed_mib") is None)


def pilot_binding(old, canonical, pilot, tool):
    if not legacy_pilot_shape(old, canonical) or not isinstance(pilot, dict):
        return False
    cohort = "physical" if old["cohort"] == "real" else "synthetic"
    block = pilot.get(cohort) or {}
    return (pilot.get("schema") == "ivanka.exploratory.pilot.receipt.v1"
            and pilot.get("tool_id") == tool
            and all(pilot.get(k) == canonical.get(k) for k in
                    ("image_sha256", "source_commit", "adapter_commit"))
            and block.get("status") == "success"
            and block.get("canonical_alias") == "PX-" + old["canonical_alias"]
            and block.get("read_sha256") == old["read_sha256"]
            and block.get("source_input_sha256") == old["paired_input_sha256"]
            and block.get("canonical_manifest_sha256") == old["canonical_manifest_sha256"]
            and block.get("observed_total_wall_seconds") == old[timing.LAUNCHER_KEY]
            and block.get("pilot_container_removed") is True
            and SHA64.fullmatch(block.get("conseq_sha256", "")) is not None)


def preserve(old, canonical, pilot=None, tool=None, pilot_sha=None):
    if attempt_metadata(old, canonical):
        return dict(canonical, **{KEY: {"kind": "legacy_attempt_metadata", "case": old}})
    if (pilot_sha and SHA64.fullmatch(pilot_sha)
            and pilot_binding(old, canonical, pilot, tool)):
        return dict(canonical, **{KEY: {"kind": "legacy_pilot", "case": old,
                                       "pilot_receipt_sha256": pilot_sha}})
    raise ValueError("historical case differs from verified archive")


def validate(case, version):
    previous = case.get(KEY)
    if previous is None:
        return
    canonical = {k: v for k, v in case.items() if k != KEY}
    if not isinstance(previous, dict):
        raise ValueError("invalid legacy publication snapshot")
    old = previous.get("case")
    if not isinstance(old, dict):
        raise ValueError("invalid legacy publication snapshot")
    if previous.get("kind") == "legacy_attempt_metadata":
        valid = set(previous) == {"kind", "case"} and attempt_metadata(old, canonical)
    else:
        valid = (previous.get("kind") == "legacy_pilot"
                 and set(previous) == {"kind", "case", "pilot_receipt_sha256"}
                 and previous.get("pilot_receipt_sha256") == version.get("previous_pilot_sha256")
                 and bool(SHA64.fullmatch(previous.get("pilot_receipt_sha256", "")))
                 and legacy_pilot_shape(old, canonical))
    if not valid:
        raise ValueError("invalid legacy publication snapshot")


def pilot_only(old, item, pilot, pilot_sha):
    """Preserve a previously published pilot that has no cohort receipt."""
    reference = dict(old, outcome="success", input_sha256=old.get("read_sha256"),
                     **{k: item[k] for k in ("image_sha256", "source_commit",
                                             "adapter_commit")})
    if (not isinstance(pilot_sha, str) or not SHA64.fullmatch(pilot_sha)
            or not pilot_binding(old, reference, pilot, item["id"])):
        raise ValueError("historical public case missing from verified archive")
    return {"case": old, "pilot_receipt_sha256": pilot_sha}


def validate_pilot_only(record, version):
    from .public_view import validate_case_evidence
    if not isinstance(record, dict) or set(record) != {"case", "pilot_receipt_sha256"}:
        raise ValueError("invalid historical pilot-only observation")
    old = record["case"]
    if not isinstance(old, dict):
        raise ValueError("invalid historical pilot-only observation")
    reference = dict(old, outcome="success", input_sha256=old.get("read_sha256"))
    sha = record["pilot_receipt_sha256"]
    if (not isinstance(sha, str) or not SHA64.fullmatch(sha)
            or sha != version.get("previous_pilot_sha256")
            or not legacy_pilot_shape(old, reference)):
        raise ValueError("invalid historical pilot-only observation")
    validate_case_evidence(old, old["cohort"], old["score_origin"])
    if not math.isfinite(old["score"]):
        raise ValueError("invalid historical pilot-only score")
