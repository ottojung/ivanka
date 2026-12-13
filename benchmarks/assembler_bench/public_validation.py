"""Fail-closed validation of the neutral public /bench/ contract.

Private Ivanka acceptance is validated on canonical source artifacts inside
the publisher before this layer runs. Everything here is tool-neutral: it
checks provenance, measured evidence, per-cohort rosters and independently
recomputed all-pairs Ψ, without any external project acceptance criteria.
"""
import json
import math
import re

from . import run_storage
from .public_vocabulary import SECRET as SECRET, contains_private_identifier
from .adapter_branch_refs import adapter_provenance
from . import px_timing_semantics as timing
from .public_psi import public_matrix_from
from .public_case_metrics import validate_exact_profiles
from .uncovered_publication import REVISION, ORIGINS, DIAGNOSTICS, WEIGHT_DIAGNOSTICS
from .public_view import EVIDENCE_SCHEMA, assert_clean_object
from .public_vocabulary import assert_clean

SCHEMA = "ivanka.assembler-bench.public.v1"
HISTORY_SCHEMA = "ivanka.assembler-bench.execution-history.v1"
ALIAS = re.compile(r"^[SHR][0-9]{3}$")
RUN_ID = re.compile(r"^[a-zA-Z0-9_-]+$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")



def check_evidence(evidence):
    if (evidence.get("schema") != EVIDENCE_SCHEMA
            or not isinstance(evidence.get("assemblers"), list)
            or not isinstance(evidence.get("cohorts"), dict)
            or "baseline_assemblers" in evidence):
        raise ValueError("invalid public assembler evidence")
    assert_clean_object(evidence)
    from .version_publication import validate as validate_versions
    validate_versions(evidence.get("image_versions", []))
    if "mixture_alignment" in evidence:
        from .mixture_publication import validate
        validate(evidence["mixture_alignment"])
    if "raw_alignment" in evidence:
        from .raw_publication import validate as validate_raw
        validate_raw(evidence["raw_alignment"])
    seen = set()
    for name, entry in evidence["cohorts"].items():
        if not isinstance(entry, dict) or not name:
            raise ValueError("invalid cohort roster declaration")
        if "union_of" in entry:
            if not isinstance(entry["union_of"], list) or not entry[
                    "union_of"]:
                raise ValueError("invalid explicit roster union")
        elif (not isinstance(entry.get("assemblers"), list)
                or not entry["assemblers"]
                or len(entry["assemblers"]) != len(set(entry["assemblers"]))):
            raise ValueError("invalid explicit cohort assembler roster")
    for item in evidence["assemblers"]:
        if (not RUN_ID.fullmatch(item.get("id", ""))
                or item["id"] in seen
                or item.get("status") not in ("measured", "pending",
                                               "failed", "unavailable")):
            raise ValueError("duplicate or invalid public assembler identity")
        seen.add(item["id"])
        provenance = item.get("provenance", item)
        for key in ("source_commit", "adapter_commit"):
            if provenance.get(key) and not re.fullmatch(
                    "[0-9a-f]{40}", provenance[key]):
                raise ValueError("unverified source pin in public evidence")
        adapter = provenance.get("adapter_commit")
        if adapter:
            expected = adapter_provenance(item["id"], adapter)
            if any(provenance.get(k) != v for k, v in expected.items()):
                raise ValueError("adapter branch or commit URL mismatch")
        image = provenance.get("image_sha256")
        if image is not None and not SHA64.fullmatch(image):
            raise ValueError("unverified image digest in public evidence")
        versions = item.get("previous_versions", [])
        old_images = set()
        for version in versions:
            previous = version.get("image_sha256")
            if (not SHA64.fullmatch(previous or "") or previous == image
                    or previous in old_images
                    or not SHA64.fullmatch(version.get("transition_sha256", ""))
                    or not SHA64.fullmatch(version.get("archive_index_sha256", ""))
                    or not isinstance(version.get("cases"), list)):
                raise ValueError("invalid historical image evidence")
            from .px_history_validation import check_version
            check_version(version)
            old_images.add(previous)
        for case in item.get("cases", []):
            from .read_metrics_publication import validate as validate_read_metrics
            validate_read_metrics(case, item["id"])
            from . import px_distinct_pilot_failure as distinct
            distinct.validate(case, item.get("pilot", {}).get("pilot_receipt_sha256"))
            if "failed_attempt_kernel" in case:
                from .px_failed_accounting import validate
                validate(case["failed_attempt_kernel"], case.get("outcome"))
            if versions and case.get("image_sha256") != image:
                raise ValueError("active case image differs from current version")
            mates = case.get("read_sha256") or case.get("input_sha256") or {}
            bound = (SHA64.fullmatch(case.get("paired_input_sha256", "")) or
                     (set(mates) == {"R1", "R2"} and
                      all(SHA64.fullmatch(mates.get(m, ""))
                          for m in ("R1", "R2"))))
            if (not ALIAS.fullmatch(case.get("canonical_alias", ""))
                    or not bound
                    or type(case.get("binding_receipts")) is not int
                    or case["binding_receipts"] < 3
                    or "launcher_seconds" not in case
                    or case.get("score_origin") not in (
                        "micall_final_max_reference_panel_v1",
                        "micall_final_max_abundant_truths_balanced_v2")):
                raise ValueError("unbound per-case evidence")
    return len(seen)


