"""Refresh previously adopted observations, including the exact selected candidate.

A new publication may add unrelated data without changing the sources of
these retained observations. Revalidate the actual cited reports against
the new snapshot and preserve exactly the adopted records. Never silently
carry a different source, add a new observation, or rewrite shared state.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from benchmarks import work_likelihood_budget_resolution as likelihood_budget
from benchmarks import work_replacement_rival_cap_failures as cap_failures
from benchmarks import work_infrastructure_unavailable as unavailable_arms
from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.evidence_resolution import obligations, resolve
from benchmarks.qualification_dsl import RIVALS, rational
from benchmarks.work_candidate_synthetic_diagnostics import (
    RIVAL_SCHEMA,
    bind_historical,
    version_for,
)
from benchmarks.work_candidate_synthetic_diagnostics import (
    records as candidate_records,
)
from benchmarks.work_evidence import (
    REPEAT_AXES,
    SCHEMA,
    SHA40,
    integrated_versions,
    load_bundle,
    manifest,
    panel_from_snapshot,
    read_cohort,
    read_json,
    repeat_measurements,
    require,
)
from benchmarks.work_rival_coverage_bundle import proposals as coverage_proposals
from benchmarks.work_rival_softclip_bundle import proposals as clipping_proposals


def historical_counter_records(public, report, reference):
    """Rebind already-reviewed historical noncapture, not a numeric counter."""
    require(report.get("scope") == "original_six_successful_frozen_rivals"
            and report.get("qualification_claim") is False
            and report.get("resource_observer_counter_fields") == 0,
            "unexpected historical counter report")
    rows = {row["alias"]: (run, row) for run in manifest(public).values()
            for row in run["samples"]}
    seen = set()
    for obs in report["observations"]:
        key = obs["sample"], obs["tool"]
        require(key not in seen and key[1] in RIVALS,
                "duplicate or non-rival historical counter member")
        seen.add(key)
        run, row = rows[key[0]]
        base = row[archive.KEY][key[1]]
        archive.validate_row(run, row, key[1], base)
        require(base["source"] == obs["source"] and base["archive"] == obs["archive"]
                and base["source"]["receipt_file_sha256"] == obs["terminal_receipt_sha256"]
                and obs["status"] == "historical_no_counter_capture" and not obs["counter_fields"]
                and row["score"][key[1]] is not None and key[1] not in row.get("failures", []),
                "historical counter source or noncapture differs")
    proposed = report["proposed_records"]
    require(len(proposed) == 1, "expected one historical counter resolution batch")
    record = proposed[0]
    require(record["kind"] == "resolution_batch"
            and record["metric"] == "retired_instructions"
            and record["reason"] == "historical_unrecoverable"
            and record["evidence"] == reference
            and {(m["sample"], m["tool"]) for m in record["members"]} == seen
            and len(record["members"]) == len(seen),
            "historical counter resolution roster differs")
    return proposed



def historical_candidate_counter_records(version, report, reference):
    """Resolve lost original accounting receipts, never project a numeric counter."""
    require(report.get("schema") == "ivanka.historical-candidate-counter-absence.v1"
            and report.get("qualification_claim") is False
            and report["source"] == version["source_commit"]
            and report["identity"] == version["identity"],
            "historical candidate counter audit differs")
    census = json.loads(Path(report["census"]).read_bytes())
    require(census["schema"] == "ivanka.historical-counter-receipt-census.v1"
            and census["qualification_claim"] is False
            and census["stats"]["dirs"] > 0,
            "historical receipt census unavailable")
    expected = {b["sample"]: b for b in census["cases"].values()}
    require(len(expected) == len(census["cases"]) and expected
            and set(report["historical_reports"]) == set(expected)
            and census["matches"] == {sample: [] for sample in expected},
            "historical receipt search found an exact source or differs")
    for sample, path in report["historical_reports"].items():
        old = json.loads(Path(path).read_bytes())
        binding, _, case, prior = bind_historical(version, old)
        require(old["mode"] == "fast" and binding == expected[sample],
                "historical counter report binding differs")
        folder = Path(binding["batch"]) / binding["case_id"]
        require(not any(p.exists() or p.is_symlink() for p in
                        (folder / "case.json", folder / "terminal_evidence.json",
                         Path(binding["batch"]) / "results.jsonl")),
                "original accounting source reappeared; reconcile")
        count = old["instructions"]
        observed = [r for r in prior if r["metric"] == "retired_instructions"]
        require(type(count) is int and count > 0
                and count == case["diagnostics"].get("kernel_instructions_user")
                and len(observed) == 1 and observed[0]["value"] == str(count),
                "previously adopted counter differs from signed projection")
    return [{"kind": "resolution_batch", "metric": "retired_instructions",
             "reason": "historical_unrecoverable", "evidence": reference,
             "members": [{"sample": sample, "tool": "ivanka"}
                         for sample in sorted(expected)]}]


def historical_ram_records(public, report, reference):
    """Rebind reviewed missing original-run RAM, never a numeric estimate."""
    require(report.get("schema") == "ivanka.ram-audit.v1"
            and report.get("scope") == "original_six_successful_real_arms_without_published_peak_ram"
            and report.get("qualification_claim") is False
            and report.get("proposed_records") == [],
            "unexpected historical RAM report")
    run = manifest(public)["real"]
    rows = {row["alias"]: row for row in run["samples"]}
    expected = {(alias, tool) for alias, row in rows.items() for tool in RIVALS
                if row["score"].get(tool) is not None
                and tool not in row.get("failures", [])
                and row.get("diagnostics", {}).get(tool, {}).get("peak_ram_observed_mib") is None}
    arms = report["arms"]
    seen = set()
    for obs in arms:
        key = obs["sample"], obs["tool"]
        require(key in expected and key not in seen, "unexpected historical RAM arm")
        seen.add(key)
        row = rows[key[0]]
        base = row[archive.KEY][key[1]]
        archive.validate_row(run, row, key[1], base)
        require(base["source"]["receipt_file_sha256"] == obs["terminal_receipt_sha256"]
                and base["source"]["image_sha256"] == obs["arm_image_sha256"]
                and base["archive"]["covered_score"] == obs["terminal_measurement_score"]
                and obs["terminal_status"] == "success"
                and obs["terminal_receipt_kind"] == "original"
                and obs["status"] == "absent" and obs["unrecoverable_class"] == "absence"
                and obs["observer_name_verified_absent"] is True
                and obs["observer_exact_name"] is None and obs["observer_by_container_id"] is None
                and obs["matching_receipts"] == []
                and obs["peak_tree_rss_bytes_sampled"] is None
                and obs["published_comparable_peak_present"] is False
                and obs["observer_manifest_sha256"] == report["observer"]["manifest_sha256"]
                and obs["alternates"]["matching_container_id"] == 0
                and not obs["alternates"]["by_category"].get("same_tool")
                and not obs["alternates"]["by_category"].get("retry_same_tool"),
                "historical RAM source or absence differs")
    require(seen == expected and len(seen) == report["audited_arms"] == report["expected_arms"]
            and report["counts"] == {"absent": len(seen)} and seen,
            "historical RAM absence roster differs")
    return [{"kind": "resolution_batch", "metric": "peak_ram",
             "reason": "historical_unrecoverable", "evidence": reference,
             "members": [{"sample": sample, "tool": tool} for sample, tool in sorted(seen)]}]


def physical_no_covered_output(receipt, obs):
    """An empty covered output can disambiguate a successful pipeline exit."""
    import csv
    import io

    arm = receipt["arm"]
    metrics = arm["metrics"]
    pin = metrics["outputs"]["conseq.csv"]
    require(obs["exit_code"] == 0
            and receipt["error"] == "ValueError: Missing contigs or reference panel"
            and metrics["num_final_max_conseqs"] == 0
            and metrics["final_max_conseq_lengths"] == []
            and pin["exists"] is True and pin["rows"] == 0
            and pin["sha256"] == obs["covered_output_sha256"],
            "physical no-covered-output receipt differs")
    path = Path(arm["artifact_dir"]) / "conseq.csv"
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin["sha256"],
            "physical covered output changed")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(reader.fieldnames and {"consensus-percent-cutoff", "sequence"} <= set(reader.fieldnames)
            and next(reader, None) is None, "physical covered output not empty")


def terminal_failure_records(public, report, reference):
    """Rebind reviewed, frozen original-rival terminal failures, not scores."""
    require(report.get("schema") == "ivanka.original-rival-terminal-failure-audit.v1"
            and report.get("scope") == "genuine_frozen_original_rival_failed_execution"
            and report.get("qualification_claim") is False
            and report.get("errors") == [],
            "unexpected terminal failure report")
    runs = manifest(public)
    rows = {row["alias"]: (run, row) for run in runs.values()
            for row in run["samples"]}
    seen = set()
    records = []
    for obs in report["observations"]:
        sample, tool = obs["sample"], obs["tool"]
        key = sample, tool
        require(key not in seen and tool in RIVALS and sample in rows,
                "duplicate or non-rival terminal failure")
        seen.add(key)
        run, row = rows[sample]
        require(obs["cohort"] == run["cohort"]
                and obs["source_manifest_sha256"] == run["source_manifest_sha256"]
                and obs["image_sha256"] == run["images"][tool]
                and tool in row.get("failures", [])
                and row["score"][tool] is None
                and row.get("recovery", {}).get(tool) is None
                and obs["terminal_status"] == "failed"
                and obs["resource_limited"] is False
                and obs["original_inputs"] is True
                and obs["retry_selected"] is False,
                "terminal failure source or status changed")
        raw = Path(obs["receipt_path"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == obs["receipt_sha256"],
                "terminal failure receipt changed")
        receipt = json.loads(raw)
        if obs["cohort"] == "real":
            reads = obs["input_sha256"]
            require(receipt["status"] == "finished" and receipt["failed"] is True
                    and receipt["tool"] == tool
                    and receipt["image_id"] == obs["image_sha256"]
                    and receipt["input_sha256"] == hashlib.sha256(
                        (reads["R1"] + reads["R2"]).encode()).hexdigest()
                    and receipt["measurement"] is None
                    and receipt["arm"]["exit_code"] == obs["exit_code"],
                    "physical failure differs")
            if obs["class"] == "no_covered_MAX":
                physical_no_covered_output(receipt, obs)
            else:
                require(obs["class"] == "tool_error" and obs["exit_code"] == 1,
                        "physical failure differs")
        else:
            require(receipt["status"] == "failed" and receipt["score"] == 0.0
                    and receipt["sha256"] == obs["image_sha256"]
                    and receipt["exit_code"] == obs["exit_code"]
                    and ((obs["class"] == "no_final_MAX" and obs["exit_code"] == 0
                          and receipt["error"] == "ValueError: missing final MiCall MAX consensus output")
                         or (obs["class"] == "tool_error" and obs["exit_code"] == 1
                             and receipt["error"] == "ValueError: MiCall exited with code 1")),
                    "synthetic failure differs")
        logs = obs["log_sha256"]
        require(bool(logs) == (obs["class"] == "tool_error"),
                "terminal error lacks its reviewed log")
        for path, digest in logs.items():
            require(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest,
                    "terminal failure log changed")
        records.append({"kind": "resolution", "sample": sample, "tool": tool,
                        "metric": "execution", "reason": "irreducible_assembler_failure",
                        "evidence": reference})
    require(records, "empty terminal failure report")
    return records


RESOURCE_CONTRACT_SCHEMA = "ivanka.claude.resource-contract-terminal-failures.v1"
# The current per-arm contract (benchmark specification): 2400 s, 4 GB RSS.
CONTRACT_WALL_SECONDS, CONTRACT_RSS_BYTES = 2400, 4_000_000_000
# An external 2400 s cap stops the container a moment before the limit.
CAP_SLACK_SECONDS = 5
GUARD_FIELDS = ("action", "command_sha256", "memory_max_bytes", "observed_utc",
                "rss_tree_bytes", "soft_trip_bytes")


def pinned_checkpoint(artifact_dir, tool, pin):
    """Find the published checkpoint pin beside its retained artifact directory."""
    art = Path(artifact_dir)
    require(art.is_absolute() and art.name == "ivanka" and art.parents[2].name == "artifacts",
            "resource failure artifact path differs")
    prefix = art.parents[1].name.split("-")[-2]
    found = []
    for path in sorted((art.parents[3] / tool / "checkpoints").glob(prefix + "*.json")):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == pin:
            found.append(json.loads(raw))
    require(len(found) == 1, "resource failure checkpoint missing or changed")
    return found[0]


def resource_contract_failure_records(public, report, reference):
    """Rebind physical rival arms whose original and retry both ended at the contract caps.

    Both attempts must be the published, pinned frozen-rival checkpoints. The
    retry must be the one bound to that original. Its terminal cause must be
    the 2400 s cap, the 4 GB memory guard (an exact guard-log event) or a
    kernel out-of-memory kill. A missing score is never replaced by a number.
    """
    contract = report.get("contract", {})
    require(report.get("schema") == RESOURCE_CONTRACT_SCHEMA
            and report.get("problems") == []
            and contract.get("max_wall_seconds") == CONTRACT_WALL_SECONDS
            and contract.get("max_rss_bytes") == CONTRACT_RSS_BYTES,
            "unexpected resource contract failure report")
    sources = report["sources"]
    guard_raw = Path(sources["guard_log"]).read_bytes()
    require(hashlib.sha256(guard_raw).hexdigest() == sources["guard_log_sha256"],
            "memory guard log changed")
    guard_events = [json.loads(line) for line in guard_raw.splitlines() if line.strip()]
    rows = {row["alias"]: (run, row) for run in manifest(public).values()
            for row in run["samples"]}
    seen = set()
    records = []
    for obs in report["rows"]:
        sample, tool = obs["sample"], obs["tool"]
        require((sample, tool) not in seen and tool in RIVALS and sample in rows,
                "duplicate or non-rival resource failure")
        seen.add((sample, tool))
        run, row = rows[sample]
        pins = row.get("recovery", {}).get(tool) or {}
        require(run["cohort"] == "real" and tool in row.get("failures", [])
                and row["score"][tool] is None and pins.get("status") == "failed",
                "resource failure source or status changed")
        docs = {}
        for side, pin in (("original", "original_checkpoint_sha256"),
                          ("retry", "retry_checkpoint_sha256")):
            attempt = obs[side]
            doc = pinned_checkpoint(attempt["artifact_dir"], tool, pins[pin])
            arm = doc["arm"]
            require(doc["status"] == "finished" and doc["failed"] is True
                    and doc["tool"] == tool and doc["sample"] == obs["case"]
                    and doc["image_id"] == run["images"][tool]
                    and doc["measurement"] is None and doc["error"] == attempt["error"]
                    and arm["exit_code"] == attempt["exit_code"] != 0
                    and arm["artifact_dir"] == attempt["artifact_dir"]
                    and arm["container_wall_seconds"] == attempt["container_wall_seconds"]
                    and doc.get("resource_timeout_seconds") == attempt["resource_timeout_seconds"],
                    "resource failure checkpoint differs")
            for name, digest in attempt["file_sha256"].items():
                path = Path(attempt["artifact_dir"]) / name
                require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                        "resource failure log changed")
            docs[side] = doc
        require(docs["retry"]["original_checkpoint_sha256"] == pins["original_checkpoint_sha256"]
                and docs["retry"]["input_sha256"] == docs["original"]["input_sha256"],
                "retry is not bound to its original attempt")
        retry = obs["retry"]
        timing = None
        if "micall_internal_timing.json" in retry["file_sha256"]:
            timing = json.loads((Path(retry["artifact_dir"]) / "micall_internal_timing.json").read_bytes())
        wall = retry["container_wall_seconds"]
        if obs["class"] == "resource_wall_timeout":
            require(wall >= CONTRACT_WALL_SECONDS - CAP_SLACK_SECONDS,
                    "retry did not reach the wall-time cap")
        elif obs["class"] == "resource_memory_guard":
            event = obs["guard_event"]
            matches = [g for g in guard_events if all(g.get(k) == event[k] for k in GUARD_FIELDS)]
            require(timing is not None and timing["exit_code"] == -15
                    and event["action"] == "SIGTERM"
                    and event["memory_max_bytes"] == CONTRACT_RSS_BYTES
                    and event["rss_tree_bytes"] >= event["soft_trip_bytes"]
                    and abs(event["seconds_from_arm_end"]) <= 2 and len(matches) == 1,
                    "memory guard event differs")
        elif obs["class"] == "resource_oom":
            require(timing is not None and timing["exit_code"] == -9
                    and wall < CONTRACT_WALL_SECONDS - CAP_SLACK_SECONDS,
                    "out-of-memory kill differs")
        else:
            require(False, "unknown resource failure class")
        records.append({"kind": "resolution", "sample": sample, "tool": tool,
                        "metric": "execution", "reason": "irreducible_assembler_failure",
                        "evidence": reference})
    require(records, "empty resource failure report")
    return records


def input_claims(report):
    """(sample, tool, input) triples a cited report states for its arms.

    A field names a sample (``sample`` or ``alias``), a tool or an input
    (``input_sha256`` or ``input_variant``); enclosing objects supply the
    names an inner one omits. A candidate diagnostic report names only
    its candidate arm. Nothing here infers an input the report does not state.
    """
    found = set()

    def walk(node, sample, tool):
        if isinstance(node, dict):
            for key in ("sample", "alias"):
                if isinstance(node.get(key), str):
                    sample = node[key]
                    break
            if isinstance(node.get("tool"), str):
                tool = node["tool"]
            for key in ("input_sha256", "input_variant"):
                if isinstance(node.get(key), str) and sample and tool:
                    found.add((sample, tool, node[key]))
            for value in node.values():
                walk(value, sample, tool)
        elif isinstance(node, list):
            for value in node:
                walk(value, sample, tool)

    schema = report.get("schema") if isinstance(report, dict) else None
    walk(report, None, "ivanka" if isinstance(schema, str)
         and schema.startswith("ivanka.work-candidate-") else None)
    return frozenset(found)


def replacement_bound(claims, cohort, sample, tool):
    """Only evidence stating the adopted replacement input describes a replaced row."""
    return (sample, tool, cohort[sample]) in claims


def superseded_batch_members(fresh, panel, cohort, claims=frozenset()):
    """Drop regenerated members that an intent 024 replacement supersedes.

    A replaced parent is scored only through its replacement input, so a
    resolution of the original input is not an obligation of the live
    panel, nor evidence about the replacement (intent 024: the replaced
    case's results are history, not scored). Members for other samples, or
    whose report states the adopted replacement input and that remain
    unresolved on it, are preserved.
    """
    outstanding = dict(obligations(panel))
    result = []
    for record in fresh:
        members = [m for m in record["members"]
                   if not (m.get("sample") in cohort and (
                       (m.get("sample"), m.get("tool"), record["metric"]) not in outstanding
                       or not replacement_bound(claims, cohort, m["sample"], m.get("tool"))))]
        result.append({**record, "members": members}
                      if len(members) != len(record["members"]) else record)
    return result


def revalidate_fact_records(records, existing_records):
    """Carry already-adopted facts verbatim; never refresh or invent them."""
    from benchmarks.workplan import FACTS

    existing = {}
    for record in existing_records or []:
        if record.get("kind") != "fact":
            continue
        name = record.get("name")
        require(isinstance(name, str) and name, "invalid existing fact record")
        require(name not in existing, "duplicate existing fact record")
        existing[name] = record
    facts = {}
    for record in records:
        name = record.get("name")
        require(isinstance(name, str) and name in FACTS, "unknown fact record")
        require(name not in facts, "non-unique fact record")
        require(record.get("verified") is True, "fact must be verified")
        evidence = record.get("evidence")
        require(isinstance(evidence, str) and Path(evidence).is_absolute(),
                "fact evidence path must be absolute")
        require(Path(evidence).is_file(), "fact evidence missing")
        require(record == existing.get(name), "changed fact record")
        facts[name] = record
    missing = sorted(set(existing) - set(facts))
    require(not missing, "missing fact record: " + ", ".join(missing))
    evidences = [record["evidence"] for record in facts.values()]
    require(len(evidences) == len(set(evidences)), "non-unique fact evidence")
    return len(facts)


REPEAT_METHOD = "max minus min over distinct successful receipts of one exact image/input group"


def observed_repeat_groups(evidence):
    """Every same-image/input repeat group with two or more receipts, both axes."""
    groups = []
    for version in integrated_versions(evidence):
        for (sample, input_sha256), receipts in repeat_measurements(version).items():
            if len(receipts) < 2:
                continue
            for axis in REPEAT_AXES:
                pairs = sorted((pin, record[axis]) for pin, record in receipts.items()
                               if record[axis] is not None)
                if len(pairs) < 2:
                    continue
                values = [value for _, value in pairs]
                groups.append({
                    "axis": axis, "sample": sample, "span": max(values) - min(values),
                    "identity": version["identity"], "input_sha256": input_sha256,
                    "receipts": [{"evidence_sha256": pin, "value": value}
                                 for pin, value in pairs]})
    return groups


def comparable_repeat_group(group):
    """One repeat group as exact comparable values, not JSON number spellings."""
    receipts = group.get("receipts")
    require(isinstance(receipts, list), "repeat group receipts missing")
    return (group.get("identity"), group.get("sample"), group.get("input_sha256"),
            group.get("axis"), rational(group.get("span", "")),
            tuple(sorted((r.get("evidence_sha256"), rational(r.get("value", "")))
                         for r in receipts)))


def repeat_noise_records(evidence, report, reference, canonical_samples):
    """Rebind adopted repeat spans to the signed snapshot's own receipts.

    The cited report is a derivation, not a measurement. Every group and span
    is recomputed from the integrated versions' published diagnostics exactly
    as the live query derives its RAM spans, so a span the snapshot no longer
    contains is a changed observation, not a silently carried number.
    """
    require(report.get("method") == REPEAT_METHOD
            and report.get("qualification_claim") is False
            and SHA40.fullmatch(str(report.get("snapshot", "")))
            and SHA40.fullmatch(str(report.get("main_head", ""))),
            "unexpected repeat span report")
    versions = integrated_versions(evidence)
    require(report.get("versions_scanned") == len(versions),
            "repeat span report scanned another snapshot")
    groups = observed_repeat_groups(evidence)
    require(sorted(map(comparable_repeat_group, report.get("repeat_groups", [])))
            == sorted(map(comparable_repeat_group, groups)),
            "repeat groups differ from the signed snapshot")
    spans = {}
    for group in groups:
        key = (group["axis"], group["sample"])
        if group["span"] > spans.get(key, {}).get("span", -1):
            spans[key] = group
    adoptable = [{"kind": "repeat_noise", "axis": axis, "sample": sample,
                  "span": str(entry["span"])}
                 for (axis, sample), entry in sorted(spans.items())]
    require(report.get("adoptable_repeat_noise") == adoptable,
            "adoptable repeat noise differs")
    require(report.get("coverage") == {
        "samples_with_span": len({sample for _, sample in spans}),
        "canonical_samples": canonical_samples, "groups": len(groups)},
            "repeat span coverage differs")
    return [{**record, "evidence": reference} for record in adoptable]


def revalidate_records(public, records, *, aligner_sha, aligner_version, reader=None,
                       version=None, panel=None, cohort=None, evidence=None,
                       existing_records=None):
    """Every existing record must be justified by its own cited report.

    A frozen rival's replacement-input calibration report is regenerated
    through the same signed-version reader that produced it, so its
    records need the signed assembler evidence.
    """
    def read_report(reference):
        path = Path(reference)
        require(path.is_absolute(), "replayable evidence report path must be absolute")
        return json.loads(path.read_bytes())
    reader = reader or read_report
    cache = {}

    def report_for(reference):
        if reference not in cache:
            cache[reference] = reader(reference)
        return cache[reference]
    grouped = defaultdict(list)
    candidates = defaultdict(list)
    calibration = defaultdict(list)
    fact_records = []
    noise_records = defaultdict(list)
    for record in records:
        if record.get("kind") == "fact":
            fact_records.append(record)
            continue
        if record.get("kind") == "repeat_noise":
            noise_records[record.get("evidence")].append(record)
            continue
        if record.get("tool") == "ivanka":
            require(record["kind"] == "metric" and version is not None,
                    "candidate requires exact version reconciliation")
            candidates[record["evidence"]].append(record)
            continue
        kind, metric = record["kind"], record.get("metric")
        if kind == "metric":
            report = report_for(record["evidence"])
            if isinstance(report, dict) and report.get("schema") == RIVAL_SCHEMA:
                calibration[record["evidence"]].append(record)
                continue
        require((kind, metric) in {("metric", "exact_coverage"), ("metric", "soft_clip_count"),
                                   ("resolution_batch", "retired_instructions"), ("resolution_batch", "peak_ram"),
                                   ("resolution_batch", "likelihood"),
                                   ("resolution", "execution")},
                "unrelated record needs separate reconciliation: " + str((kind, metric)))
        grouped[(kind, metric, record["evidence"])].append(record)
    counts = defaultdict(int)
    if fact_records or any(r.get("kind") == "fact" for r in (existing_records or [])):
        counts["fact"] = revalidate_fact_records(fact_records, existing_records)
    for reference, old in noise_records.items():
        require(evidence is not None and panel is not None,
                "repeat noise requires signed version and panel evidence")
        fresh = repeat_noise_records(evidence, report_for(reference), reference,
                                     len(panel.rows))
        key = lambda record: (record.get("axis"), record.get("sample"),
                              rational(record["span"]))
        require(sorted(map(key, old)) == sorted(map(key, fresh)),
                "adopted repeat noise differs")
        counts["repeat_noise"] += len(old)
    for (kind, metric, reference), old in grouped.items():
        report = report_for(reference)
        if kind == "resolution_batch":
            if metric == "retired_instructions" and all(
                    m["tool"] == "ivanka" for m in old[0]["members"]):
                require(version is not None, "candidate requires exact version reconciliation")
                fresh = historical_candidate_counter_records(version, report, reference)
            elif metric == "likelihood":
                fresh = likelihood_budget.records(public, report, reference)
            else:
                fresh = (historical_counter_records if metric == "retired_instructions"
                         else historical_ram_records)(public, report, reference)
            if cohort and panel is not None:
                fresh = superseded_batch_members(fresh, panel, cohort,
                                                 input_claims(report))
            require(old == fresh, "historical counter resolution changed")
            counts[metric] += len(old[0]["members"])
            continue
        if kind == "resolution" and report.get("schema") == unavailable_arms.SCHEMA:
            require(evidence is not None, "unavailable arms require signed version evidence")
            fresh = unavailable_arms.records(evidence, report, reference)
        elif kind == "resolution" and report.get("schema") == cap_failures.SCHEMA:
            require(evidence is not None, "replacement cap failures require signed version evidence")
            fresh = cap_failures.records(evidence, report, reference)
        elif kind == "resolution":
            fresh = (resource_contract_failure_records
                     if report.get("schema") == RESOURCE_CONTRACT_SCHEMA
                     else terminal_failure_records)(public, report, reference)
        elif metric == "exact_coverage":
            fresh, _ = coverage_proposals(public, report, reference)
        else:
            fresh, _, _ = clipping_proposals(
                public, [(reference, report)], aligner_sha=aligner_sha,
                aligner_version=aligner_version)
        by_arm = {(r["sample"], r["tool"]): r for r in fresh}
        require(len(by_arm) == len(fresh), "duplicate regenerated arm")
        for record in old:
            key = record["sample"], record["tool"]
            require(by_arm.get(key) == record, "adopted source/value differs: " + repr(key))
        counts[metric] += len(old)
    for reference, old in calibration.items():
        require(evidence is not None, "rival calibration requires signed version evidence")
        report = report_for(reference)
        arm = version_for(evidence, report["binding"])
        require(arm["tool"] in RIVALS and arm["tool"] == report["binding"]["tool"],
                "rival calibration names another assembler")
        fresh = candidate_records(arm, report, reference,
                                  aligner_sha=aligner_sha, aligner_version=aligner_version)
        by_metric = {(r["sample"], r["tool"], r["metric"]): r for r in fresh}
        require(len(by_metric) == len(fresh), "duplicate rival calibration metric")
        for record in old:
            key = record["sample"], record["tool"], record["metric"]
            require(by_metric.get(key) == record, "adopted rival calibration differs: " + repr(key))
            counts[record["metric"]] += 1
    for reference, old in candidates.items():
        fresh = candidate_records(version, report_for(reference), reference,
                                  aligner_sha=aligner_sha, aligner_version=aligner_version)
        by_metric = {(r["sample"], r["tool"], r["metric"]): r for r in fresh}
        require(len(by_metric) == len(fresh), "duplicate candidate metric")
        for record in old:
            key = record["sample"], record["tool"], record["metric"]
            require(by_metric.get(key) == record, "adopted candidate source/value differs")
            counts[record["metric"]] += 1
    return dict(counts)


def partition_missing_candidate_sources(records):
    """Omit only absent candidate artifacts, not malformed or conflicting evidence."""
    checked = {}
    retained, omitted = [], []
    for record in records:
        if record.get("tool") != "ivanka" or record["kind"] != "metric":
            retained.append(record)
            continue
        reference = record["evidence"]
        if reference not in checked:
            path = Path(reference)
            require(path.is_absolute(), "replayable evidence report path must be absolute")
            if path.exists() or path.is_symlink():
                report = json.loads(path.read_bytes())
                # Replayable reports do not require the original batch.
                # Leave malformed retained sources to strict validation.
                if "retained_source" not in report and "historical_source" not in report:
                    path = Path(report["binding"]["batch"]) / "prepared_manifest.json"
            checked[reference] = (
                None if path.exists() or path.is_symlink() else str(path))
        missing = checked[reference]
        if missing is None:
            retained.append(record)
        else:
            omitted.append({"record": record, "missing": missing})
    return retained, omitted


def reconcile_superseded(records, panel, cohort, reader=None):
    """Remove adopted evidence that an intent 024 replacement supersedes.

    The live panel holds only replacement measurements for a replaced parent,
    so original-input metrics and resolutions no longer describe it. A record
    on a replaced parent stays only if its cited report states the adopted
    replacement input for that arm and the reader still accepts it. Returns
    the kept records and explicit counts; nothing is dropped silently.
    """
    def read_report(reference):
        path = Path(reference)
        require(path.is_absolute(), "replayable evidence report path must be absolute")
        return json.loads(path.read_bytes())
    reader = reader or read_report
    cache = {}

    def claims(reference):
        if reference not in cache:
            try:
                cache[reference] = input_claims(reader(reference))
            except (OSError, ValueError):
                # An unreadable report cannot show that it measured the replacement.
                cache[reference] = frozenset()
        return cache[reference]

    rows = {row.id: row for row in panel.rows}
    outstanding = dict(obligations(panel))
    kept, metrics, resolutions, members = [], 0, 0, 0
    for record in records:
        kind = record.get("kind")
        if kind == "metric" and record.get("sample") in cohort:
            row, tool = rows[record["sample"]], record["tool"]
            value = rational(record["value"])
            current = row.value(record["metric"], tool)
            if (not row.success(tool) or (current is not None and current != value)
                    or not replacement_bound(claims(record["evidence"]), cohort,
                                             record["sample"], tool)):
                metrics += 1
                continue
        elif kind == "resolution" and record.get("sample") in cohort:
            if not replacement_bound(claims(record["evidence"]), cohort,
                                     record["sample"], record.get("tool")):
                resolutions += 1
                continue
        elif kind == "resolution_batch":
            metric = record["metric"]
            retained = []
            for member in record["members"]:
                key = (member.get("sample"), member.get("tool"), metric)
                if member.get("sample") in cohort and (
                        key not in outstanding
                        or not replacement_bound(claims(record["evidence"]), cohort,
                                                 member["sample"], member.get("tool"))):
                    members += 1
                    continue
                retained.append(member)
            if not retained:
                continue  # every member superseded; an empty batch resolves nothing
            if len(retained) != len(record["members"]):
                record = {**record, "members": retained}
        kept.append(record)
    return kept, {"metric_records": metrics, "resolution_records": resolutions,
                  "batch_members": members}


def prepare(report, evidence, public, *, snapshot, existing_root, out,
            aligner_sha, aligner_version, omit_missing_candidate_sources=False):
    path = Path(existing_root)/"current.json"
    raw = path.read_bytes()
    old = json.loads(raw)
    require(old["schema"] == SCHEMA, "unsupported work evidence schema")
    version = [v for v in integrated_versions(evidence)
               if v["identity"] == old["identity"] and v["source_commit"] == old["source"]]
    require(len(version) == 1, "candidate identity no longer integrated")
    version = version[0]
    cohort = read_cohort(existing_root, report) or {}
    panel = panel_from_snapshot(report, evidence, version, cohort or None)
    records, omitted = (partition_missing_candidate_sources(old["records"])
                        if omit_missing_candidate_sources else (old["records"], []))
    records, superseded = reconcile_superseded(records, panel, cohort)
    counts = revalidate_records(public, records, aligner_sha=aligner_sha,
                               aligner_version=aligner_version, version=version,
                               panel=panel, cohort=cohort, evidence=evidence,
                               existing_records=old["records"])
    before = resolve(panel, {}, defer_candidate_execution=True)["pending_count"]
    new = {**old, "snapshot": snapshot, "records": records}
    out.mkdir()
    with (out/"current.json").open("x") as f:
        json.dump(new, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    _, resolutions, _, observed, _ = load_bundle(
        out, {branch_data.REF: snapshot}, version, panel)
    after = resolve(observed, resolutions, defer_candidate_execution=True)["pending_count"]
    require(path.read_bytes() == raw, "existing bundle changed during refresh")
    result = {"old_snapshot": old["snapshot"], "snapshot": snapshot,
              "old_sha256": hashlib.sha256(raw).hexdigest(),
              "proposed_sha256": hashlib.sha256((out/"current.json").read_bytes()).hexdigest(),
              "revalidated": counts, "record_count": len(records),
              "omitted_candidate_records": omitted,
              "cohort_replaced_parents": len(cohort),
              "superseded_records": superseded,
              "pending_without_bundle": before, "pending_after": after,
              "qualification_claim": False}
    with (out/"readback.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "existing-root", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    for name in ("snapshot", "aligner-sha", "aligner-version"):
        p.add_argument("--"+name, required=True)
    p.add_argument("--omit-missing-candidate-sources", action="store_true",
                   help="propose only revalidated records; list absent candidate sources in readback")
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    result = prepare(read_json(assets["runs.json"]), read_json(assets["assembler-evidence.json"]),
                     json.loads(assets["runs.json"]), snapshot=a.snapshot,
                     existing_root=a.existing_root, out=a.out,
                     aligner_sha=a.aligner_sha, aligner_version=a.aligner_version,
                     omit_missing_candidate_sources=a.omit_missing_candidate_sources)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