def _evidence_cases(evidence):
    # An alias is NOT unique across assemblers: all tools can measure R053.
    # Key by tool and alias so one proof cannot mask another tool's tampering.
    cases = {}
    for item in evidence["assemblers"]:
        for case in item.get("cases", []):
            key = (item["id"], case["canonical_alias"])
            if key in cases:
                raise ValueError("duplicate per-tool per-case evidence")
            cases[key] = case
    return cases


def check_joined_measurements(run, evidence):
    """A joined score must match an attested case and never invent runtime."""
    return _check_joined(run, run.get("samples", []), _evidence_cases(evidence))


def _check_joined(run, samples, cases):
    proof = {}
    for sample in samples:
        alias = sample.get("alias")
        # A combined cohort must verify the SAME physical/synthetic source
        # receipt under its published R-Rxxx / S-Hxxx namespace.
        source_alias = alias
        if (run.get("cohort") == "combined" and isinstance(alias, str)
                and alias.startswith(("R-R", "S-H"))):
            source_alias = alias[2:]
        for tool, item in sample.get("measurement_evidence", {}).items():
            if item.get("read_metrics_evidence") is not None:
                if tool not in sample.get("score", {}) or (tool, source_alias) not in cases:
                    raise ValueError("joined read metric lacks an attested case")
        for tool in sample.get("score", {}):
            key = (tool, source_alias)
            case = cases.get(key)
            if case is None:
                continue
            migrated = run.get("alignment_revision") == REVISION
            score = (sample.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score")
                     if migrated else sample["score"][tool])
            item = sample.get("measurement_evidence", {}).get(tool, {})
            correction = item.get("legacy_covered_truth_correction")
            if correction is not None:
                from .uncovered_legacy_pilots import check_correction
                if (not migrated or check_correction(case["cohort"], source_alias, tool, correction, score) != case["score"]
                        or case.get("input_sha256") != correction["historical_input_sha256"]
                        or case.get("truth_sha256") != correction["historical_truth_sha256"]
                        or case.get("output_sha256") != correction["historical_scratch_output_sha256"]
                        or item.get("input_sha256") != correction["canonical_input_sha256"]
                        or item.get("truth_sha256") != correction["canonical_truth_sha256"]
                        or item.get("output_sha256") != correction["covered_output_sha256"]):
                    raise ValueError("legacy correction does not bind original and canonical evidence")
            elif score != case["score"]:
                raise ValueError("joined score differs from attested case value")
            seconds = sample.get("seconds", {}).get(tool)
            if case.get("image_sha256") and item.get("image_sha256") != case["image_sha256"]:
                raise ValueError("joined image identity differs from attested case")
            if seconds is not None:
                runtime = timing.comparable_seconds(case)
                if runtime is None or not timing.attested(item):
                    raise ValueError("launcher wall time cannot replace runtime")
                if seconds != runtime:
                    raise ValueError("joined runtime differs from attested case")
                if item.get(timing.RUNTIME_KEY) != runtime:
                    raise ValueError("joined runtime proof differs from case")
                for key in timing.PROOF_KEYS:
                    if item.get(key) != case.get(key):
                        raise ValueError("joined timing proof differs from case")
            if ("paired_input_sha256" in case and
                    item.get("paired_input_sha256") != case[
                        "paired_input_sha256"]):
                raise ValueError("joined case input hash mismatch")
            if (correction is None and "input_sha256" in case and
                    item.get("input_sha256") != case["input_sha256"]):
                raise ValueError("joined source pair hash mismatch")
            if item.get("read_metrics_evidence") != case.get("read_metrics_evidence"):
                raise ValueError("joined read metric evidence differs")
            if item.get("failed_attempt_kernel") != case.get("failed_attempt_kernel"):
                raise ValueError("joined failed-attempt kernel observation differs")
            from .px_distinct_pilot_failure import KEY
            if item.get(KEY) != case.get(KEY):
                raise ValueError("joined distinct pilot failure differs")
            from .read_metrics_archive_publication import KEY as ARCHIVE_KEY, METRICS as READ_KEYS
            from .exact_likelihood import METRICS as EXACT_NLL_KEYS
            from .kmer_support import METRICS as KMER_SUPPORT_KEYS
            from .abundance_likelihood import METRICS as ABUNDANCE_KEYS
            from .continuity_support import METRICS as CONTINUITY_KEYS
            from .paired_consistency import METRICS as PAIRED_KEYS
            from .paired_consistency import METRICS_V3 as PAIRED_V3_KEYS
            archive_proof = sample.get(ARCHIVE_KEY, {}).get(tool)
            if ("diagnostics" in case and case["diagnostics"] and
                    {k: v for k, v in sample.get("diagnostics", {}).get(tool, {}).items()
                     if k not in EXACT_NLL_KEYS and k not in KMER_SUPPORT_KEYS
                     and k not in ABUNDANCE_KEYS
                     and k not in CONTINUITY_KEYS
                     and k not in PAIRED_KEYS and k not in PAIRED_V3_KEYS
                     and (archive_proof is None or k not in READ_KEYS)
                     and (not migrated or k not in DIAGNOSTICS and k not in WEIGHT_DIAGNOSTICS)} != case["diagnostics"]):
                raise ValueError("joined diagnostic metrics differ")
            if ("peak_ram_observed_mib" in case and
                    item.get("peak_ram_observed_mib") !=
                    case["peak_ram_observed_mib"]):
                raise ValueError("joined peak RAM differs")
            proof.setdefault(tool, set()).add(alias)
    return proof


def check_weighted(run):
    """Recompute every weighted observation, require fixed weighting roster."""
    _check_weighted(run, run["samples"])


def _check_weighted(run, samples):
    from benchmarks.weighted_alignment import (
        EVIDENCE, METHOD, MINIMUM, UNMAPPED, WEIGHTED, WEIGHT_TOOLS,
        shared_minimum, weighted_scores, validate_evidence,
    )
    revision = run.get("weighted_alignment_revision")
    if revision is not None and (revision != METHOD or run.get("weight_reference_tools") != list(WEIGHT_TOOLS)):
        raise ValueError("weighted alignment revision or reference roster differs")
    for row in samples:
        diagnostics = row.get("diagnostics", {})
        covered = {t: diagnostics.get(t, {}).get("covered_alignment_score")
                   for t in run["tools"] if t not in row["failures"]}
        unmapped = {}
        for t, proof in row.get(EVIDENCE, {}).items():
            if t not in covered or covered[t] is None or t not in run["tools"]:
                raise ValueError("unmapped evidence without covered score")
            unmapped[t] = validate_evidence(proof, image=run.get("images", {}).get(t))
        minimum = shared_minimum(covered, unmapped) if revision is not None else None
        expected = weighted_scores(covered, minimum)
        for tool, diag in diagnostics.items():
            if (diag.get(WEIGHTED) != expected.get(tool)
                    or diag.get(UNMAPPED) != (unmapped.get(tool) if revision is not None else None)
                    or diag.get(MINIMUM) != (minimum if covered.get(tool) is not None else None)):
                raise ValueError("public weighted alignment differs")
            if "useful_reconstruction_regret" in diag:
                raise ValueError("obsolete metric in current publication")


def check_matrix(run):
    """Recompute the full roster's Ψ from public values; no private flags."""
    return _check_matrix(run, lambda: iter(run["samples"]), trim_diagnostics=False)


def _check_matrix(run, samples, *, trim_diagnostics):
    check_weighted_from(run, samples)
    expected = public_matrix_from(run, samples(), trim_diagnostics=trim_diagnostics)
    if run.get("dominance_matrix") != expected:
        raise ValueError("public pairwise Ψ differs from independent recompute")
    grid = expected
    if (grid["tools"] != run["tools"]
            or sum(len(row) for row in grid["metrics"]["alignment"].values())
            != len(run["tools"]) ** 2):
        raise ValueError("public Ψ matrix does not cover the cohort roster")
    return len(run["tools"])


def check_weighted_from(run, samples):
    """Weighted check over an explicit sample iterable (streaming reuse)."""
    _check_weighted(run, samples())


def check_history(history, current_ids):
    """Validate archived evidence without importing Ivanka release policy."""
    if (history.get("schema") != HISTORY_SCHEMA
            or not isinstance(history.get("runs"), list)
            or not history["runs"]):
        raise ValueError("missing immutable execution history")
    ids = set(current_ids)
    for run in history["runs"]:
        name = run.get("id")
        if (not isinstance(name, str) or not RUN_ID.fullmatch(name)
                or name in ids):
            raise ValueError("duplicate or invalid archived run identifier")
        ids.add(name)
        tools = run.get("tools", [])
        if (run.get("schema") != SCHEMA
                or run.get("cohort") not in ("real", "synthetic")
                or not tools or len(set(tools)) != len(tools)
                or set(run.get("images", {})) != set(tools)
                or any(not is_hash(value) for value in run["images"].values())
                or run.get("psi") != {}):
            raise ValueError("archived public metadata invalid")
        provenance = run.get("micall_fork_provenance", {}).get("images", {})
        for tool, image in run["images"].items():
            if provenance.get(tool, {}).get("image_sha256") != image:
                raise ValueError("archived image provenance mismatch")
        samples = run.get("samples", [])
        if (not isinstance(samples, list) or not samples
                or run.get("sample_count") != len(samples)
                or len({row.get("alias") for row in samples}) != len(samples)):
            raise ValueError("archived sample count or aliases invalid")
        archive = run.get("archive", {})
        if not all(is_hash(archive.get(field)) for field in (
                "manifest_sha256", "results_sha256",
                "source_attestation_sha256")):
            raise ValueError("archived source evidence digest absent")
        for row in samples:
            if (not ALIAS.fullmatch(row.get("alias", ""))
                    or set(row.get("score", {})) != set(tools)
                    or set(row.get("seconds", {})) != set(tools)):
                raise ValueError("archived case alias or tool matrix incomplete")
            for tool in tools:
                score, seconds = row["score"][tool], row["seconds"][tool]
                if score is not None and (
                        type(score) not in (int, float)
                        or not math.isfinite(score) or score < 0):
                    raise ValueError("archived score changed")
                if seconds is not None and (
                        type(seconds) not in (int, float)
                        or not math.isfinite(seconds)
                        or not 0 < seconds <= 1800):
                    raise ValueError("archived runtime changed")
    if contains_private_identifier(history):
        raise ValueError("private data in archived public results")
    return len(history["runs"])


def is_hash(value):
    return isinstance(value, str) and bool(SHA64.fullmatch(value))


def check_public_site(site, *, inspect_report=None):
    """Validate a neutral site, optionally inspecting the same decoded report.

    The read-only callback runs only after neutral validation succeeds.
    No caller can substitute an in-memory report for the staged bytes.
    """
    assert_clean(site, include_browser=True)
    report = run_storage.read(site)
    checked = _check_report(site, report)
    if inspect_report is not None:
        inspect_report(report)
    return checked


def _check_report(site, report):
    evidence = json.loads((site / "data/assembler-evidence.json").read_text())
    history = json.loads((site / "data/history.json").read_text())
    if (report.get("schema") != SCHEMA or not isinstance(report.get("runs"), list)
            or not report["runs"]):
        raise ValueError("unsupported public result schema")
    assert_clean_object(report)
    check_evidence(evidence)
    if "canonical" in evidence.get("mixture_alignment",{}):
        from .mixture_canonical import validate as validate_canonical
        identities=json.loads((site/"data/container-image-ids.json").read_bytes())["identities"]
        validate_canonical(report,evidence,identities)
    if "canonical" in evidence.get("raw_alignment",{}):
        from .mixture_canonical import validate as validate_raw_canonical
        identities=json.loads((site/"data/container-image-ids.json").read_bytes())["identities"]
        validate_raw_canonical(report,evidence,identities,raw_mode=True)
    from .read_metrics_archive_publication import validate_report as validate_archive_read_metrics
    validate_archive_read_metrics(report)
    from .exact_likelihood import validate_report as validate_exact_likelihood
    validate_exact_likelihood(report)
    from .kmer_support import validate_report as validate_kmer_support
    validate_kmer_support(report)
    from .paired_consistency import validate_report as validate_paired_consistency
    validate_paired_consistency(report)
    from .abundance_likelihood import validate_report as validate_abundance_likelihood
    validate_abundance_likelihood(report)
    from .continuity_support import validate_report as validate_continuity_support
    validate_continuity_support(report)
    joined = {}
    declared = {item["id"]: item for item in evidence["assemblers"]}
    for run in report["runs"]:
        if run.get("status") not in ("complete", "incomplete", "archived",
                                     "measured", "failed", "pending",
                                     "unavailable"):
            raise ValueError("invalid public run status")
        roster = run.get("roster", [])
        if ([item["id"] for item in roster] != run["tools"]
                or any(set(item) != {"id", "name", "status", "provenance",
                                     "cases"} for item in roster)):
            raise ValueError("incoherent cohort-owned assembler roster")
        for item in roster:
            expected = declared.get(item["id"], {})
            if expected.get("adapter_commit"):
                actual = item["provenance"]
                for key in ("adapter_commit", "source_branch", "source_url"):
                    if actual.get(key) != expected.get(key):
                        raise ValueError("cohort roster lost adapter branch evidence")
        migrated = run.get("alignment_revision") == REVISION
        if migrated:
            if (run.get("score_origin") != ORIGINS[run["cohort"]]
                    or not is_hash(run.get("uncovered_registry_sha256"))
                    or ("uncovered_extended_registry_sha256" in run
                        and not is_hash(run["uncovered_extended_registry_sha256"]))):
                raise ValueError("invalid uncovered score revision")
            expected_progress = {t: sum(s["score"].get(t) is not None for s in run["samples"])
                                 for t in run["tools"]}
            if run.get("alignment_progress") != expected_progress:
                raise ValueError("uncovered alignment progress differs")
        for sample in run.get("samples", []):
            if migrated:
                for tool in run["tools"]:
                    d = sample.get("diagnostics", {}).get(tool, {})
                    score = sample["score"].get(tool)
                    low = d.get("low_coverage_acgt_bases")
                    if score is not None:
                        total = d.get("uncovered_final_acgt_bases")
                        retained = d.get("covered_final_acgt_bases")
                        if (type(score) not in (float, int) or not math.isfinite(score) or score < 0
                                or "covered_alignment_score" not in d
                                or any(type(x) is not int or x < 0 for x in (total, retained, low))
                                or total != retained + low
                                or d.get("low_coverage_acgt_fraction") != (low / total if total else None)):
                            raise ValueError("invalid uncovered diagnostic or score")
                    elif low is not None:
                        raise ValueError("unbound low-coverage diagnostic")
            validate_exact_profiles(sample, run["tools"])
            failed = set(sample.get("failures", []))
            if not failed <= set(run["tools"]):
                raise ValueError("unknown failed assembler in public case")
            for tool in failed:
                if (sample.get("score", {}).get(tool) is not None
                        or sample.get("seconds", {}).get(tool) is not None):
                    raise ValueError("failed arm shows a measurement")
            if failed and sample.get("outcome") != "failure":
                raise ValueError("failed case concealed in public data")
        joined[run["cohort"]] = check_joined_measurements(run, evidence)
        check_matrix(run)
    archived = check_history(history, {run["id"] for run in report["runs"]})
    if contains_private_identifier(report):
        raise ValueError("private sample identifier in public results")
    return len(report["runs"]) + archived


def check_public_site_streaming(site, spooled):
    """Streaming counterpart of the report half of :func:`check_public_site`.

    The caller performs the streamed frontend/text vocabulary scans first,
    mirroring the order in which ``check_public_site`` runs ``assert_clean``
    before decoding the report. ``spooled`` is a
    :class:`run_storage.SpooledReport`; samples are loaded one at a time,
    so retention is bounded by the evidence document and one sample rather
    than the whole report.
    """
    return _check_report_streaming(site, spooled)


def _check_report_streaming(site, spooled):
    evidence = json.loads((site / "data/assembler-evidence.json").read_text())
    history = json.loads((site / "data/history.json").read_text())
    if spooled.top.get("schema") != SCHEMA or not spooled.runs:
        raise ValueError("unsupported public result schema")
    assert_clean_object(spooled.top)
    for key in spooled.top_paths:
        assert_clean_object({key: spooled.load_top(key)})
    for meta, samples in spooled.iter_runs():
        assert_clean_object(meta)
        for sample in samples():
            assert_clean_object(sample)
    check_evidence(evidence)
    if "canonical" in evidence.get("mixture_alignment", {}):
        from .mixture_canonical import validate_runs_streaming as validate_canonical
        identities = json.loads((site / "data/container-image-ids.json").read_bytes())["identities"]
        validate_canonical(spooled.runs, evidence, identities)
    if "canonical" in evidence.get("raw_alignment", {}):
        from .mixture_canonical import validate_runs_streaming as validate_raw_canonical
        identities = json.loads((site / "data/container-image-ids.json").read_bytes())["identities"]
        validate_raw_canonical(spooled.runs, evidence, identities, raw_mode=True)
    from .read_metrics_archive_publication import validate_runs_streaming as validate_archive_read_metrics
    validate_archive_read_metrics(spooled.iter_runs())
    from .exact_likelihood import validate_runs_streaming as validate_exact_likelihood
    validate_exact_likelihood(spooled.iter_runs())
    from .kmer_support import validate_runs_streaming as validate_kmer_support
    validate_kmer_support(spooled.iter_runs())
    from .paired_consistency import validate_runs_streaming as validate_paired_consistency
    validate_paired_consistency(spooled.iter_runs())
    from .abundance_likelihood import validate_runs_streaming as validate_abundance_likelihood
    validate_abundance_likelihood(spooled.iter_runs())
    from .continuity_support import validate_runs_streaming as validate_continuity_support
    validate_continuity_support(spooled.iter_runs())
    declared = {item["id"]: item for item in evidence["assemblers"]}
    cases = _evidence_cases(evidence)
    run_ids = set()
    for meta, samples in spooled.iter_runs():
        if meta.get("status") not in ("complete", "incomplete", "archived",
                                     "measured", "failed", "pending",
                                     "unavailable"):
            raise ValueError("invalid public run status")
        roster = meta.get("roster", [])
        if ([item["id"] for item in roster] != meta["tools"]
                or any(set(item) != {"id", "name", "status", "provenance",
                                     "cases"} for item in roster)):
            raise ValueError("incoherent cohort-owned assembler roster")
        for item in roster:
            expected = declared.get(item["id"], {})
            if expected.get("adapter_commit"):
                actual = item["provenance"]
                for key in ("adapter_commit", "source_branch", "source_url"):
                    if actual.get(key) != expected.get(key):
                        raise ValueError("cohort roster lost adapter branch evidence")
        migrated = meta.get("alignment_revision") == REVISION
        if migrated:
            if (meta.get("score_origin") != ORIGINS[meta["cohort"]]
                    or not is_hash(meta.get("uncovered_registry_sha256"))
                    or ("uncovered_extended_registry_sha256" in meta
                        and not is_hash(meta["uncovered_extended_registry_sha256"]))):
                raise ValueError("invalid uncovered score revision")
            expected_progress = {t: 0 for t in meta["tools"]}
            for sample in samples():
                for tool in meta["tools"]:
                    if sample["score"].get(tool) is not None:
                        expected_progress[tool] += 1
            if meta.get("alignment_progress") != expected_progress:
                raise ValueError("uncovered alignment progress differs")
        for sample in samples():
            if migrated:
                for tool in meta["tools"]:
                    d = sample.get("diagnostics", {}).get(tool, {})
                    score = sample["score"].get(tool)
                    low = d.get("low_coverage_acgt_bases")
                    if score is not None:
                        total = d.get("uncovered_final_acgt_bases")
                        retained = d.get("covered_final_acgt_bases")
                        if (type(score) not in (float, int) or not math.isfinite(score) or score < 0
                                or "covered_alignment_score" not in d
                                or any(type(x) is not int or x < 0 for x in (total, retained, low))
                                or total != retained + low
                                or d.get("low_coverage_acgt_fraction") != (low / total if total else None)):
                            raise ValueError("invalid uncovered diagnostic or score")
                    elif low is not None:
                        raise ValueError("unbound low-coverage diagnostic")
            validate_exact_profiles(sample, meta["tools"])
            failed = set(sample.get("failures", []))
            if not failed <= set(meta["tools"]):
                raise ValueError("unknown failed assembler in public case")
            for tool in failed:
                if (sample.get("score", {}).get(tool) is not None
                        or sample.get("seconds", {}).get(tool) is not None):
                    raise ValueError("failed arm shows a measurement")
            if failed and sample.get("outcome") != "failure":
                raise ValueError("failed case concealed in public data")
        _check_joined(meta, samples(), cases)
        _check_matrix(meta, samples, trim_diagnostics=True)
        run_ids.add(meta["id"])
    archived = check_history(history, run_ids)
    if (contains_private_identifier(spooled.top)
            or any(contains_private_identifier({key: spooled.load_top(key)})
                   for key in spooled.top_paths)):
        raise ValueError("private sample identifier in public results")
    for meta, samples in spooled.iter_runs():
        if contains_private_identifier(meta):
            raise ValueError("private sample identifier in public results")
        for sample in samples():
            if contains_private_identifier(sample):
                raise ValueError("private sample identifier in public results")
    return len(spooled.runs) + archived
