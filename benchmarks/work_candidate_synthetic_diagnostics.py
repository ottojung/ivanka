"""Backfill work-graph diagnostics from sealed ordinary candidate arms.

Use the exact signed image/version observation, canonical input reads and
sealed uncovered MAX table. No assembly, new metric policy or shared-state
mutation. Each report is an ordinary reproducible work-evidence source.
"""
import argparse
import base64
from collections import defaultdict
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import tempfile
import zlib
from fractions import Fraction

from benchmarks import purged_reruns
from benchmarks import (
    read_metrics_continuity, read_metrics_kmer_support,
    read_metrics_exact_budget, uncovered_consensus,
)
from benchmarks.assembler_bench import (
    branch_data, continuity_support, exact_likelihood, kmer_support,
    version_publication as vp,
)
from benchmarks.assembler_bench.px_exact_source import calculator
from benchmarks.assembler_bench.version_publication_reconciliation import source_document
from benchmarks.expanded import p0_physical_evidence as physical
from benchmarks.expanded import p0_release_readback as p0rb
from benchmarks.expanded import p1_full464_controller as ctl
from benchmarks.expanded import p1_synthetic_readback as rb
from benchmarks.kernel_accounting.public import values as kernel_values
from benchmarks.read_metrics_oracle import Config, original_pair_sample
from benchmarks.work_evidence import (
    SCHEMA as BUNDLE_SCHEMA, SHA64, apply_counted_attempts, integrated_versions, require)
from benchmarks.qualification_dsl import RIVALS, rational
from benchmarks.compressed_tables import open_table
from benchmarks.weighted_alignment import read_evidence as read_unmapped, validate_evidence
from benchmarks.work_exact_coverage import longest_uncovered
from benchmarks.work_rival_coverage_bundle import validate_calculated_tracks, validate_counts
from benchmarks.work_rival_softclip_bundle import histogram
from benchmarks.work_uncovered_coverage_backfill import calculate_group
from benchmarks.work_uncovered_softclips import fasta, measure, FLAGS, METHOD, REFERENCE_POLICY

SCHEMA = "ivanka.work-candidate-synthetic-diagnostics.v1"
PHYSICAL_SCHEMA = "ivanka.work-candidate-physical-diagnostics.v1"
# A frozen original rival on an adopted intent 024 replacement input. The
# original-row rival diagnostics are published; replacement arms are not.
RIVAL_SCHEMA = "ivanka.work-rival-calibration-diagnostics.v1"


def arm_tool(version):
    """The roster tool of a signed image version this module may replay."""
    image = version["identity"]
    require(version["kind"] == "image" and version["container_image_id"] == image
            and version["tool"] in ("ivanka", *RIVALS), "not a signed roster image")
    return version["tool"]


def frozen_rival_versions(evidence):
    """Signed frozen original-rival image versions (replacement inputs only)."""
    return [v for v in evidence.get("image_versions", [])
            if v.get("tool") in RIVALS and v.get("kind") == "image"
            and v.get("identity") == v.get("container_image_id")
            and SHA64.fullmatch(v.get("identity", ""))]


def version_for(evidence, binding):
    """The one signed version a diagnostic binding names, by tool and identity."""
    tool = binding.get("tool", "ivanka")
    pool = integrated_versions(evidence) if tool == "ivanka" else frozen_rival_versions(evidence)
    found = [v for v in pool if v["tool"] == tool and v["identity"] == binding["identity"]
             and v["source_commit"] == binding["source_commit"]]
    require(len(found) == 1, "diagnostic binding names no unique signed version")
    return found[0]


def published_case(version, alias, *, cohort="synthetic", variant=None):
    """The signed arm of an original input, or of one replacement input variant.

    A founder-sanctioned rerun of a purged success counts in place of it, and
    a founder-approved counted later attempt of an original input counts in
    place of its preferred case, exactly as the comparator panel counts them.
    """
    if variant is None:
        cases = {}
        for r in version["cases"]:
            if r.get("input_variant"):
                continue
            key = (r["cohort"], r["canonical_alias"])
            require(key not in cases, "duplicate version case")
            cases[key] = r
        counted = apply_counted_attempts(version, cases)
        rows = [counted[(cohort, alias)]] if (cohort, alias) in counted else []
    else:
        rows = [r for r in purged_reruns.counted_cases(version) if r["cohort"] == cohort
                and r.get("input_variant") == variant == r.get("input_sha256")
                and r["canonical_alias"] == alias + "-" + variant[:16]]
    require(len(rows) == 1 and rows[0]["outcome"] == "success",
            "no unique successful published candidate arm")
    return rows[0]


def calibration_source(calibration):
    """Replacement (intent 024) input of one pinned calibration-plan case."""
    from benchmarks.expanded import calibration_execution as execution
    require(isinstance(calibration, dict)
            and set(calibration) == {"case_id", "plan_path", "plan_sha256"}
            and Path(calibration["plan_path"]).is_absolute(),
            "invalid calibration input binding")
    name = calibration["case_id"]
    plan = execution.load_plan(Path(calibration["plan_path"]), calibration["plan_sha256"],
                               Path(ctl.DEFAULT_DATA), [name])
    entry = plan["cases"][name]
    alias, original, _ = vp.canonical()[entry["parent_id"]]
    hashes = entry["candidate_sha256"]
    fingerprint = ctl.input_fingerprint(hashes)
    require(fingerprint != original, "calibration variant equals original input")
    data = Path(plan["candidate_root"]) / name
    reads = tuple(data / ("reads/R" + str(n) + ".fastq.gz") for n in (1, 2))
    return alias, fingerprint, hashes, reads, Path(plan["candidate_root"])


def calibration_spec(batch):
    """The registered calibration source of an armed batch, if any.

    Candidate replacement arms use the core-calibration source; frozen rival
    replacement arms use the frozen-calibration source. The binder checks
    that the source kind matches the version's tool.
    """
    path = Path(batch).parent.parent / "version-source.json"
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    if spec.get("schema") not in (vp.CORE_CALIBRATION, vp.CALIBRATION):
        return None
    require(set(spec) == {"schema", "campaign_path", "campaign_sha256", "plan_path", "plan_sha256"}
            and Path(spec["campaign_path"]) == path.parent / "campaign.json",
            "invalid core calibration source")
    return spec


def bind_calibration(batch, version, spec):
    """Replay a candidate arm on an adopted replacement input exactly as published.

    The same guarded calibration readback that the version publisher uses
    decides the terminal observation; the signed input-variant case pins it.
    """
    from benchmarks.expanded import calibration_readback as crb
    source, image = version["source_commit"], version["identity"]
    tool = arm_tool(version)
    require(spec["schema"] == (vp.CORE_CALIBRATION if tool == "ivanka" else vp.CALIBRATION),
            "calibration source kind differs from tool")
    root = Path(spec["campaign_path"]).parent
    campaign = vp.pinned(root / "campaign.json", spec["campaign_sha256"])
    require(campaign.get("calibration_rival") == (None if tool == "ivanka" else tool)
            and campaign.get("armed") is True
            and campaign.get("calibration_plan_sha256") == spec["plan_sha256"]
            and campaign["candidate_image"] == image
            and campaign["candidate_source_commit"] == source,
            "calibration campaign identity differs")
    report = crb.collect(root, campaign_sha=spec["campaign_sha256"],
                         plan_path=Path(spec["plan_path"]), plan_sha=spec["plan_sha256"],
                         parent_root=Path(ctl.DEFAULT_DATA), tool=tool, source=source,
                         image=image, receipt_sha=campaign["receipt_sha256"])
    found = [r for r in report["records"] if Path(r["evidence_root"]).parent == batch]
    require(len(found) == 1 and found[0]["status"] == "verified"
            and found[0]["tool"] == tool and found[0]["source_commit"] == source
            and found[0]["image"] == image and found[0]["plan_sha256"] == spec["plan_sha256"],
            "no unique verified calibration observation")
    record = found[0]
    calibration = {"case_id": record["case"], "plan_path": spec["plan_path"],
                   "plan_sha256": spec["plan_sha256"]}
    alias, fingerprint, hashes, reads, data = calibration_source(calibration)
    require(record["candidate_sha256"] == hashes, "calibration candidate identity differs")
    folder = Path(record["evidence_root"])
    case_bytes = (folder / "case.json").read_bytes()
    seal_bytes = (folder / "terminal_evidence.json").read_bytes()
    require(vp.digest(case_bytes) == record["case_sha256"]
            and vp.digest(seal_bytes) == record["terminal_sha256"],
            "calibration case or seal differs")
    row = json.loads(case_bytes)
    arm = crb.historical.verify_row(batch, row, source, image, data, hashes)
    read_pins = {k: hashes[k] for k in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
    return bind_artifacts(batch, version, row, alias, fingerprint, arm, reads, read_pins,
                          cohort="synthetic", case_bytes=case_bytes, seal_bytes=seal_bytes,
                          raw=(folder / "conseq_all.csv").read_bytes(), calibration=calibration)


def bind(batch, version):
    """Replay the same exact terminal observation as the version publisher."""
    batch = Path(batch).resolve()
    source, image = version["source_commit"], version["identity"]
    tool = arm_tool(version)
    prepared = physical.read_json(batch / "prepared_manifest.json")
    names = prepared["explicit_case_list"]
    require(len(names) == 1, "ordinary singleton case required")
    spec = calibration_spec(batch)
    if tool != "ivanka":
        # Original-row rival diagnostics are published; only adopted
        # replacement-input arms of frozen rivals are replayed here.
        require(spec is not None, "rival diagnostics need a frozen calibration arm")
        return bind_calibration(batch, version, spec)
    if names[0].startswith("physical-canary-"):
        return bind_physical(batch, version)
    if spec is not None:
        return bind_calibration(batch, version, spec)
    data = Path(ctl.DEFAULT_DATA)
    known = {r["id"]: r["sha256"] for r in vp.pinned(
        data / "cohort.json", ctl.PINS["cohort.json"])["cases"]}
    rows = rb.validate_batch(batch, source, image, known,
                             ctl.PINS["phase-synthetic464/results.jsonl"], require_sealed=True)
    require(len(rows) == 1, "ordinary singleton case required")
    row = rows[0]
    name = row["case_id"]
    alias, fingerprint, _ = vp.canonical()[name]
    arm = rb.verify_row(batch, row, source, image, data, known[name], require_sealed=True)
    reads = tuple(data / name / ("reads/R" + str(n) + ".fastq.gz") for n in (1, 2))
    read_pins = {k: known[name][k] for k in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
    return bind_outputs(batch, version, row, alias, fingerprint, arm, reads, read_pins,
                        cohort="synthetic")


def bind_physical(batch, version):
    """Use the ordinary physical publication replay and original canonical reads."""
    source, image = version["source_commit"], version["identity"]
    original, pairs, _ = p0rb.canonical_inputs()
    verified = list(physical.batch_rows(batch, image, source))
    rows = physical.read_rows(batch / "results.jsonl")
    require(len(verified) == len(rows) == 1, "ordinary singleton physical case required")
    (alias, fingerprint, arm), = verified
    row, = rows
    require(alias in original and fingerprint == original[alias]["input_sha256"]
            and row["case_hashes"] == pairs[alias] and arm == row["result"],
            "physical candidate input differs")
    p0rb.verify_seal(batch, row, pairs[alias], image)
    spec, _ = p0rb.load_pinned_json(p0rb.SPEC, p0rb.SPEC_PIN, label="physical input spec")
    item = spec["cases"][row["case_id"]]
    reads = tuple(Path(item["reads_dir"]) / item[key] for key in ("r1", "r2"))
    return bind_outputs(batch, version, row, alias, fingerprint, arm, reads, pairs[alias],
                        cohort="real")


def bind_outputs(batch, version, row, alias, fingerprint, arm, reads, read_pins, *, cohort):
    folder = batch / row["case_id"]
    return bind_artifacts(batch, version, row, alias, fingerprint, arm, reads, read_pins,
                          cohort=cohort, case_bytes=(folder / "case.json").read_bytes(),
                          seal_bytes=(folder / "terminal_evidence.json").read_bytes(),
                          raw=(folder / "conseq_all.csv").read_bytes())


def bind_artifacts(batch, version, row, alias, fingerprint, arm, reads, read_pins, *,
                   cohort, case_bytes, seal_bytes, raw, calibration=None):
    """Rebind the exact signed execution and diagnostic inputs, including retained copies."""
    source, image = version["source_commit"], version["identity"]
    name = row["case_id"]
    require(calibration is None or calibration["case_id"] == name,
            "calibration case differs")
    case = published_case(version, alias, cohort=cohort,
                          variant=None if calibration is None else fingerprint)
    require(arm["status"] == "success"
            and vp.digest(vp.encode(arm)) == case["evidence_sha256"]
            and fingerprint == row["input_sha256"] == case["input_sha256"],
            "sealed arm differs from signed observation")
    seal = json.loads(seal_bytes)
    pin = seal["metrics"]["outputs"]["conseq_all.csv"]["sha256"]
    require(vp.digest(raw) == pin
            and arm["uncovered_alignment"]["uncovered"]["output_sha256"] == pin,
            "uncovered stage differs from terminal seal")
    require(all(not path.is_symlink() and path.is_file()
                and ctl.sha256(path) == read_pins[key]
                for path, key in zip(reads, ("reads/R1.fastq.gz", "reads/R2.fastq.gz"), strict=True)),
            "canonical read pair differs")
    binding = {"sample": alias, "source_commit": source, "identity": image,
               "batch": str(batch), "case_id": name,
               "input_sha256": fingerprint, "evidence_sha256": case["evidence_sha256"],
               "case_sha256": vp.digest(case_bytes),
               "seal_sha256": vp.digest(seal_bytes),
               "uncovered_sha256": pin, "reads": read_pins}
    if calibration is not None:
        # Intent 024 replacement input: the alias names the parent row, the
        # plan case names the exact adopted input, never the original reads.
        binding["calibration"] = dict(calibration)
    tool = arm_tool(version)
    if tool != "ivanka":
        require(calibration is not None, "rival arm requires a replacement input")
        binding["tool"] = tool
    return binding, reads, raw, arm


def capture_retained(binding, raw):
    """Keep only the exact small files needed to replay a published diagnostic."""
    folder = Path(binding["batch"]) / binding["case_id"]
    case = (folder / "case.json").read_bytes()
    seal = (folder / "terminal_evidence.json").read_bytes()
    require(vp.digest(case) == binding["case_sha256"]
            and vp.digest(seal) == binding["seal_sha256"]
            and vp.digest(raw) == binding["uncovered_sha256"],
            "diagnostic source changed during retention")
    retained = {"case": case.decode("utf-8"), "seal": seal.decode("utf-8"),
                "uncovered": raw.decode("utf-8")}
    if "tool" in binding:
        # The rival-only unmapped estimator reads these two covered-stage tables.
        retained.update(unmapped_tables(folder))
    return retained


def unmapped_tables(folder):
    """The logical covered-stage nucleotide and remap tables, compactly."""
    with open_table(Path(folder) / "nuc.csv") as stream:
        nuc = stream.read().encode("utf-8")
    remap = (Path(folder) / "remap_counts.csv").read_bytes()
    return {"nuc": base64.b64encode(zlib.compress(nuc, 9)).decode("ascii"),
            "remap_counts": base64.b64encode(remap).decode("ascii")}


def rival_unmapped(binding, arm, seal, *, folder=None, retained=None):
    """Unmapped-to-covered evidence of the sealed covered stage of a rival arm."""
    covered = arm["final_dominant"]["conseq_csv_sha256"]
    outputs = seal["metrics"]["outputs"]
    require(outputs["conseq.csv"]["sha256"] == covered,
            "covered stage differs from terminal seal")
    kwargs = {"image": binding["identity"], "input_sha256": binding["input_sha256"],
              "final_sha256": covered}
    if retained is None:
        proof = read_unmapped(folder, **kwargs)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "nuc.csv").write_bytes(zlib.decompress(base64.b64decode(retained["nuc"])))
            Path(tmp, "remap_counts.csv").write_bytes(base64.b64decode(retained["remap_counts"]))
            proof = read_unmapped(tmp, **kwargs)
    require(proof["nuc_sha256"] == outputs["nuc.csv"]["sha256"],
            "unmapped nucleotide table differs from terminal seal")
    validate_evidence(proof, **kwargs)
    return proof


def canonical_source(name):
    """Obtain original read paths and pins from the existing frozen cohort."""
    if name.startswith("physical-canary-"):
        alias = name.removeprefix("physical-canary-")
        original, pairs, _ = p0rb.canonical_inputs()
        require(alias in original, "canonical physical case required")
        spec, _ = p0rb.load_pinned_json(p0rb.SPEC, p0rb.SPEC_PIN, label="physical input spec")
        item = spec["cases"][name]
        reads = tuple(Path(item["reads_dir"]) / item[key] for key in ("r1", "r2"))
        return alias, original[alias]["input_sha256"], pairs[alias], reads, "real"
    data = Path(ctl.DEFAULT_DATA)
    known = {r["id"]: r["sha256"] for r in vp.pinned(
        data / "cohort.json", ctl.PINS["cohort.json"])["cases"]}
    require(name in known, "canonical synthetic case required")
    alias, fingerprint, _ = vp.canonical()[name]
    reads = tuple(data / name / ("reads/R" + str(n) + ".fastq.gz") for n in (1, 2))
    return alias, fingerprint, known[name], reads, "synthetic"


def bind_retained(version, binding, retained):
    """Replay an already-published arm without its disposable execution directory.

    The current signed case digest authenticates the complete arm in case.json.
    The same arm pins the uncovered table, original reads and accounting.
    The copied terminal seal and original case bytes preserve the original
    diagnostic binding, rather than substituting a same-alias execution.
    """
    image, source = version["identity"], version["source_commit"]
    tool = arm_tool(version)
    tables = set() if tool == "ivanka" else {"nuc", "remap_counts"}
    require(set(retained) == {"case", "seal", "uncovered"} | tables
            and all(isinstance(v, str) for v in retained.values()),
            "invalid retained diagnostic source")
    require(binding.get("tool", "ivanka") == tool, "retained diagnostic tool differs")
    case_bytes, seal_bytes, raw = (retained[k].encode("utf-8")
                                   for k in ("case", "seal", "uncovered"))
    row, seal = json.loads(case_bytes), json.loads(seal_bytes)
    arm, name = row["result"], row["case_id"]
    calibration = binding.get("calibration")
    if calibration is None:
        alias, fingerprint, hashes, reads, cohort = canonical_source(name)
    else:
        require(calibration.get("case_id") == name, "retained calibration case differs")
        alias, fingerprint, hashes, reads, _ = calibration_source(calibration)
        cohort = "synthetic"
    read_pins = {k: hashes[k] for k in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
    require(row["candidate_image"] == image and row["candidate_source_commit"] == source
            and row["case_hashes"] == hashes
            and fingerprint == ctl.input_fingerprint(hashes)
            and arm["sha256"] == image and arm["truth_used_at_assembly_time"] is False
            and arm["source_hashes"]["image_id"] == image
            and all(arm["source_hashes"].get(k) == v for k, v in hashes.items()),
            "retained candidate source or original inputs differ")
    require(seal["sealed"] is True and seal["candidate"] == arm
            and seal["guard"] == row["guard"]
            and seal["source_hashes"] == arm["source_hashes"]
            and ("case_sha256" not in seal or seal["case_sha256"] == vp.digest(case_bytes)),
            "retained terminal seal differs")
    if calibration is not None:
        planned = row.get("calibration") or {}
        require(planned.get("case_id") == name
                and planned.get("plan_sha256") == calibration["plan_sha256"]
                and planned.get("candidate_sha256") == hashes,
                "retained calibration input differs")
    return bind_artifacts(Path(binding["batch"]), version, row, alias, fingerprint, arm,
                          reads, read_pins, cohort=cohort, case_bytes=case_bytes,
                          seal_bytes=seal_bytes, raw=raw, calibration=calibration)


def bind_historical(version, report):
    """Recover a formerly adopted report, not a new execution observation.

    The original ordinary bundle is evidence of earlier validation. The exact
    current signed case must still match, and the original read and output
    bytes must be available. No missing case or seal is reconstructed.
    """
    require("calibration" not in report["binding"],
            "replacement inputs have no historical reports")
    historical = report["historical_source"]
    require("retained_source" not in report
            and set(historical) == {"prior_bundle", "prior_bundle_sha256",
                                    "prior_report", "prior_report_sha256", "uncovered"},
            "unexpected historical diagnostic source")
    original_bytes = Path(historical["prior_report"]).read_bytes()
    bundle_bytes = Path(historical["prior_bundle"]).read_bytes()
    require(vp.digest(original_bytes) == historical["prior_report_sha256"]
            and vp.digest(bundle_bytes) == historical["prior_bundle_sha256"],
            "historical report or bundle changed")
    original = json.loads(original_bytes)
    require(original == {k: v for k, v in report.items() if k != "historical_source"}
            and "retained_source" not in original and "historical_source" not in original,
            "historical report differs from previously adopted report")
    bundle = json.loads(bundle_bytes)
    binding = report["binding"]
    image, source = version["identity"], version["source_commit"]
    require(version["kind"] == "image" and version["container_image_id"] == image
            and version["tool"] == "ivanka" and bundle["schema"] == BUNDLE_SCHEMA
            and bundle["identity"] == binding["identity"] == image
            and bundle["source"] == binding["source_commit"] == source,
            "historical candidate identity differs")
    alias, fingerprint, hashes, reads, cohort = canonical_source(binding["case_id"])
    case = published_case(version, alias, cohort=cohort)
    pins = {k: hashes[k] for k in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
    require(alias == binding["sample"]
            and fingerprint == binding["input_sha256"] == case["input_sha256"]
            and binding["evidence_sha256"] == case["evidence_sha256"]
            and binding["reads"] == pins,
            "historical signed observation differs")
    require(all(not path.is_symlink() and path.is_file()
                and ctl.sha256(path) == pins[key]
                for path, key in zip(reads, pins, strict=True)),
            "historical canonical read pair differs")
    raw = historical["uncovered"].encode("utf-8")
    require(vp.digest(raw) == binding["uncovered_sha256"],
            "historical uncovered stage differs")
    prior = [r for r in bundle["records"] if r["evidence"] == historical["prior_report"]]
    require(prior and all(r["kind"] == "metric" and r["tool"] == "ivanka"
                          and r["sample"] == alias for r in prior),
            "historical report not previously adopted")
    return binding, raw, case, prior


def report_schema(binding):
    if "tool" in binding:
        return RIVAL_SCHEMA
    return PHYSICAL_SCHEMA if binding["sample"].startswith("R") else SCHEMA


def bound_seal(binding, retained=None):
    """The terminal seal bytes the binding pins, from the batch or its retained copy."""
    raw = (retained["seal"].encode("utf-8") if retained is not None else
           (Path(binding["batch"]) / binding["case_id"] / "terminal_evidence.json").read_bytes())
    require(vp.digest(raw) == binding["seal_sha256"], "terminal seal differs from binding")
    return json.loads(raw)


def base_proof(binding, total, pairs):
    """Existing diagnostic proof interfaces need only the source and sampling."""
    return {"source": binding, "config": asdict(Config()),
            "sampling": {"method": "bottom-k", "original_pair_count": total,
                         "sampled_pairs": pairs},
            "stages": {"uncovered": {"status": "measured", "provenance": "execution_pinned",
                       "source_sha256": {"conseq_all.csv": binding["uncovered_sha256"]},
                       "counts": {"pairs": pairs},
                       "values": {"seeded_mean_pair_nll_upper_bound": None}}}}


def calculate(batch, version, *, aligner, aligner_sha, aligner_version, scratch, likelihood_only=False,
              prior_refusal=None):
    require(prior_refusal is None or likelihood_only, "a likelihood retry is likelihood-only")
    binding, reads, raw, arm = bind(batch, version)
    cfg = Config()
    seqs = [s for _, s in uncovered_consensus.whole_seed_rows(raw, uncovered=True).values()]
    pairs, total = original_pair_sample(*reads, cfg.max_pairs)
    base = base_proof(binding, total, len(pairs))
    report = {"schema": report_schema(binding), "qualification_claim": False, "binding": binding,
              "base": base, "mode": "likelihood" if likelihood_only else "fast"}
    if likelihood_only:
        exact_likelihood.verify_implementation()
        # docs/bench/exact-likelihood-retry-batch.md: a primary budget refusal
        # may be retried once at the existing larger limit; the new proof
        # retains the refusal and make_proof validates the retry history.
        budget = (exact_likelihood.CELL_BUDGET if prior_refusal is None
                  else exact_likelihood.RETRY_CELL_BUDGET)
        result, = read_metrics_exact_budget.evaluate_many([seqs], pairs, cfg, budgets=[budget])
        report["likelihood"] = exact_likelihood.make_proof(
            base, "uncovered", result, prior_refusal=prior_refusal)
    else:
        continuity_support.verify_implementation()
        kmer_support.verify_implementation()
        report["continuity"] = continuity_support.make_proof(
            base, "uncovered", read_metrics_continuity.evaluate(seqs, pairs, cfg))
        report["kmer"] = kmer_support.make_proof(
            base, "uncovered", read_metrics_kmer_support.evaluate(seqs, pairs, cfg))
        selected = longest_uncovered(raw, binding["uncovered_sha256"])
        report["coverage"] = (calculate_group(calculator(), reads, [selected])[selected]
                              if selected else {"status": "no_eligible_uncovered_sequence"})
        require(ctl.sha256(aligner) == aligner_sha
                and subprocess.check_output([str(aligner), "--version"], text=True).strip() == aligner_version,
                "clipping aligner differs")
        report["clipping_policy"] = {"binary_sha256": aligner_sha, "version": aligner_version,
                                     "flags": list(FLAGS), "method": METHOD,
                                     "reference_policy": REFERENCE_POLICY}
        reference = fasta(seqs)
        report["clipping"] = measure(aligner, reads, reference, total, scratch)
        if report["clipping"]["status"] == "measured":
            report["clipping"]["calculation_group"] = vp.digest(
                reference + json.dumps(binding["reads"], sort_keys=True).encode())
        report["instructions"] = kernel_values(arm.get("kernel_accounting")).get("kernel_instructions_user")
        if "tool" in binding:
            report["unmapped"] = rival_unmapped(
                binding, arm, bound_seal(binding),
                folder=Path(binding["batch"]) / binding["case_id"])
    require(bind(batch, version)[0] == binding, "source changed during calculation")
    report["retained_source"] = capture_retained(binding, raw)
    return report


def records(version, report, reference, *, aligner_sha, aligner_version):
    """Revalidate actual version and stage plus the existing metric proofs."""
    require(report["schema"] in (SCHEMA, PHYSICAL_SCHEMA, RIVAL_SCHEMA)
            and report["qualification_claim"] is False,
            "unexpected candidate diagnostic report")
    historical = "historical_source" in report
    retained = report.get("retained_source")
    if historical:
        binding, raw, signed_case, prior = bind_historical(version, report)
    elif retained is not None:
        binding, _, raw, arm = bind_retained(version, report["binding"], retained)
    else:
        binding, _, raw, arm = bind(report["binding"]["batch"], version)
    tool = binding.get("tool", "ivanka")
    require(report["schema"] == report_schema(binding) and report["binding"] == binding,
            "candidate diagnostic source differs")
    base = report["base"]
    total = base["sampling"]["original_pair_count"]
    pairs = min(Config().max_pairs, total)
    require(type(total) is int and total >= 0 and base == base_proof(binding, total, pairs),
            "candidate sampling proof differs")
    metrics = {}
    if report["mode"] == "likelihood":
        value = exact_likelihood.validate(report["likelihood"], base, "uncovered")
        if value is not None:
            metrics["likelihood"] = rational(value)
    else:
        require(report["mode"] == "fast", "unknown diagnostic mode")
        c = continuity_support.validate(report["continuity"], base, "uncovered")
        k = kmer_support.validate(report["kmer"], base, "uncovered")
        for key, value in (("continuity", c["longest_supported_segment_nt"]),
                           ("kmer_precision", k["molecule_kmer_precision"]),
                           ("kmer_recall", k["molecule_kmer_recall"])):
            if value is not None:
                metrics[key] = rational(value)
        coverage = report["coverage"]
        if coverage["status"] == "calculated":
            selected = longest_uncovered(raw, binding["uncovered_sha256"])
            require(selected and len(selected) == coverage["length"]
                    and vp.digest(selected.encode()) == coverage["selected_sequence_sha256"],
                    "coverage selected sequence differs")
            value = validate_counts(coverage)
            validate_calculated_tracks(coverage, value)
            metrics["exact_coverage"] = value
        require(report["clipping_policy"] == {"binary_sha256": aligner_sha, "version": aligner_version,
                 "flags": list(FLAGS), "method": METHOD, "reference_policy": REFERENCE_POLICY},
                "clipping policy differs")
        clip = report["clipping"]
        if clip["status"] == "measured":
            v, d = clip["counts"], clip["denominators"]
            mapped, unmapped, bases, clipped = (v[k] for k in (
                "primary_mapped", "primary_unmapped", "read_bases", "soft_clipped_bases"))
            require(all(type(x) is int and x >= 0 for x in (mapped, unmapped, bases, clipped))
                    and mapped > 0 and mapped + unmapped == 2 * total
                    and 0 <= clipped <= bases and bases > 0
                    and clip["original_pair_count"] == total
                    and d["all_primary_records"] == 2 * total
                    and d["mapped_primary_records"] == mapped
                    and d["mapped_primary_read_bases"] == bases,
                    "clipping count differs")
            value = Fraction(1000 * clipped, bases)
            require(rational(clip["value"]) == value, "clipping ratio differs")
            seqs = [s for _, s in uncovered_consensus.whole_seed_rows(raw, uncovered=True).values()]
            require(vp.digest(fasta(seqs)) == clip["reference_fasta_sha256"]
                    and SHA64.fullmatch(clip["sam_sha256"]), "clipping reference or SAM digest differs")
            require(histogram(clip) == vp.digest(
                fasta(seqs) + json.dumps(binding["reads"], sort_keys=True).encode()),
                "clipping calculation binding differs")
            metrics["soft_clip_count"] = value
        if historical:
            # A public numeric projection corroborates the prior count but
            # cannot reconstruct the original PMU comparability receipt.
            require(report["instructions"] == signed_case["diagnostics"].get("kernel_instructions_user"),
                    "historical instruction count differs from signed projection")
        else:
            user = kernel_values(arm.get("kernel_accounting")).get("kernel_instructions_user")
            require(report["instructions"] == user, "retired instructions differ from sealed accounting")
            if type(user) is int and user > 0:
                metrics["retired_instructions"] = user
        if tool != "ivanka":
            # Recompute from the pinned covered-stage tables; never trust the
            # report's counts alone.
            proof = rival_unmapped(binding, arm, bound_seal(binding, retained),
                                   folder=Path(binding["batch"]) / binding["case_id"],
                                   retained=retained)
            require(report["unmapped"] == proof, "unmapped-to-covered evidence differs")
            metrics["unmapped_to_covered_fraction"] = rational(validate_evidence(proof))
        else:
            require("unmapped" not in report, "candidate arms have no unmapped weight")
    if historical:
        expected = [{"kind": "metric", "sample": binding["sample"], "tool": "ivanka",
                     "metric": name, "value": str(value),
                     "evidence": report["historical_source"]["prior_report"]}
                    for name, value in sorted(metrics.items())]
        require(expected == sorted((r for r in prior if r["metric"] != "retired_instructions"),
                                   key=lambda r: r["metric"]),
                "historical diagnostic differs from previously adopted value")
    return [{"kind": "metric", "sample": binding["sample"], "tool": tool,
             "metric": name, "value": str(value), "evidence": reference}
            for name, value in sorted(metrics.items())]


def retain_report(version, report, *, aligner_sha, aligner_version):
    """Copy a previously validated report with its exact replay inputs; no recalculation."""
    kwargs = {"aligner_sha": aligner_sha, "aligner_version": aligner_version}
    old = records(version, report, "retention", **kwargs)
    if "retained_source" in report or "historical_source" in report:
        return report
    binding, _, raw, _ = bind(report["binding"]["batch"], version)
    require(binding == report["binding"], "candidate diagnostic source differs")
    retained = {**report, "retained_source": capture_retained(binding, raw)}
    require(records(version, retained, "retention", **kwargs) == old,
            "retained diagnostic measurements differ")
    return retained


def case_alias(name):
    if name.startswith("physical-canary-"):
        alias = name.removeprefix("physical-canary-")
        require(alias in physical.ROSTER, "canonical physical case required")
        return alias
    require(name in vp.canonical(), "canonical synthetic case required")
    return vp.canonical()[name][0]


def batch_inputs(version, *, campaign=None, batches=None):
    """Select ordinary singleton batches; never infer source from a folder name."""
    require((campaign is None) != (batches is None), "choose campaign or batches")
    expected = {}
    if campaign is not None:
        root = Path(campaign)
        doc = json.loads((root / "campaign.json").read_bytes())
        require(doc["candidate_source_commit"] == version["source_commit"]
                and doc["candidate_image"] == version["identity"], "campaign identity differs")
        batches = [root / name / "result" for name in doc["explicit_case_list"]]
        expected = {batch.resolve(): name for batch, name in
                    zip(batches, doc["explicit_case_list"], strict=True)}
    selected = []
    seen = set()
    for batch in batches:
        batch = Path(batch).resolve()
        prepared = physical.read_json(batch / "prepared_manifest.json")
        names = prepared["explicit_case_list"]
        require(len(names) == 1, "ordinary singleton case required")
        require(batch not in expected or names[0] == expected[batch], "campaign case differs")
        spec = calibration_spec(batch)
        if spec is None:
            alias = case_alias(names[0])
        else:
            # The binder replays the full calibration readback; this only names the row.
            alias = calibration_source({"case_id": names[0], "plan_path": spec["plan_path"],
                                        "plan_sha256": spec["plan_sha256"]})[0]
        require(alias not in seen, "duplicate candidate diagnostic case")
        seen.add(alias)
        # Explicit selection permits a signed subset of multiple campaigns.
        # The binder below checks full source and input identities as before.
        selected.append((alias, batch))
    return selected


FAST_METRICS = frozenset(("continuity", "exact_coverage", "kmer_precision",
                          "kmer_recall", "retired_instructions", "soft_clip_count"))


def missing_reports(version, bundle, snapshot, *, likelihood_only):
    """The adopted bundle determines work selection, not new metric evidence."""
    require(bundle.get("schema") == BUNDLE_SCHEMA
            and bundle["snapshot"] == snapshot
            and bundle["source"] == version["source_commit"]
            and bundle["identity"] == version["identity"]
            and isinstance(bundle["records"], list),
            "existing bundle does not identify the exact snapshot and candidate")
    observed = defaultdict(set)
    for row in bundle["records"]:
        kind = row.get("kind")
        if kind == "metric" and row.get("tool") == "ivanka":
            observed[row["sample"]].add(row["metric"])
        elif row.get("reason") in ("historical_unrecoverable", "not_applicable"):
            # These are the metric-resolution reasons accepted by the work
            # graph. Respect them for selection only; never synthesize a value
            # or change the validated bundle when recovering a measurement.
            if kind == "resolution" and row.get("tool") == "ivanka":
                observed[row["sample"]].add(row["metric"])
            elif kind == "resolution_batch":
                for member in row["members"]:
                    if member["tool"] == "ivanka":
                        observed[member["sample"]].add(row["metric"])
    metrics = {"likelihood"} if likelihood_only else FAST_METRICS
    return {row["canonical_alias"]: row["evidence_sha256"] for row in version["cases"]
            if row["outcome"] == "success" and not row.get("input_variant")
            and not metrics <= observed[row["canonical_alias"]]}


def registry_candidates(version, registry, wanted):
    """Locate signed ordinary arms; the registry is a locator, not the binder."""
    registry = Path(registry).resolve()
    require((registry / "ready").is_dir() and (registry / "requests").is_dir(),
            "version publication registry is unavailable")
    candidates = defaultdict(set)
    errors = []
    names = {name: row[0] for name, row in vp.canonical().items()}
    names.update(("physical-canary-" + alias, alias) for alias in physical.ROSTER)
    for path in sorted((registry / "ready").glob("*.json")):
        matches = set()
        origin = None
        stage = "ready"
        try:
            values = json.loads(path.read_bytes())
            matches = {row["canonical_alias"] for v in values
                       if v.get("identity") == version["identity"]
                       and v.get("source_commit") == version["source_commit"]
                       for row in v["cases"] + v.get("other_attempts", [])
                       if not row.get("input_variant") and row["outcome"] == "success"
                       and row["canonical_alias"] in wanted
                       and wanted[row["canonical_alias"]] == row["evidence_sha256"]}
            if not matches:
                continue
            stage = "request"
            req = vp.pinned(registry / "requests" / path.name, path.stem)
            require(req["schema"] == vp.REQUEST, "unknown publication request")
            if req["kind"] != "core-campaign":
                continue
            stage = "source_manifest"
            spec, origin = source_document(registry, req)
            stage = "campaign_manifest"
            campaign_path = Path(spec["campaign_path"])
            # Metadata retention does not retain the underlying campaign.
            # A missing campaign must remain unavailable even if its request
            # manifest survives in the archive.
            try:
                campaign_path.lstat()
            except FileNotFoundError as exc:
                raise ValueError("registered campaign manifest unavailable") from exc
            campaign = vp.pinned(campaign_path, spec["campaign_sha256"])
            require(campaign["candidate_image"] == version["identity"]
                    and campaign["candidate_source_commit"] == version["source_commit"],
                    "registered campaign identity differs")
            for name in campaign["explicit_case_list"]:
                alias = names.get(name)
                if alias in matches:
                    candidates[alias].add(campaign_path.parent / name / "result")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append({"request": path.stem, "stage": stage,
                           "samples": sorted(matches), "source_origin": origin,
                           "error": str(exc)})
    return candidates, errors


def discover_pending(version, registry, bundle, snapshot, out, *,
                     aligner_sha, aligner_version, likelihood_only=False, aliases=None):
    """Find replayable sources for missing diagnostics without rerunning assemblies."""
    wanted = missing_reports(version, bundle, snapshot, likelihood_only=likelihood_only)
    scope = {}
    if aliases is not None:
        known = {row["canonical_alias"] for row in version["cases"]
                 if not row.get("input_variant")}
        requested = set(aliases)
        require(bool(requested) and len(requested) == len(aliases) and requested <= known,
                "invalid diagnostic alias selection")
        scope = {"requested_aliases": sorted(requested),
                 "not_pending": sorted(requested - wanted.keys())}
        wanted = {alias: digest for alias, digest in wanted.items() if alias in requested}
    candidates, errors = registry_candidates(version, registry, wanted)
    selected, unavailable, existing = [], {}, []
    mode = "likelihood" if likelihood_only else "fast"
    for alias in sorted(wanted):
        dest = Path(out) / (alias + ".json")
        if dest.exists():
            report = json.loads(dest.read_bytes())
            require(report["binding"]["sample"] == alias and report["mode"] == mode,
                    "existing report sample or mode differs")
            records(version, report, str(dest), aligner_sha=aligner_sha,
                    aligner_version=aligner_version)
            existing.append(alias)
            continue
        refused = []
        for batch in sorted(candidates.get(alias, ())):
            try:
                binding, _, _, _ = bind(batch, version)
                require(binding["sample"] == alias
                        and binding["evidence_sha256"] == wanted[alias],
                        "discovered batch differs from signed observation")
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
                refused.append({"batch": str(batch), "error": str(exc)})
                continue
            selected.append((alias, batch))
            break
        else:
            locator_errors = [e for e in errors if alias in e["samples"]]
            unavailable[alias] = refused + locator_errors or [
                {"error": "no matching ordinary registered source"}]
    return selected, {"mode": mode, "selected": [alias for alias, _ in selected],
                      "existing_reports": existing, "unavailable": unavailable,
                      "registry_errors": errors, **scope}


def prior_likelihood_refusal(path, batch, alias):
    """The primary-budget refusal of one existing likelihood report, or an error."""
    old = json.loads(Path(path).read_bytes())
    proof = old.get("likelihood") if isinstance(old, dict) else None
    require(old.get("mode") == "likelihood" and Path(old["binding"]["batch"]) == Path(batch)
            and old["binding"]["sample"] == alias
            and isinstance(proof, dict) and proof.get("schema") == exact_likelihood.SCHEMA
            and proof.get("status") == "budget_exceeded"
            and proof.get("cell_budget") == exact_likelihood.CELL_BUDGET,
            "likelihood retry needs the same batch's primary budget refusal")
    return proof


def backfill(version, selected, out, *, aligner, aligner_sha, aligner_version,
             scratch, likelihood_only=False, retry_from=None):
    out = Path(out)
    require(retry_from is None or (likelihood_only and Path(retry_from).resolve() != out.resolve()),
            "a likelihood retry writes beside, never over, the refused reports")
    out.mkdir(exist_ok=True)
    for alias, batch in selected:
        dest = out / (alias + ".json")
        if dest.exists():
            old = json.loads(dest.read_bytes())
            require(Path(old["binding"]["batch"]) == batch
                    and old["binding"]["sample"] == alias,
                    "existing report refers to a different batch")
            require(old["mode"] == ("likelihood" if likelihood_only else "fast"), "report mode differs")
            records(version, old, str(dest), aligner_sha=aligner_sha, aligner_version=aligner_version)
            continue
        prior = (None if retry_from is None else
                 prior_likelihood_refusal(Path(retry_from) / (alias + ".json"), batch, alias))
        report = calculate(batch, version, aligner=aligner, aligner_sha=aligner_sha,
                           aligner_version=aligner_version, scratch=scratch,
                           likelihood_only=likelihood_only, prior_refusal=prior)
        require(report["binding"]["sample"] == alias, "candidate alias differs")
        rows = records(version, report, str(dest), aligner_sha=aligner_sha, aligner_version=aligner_version)
        with dest.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        print(alias, [(r["metric"], r["value"]) for r in rows], flush=True)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("snapshot", "identity"):
        p.add_argument("--" + name, required=True)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--campaign", type=Path)
    source.add_argument("--batch", type=Path, nargs="+")
    source.add_argument("--registry", type=Path, help="discover missing signed ordinary arms")
    p.add_argument("--existing-root", type=Path, help="current adopted bundle for discovery")
    p.add_argument("--aliases", nargs="+", help="scope registry discovery to signed case aliases")
    source.add_argument("--retain-report", type=Path, nargs="+",
                        help="copy existing verified reports with compact replay inputs")
    p.add_argument("--aligner", type=Path)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--aligner-sha")
    p.add_argument("--aligner-version")
    p.add_argument("--likelihood-only", action="store_true")
    p.add_argument("--retry-refused-from", type=Path,
                   help="directory of primary likelihood reports refused at the cell budget; "
                        "retry each once at the larger limit")
    a = p.parse_args(argv)
    if a.retry_refused_from is not None and not a.likelihood_only:
        p.error("--retry-refused-from requires --likelihood-only")
    if a.aliases is not None and a.registry is None:
        p.error("--aliases requires registry discovery")
    if (a.registry is None) != (a.existing_root is None):
        p.error("registry discovery requires --registry and --existing-root together")
    if a.retain_report and a.likelihood_only:
        p.error("retention preserves each existing report's mode")
    if not a.retain_report and not a.likelihood_only and any(x is None for x in (
            a.aligner, a.scratch, a.aligner_sha, a.aligner_version)):
        p.error("fast diagnostics require aligner, scratch, aligner-sha and aligner-version")
    return a


def main():
    a = parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    evidence = json.loads(assets["assembler-evidence.json"])
    # A frozen rival identity selects its replacement-input arms; the
    # binder refuses anything else for a rival.
    version, = [v for v in integrated_versions(evidence) + frozen_rival_versions(evidence)
                if v["identity"] == a.identity]
    if a.retain_report:
        a.out.mkdir()
        for path in a.retain_report:
            report = retain_report(version, json.loads(path.read_bytes()),
                                   aligner_sha=a.aligner_sha, aligner_version=a.aligner_version)
            dest = a.out / report["mode"] / (report["binding"]["sample"] + ".json")
            dest.parent.mkdir(exist_ok=True)
            with dest.open("x") as stream:
                json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
                stream.write("\n")
            print(dest, flush=True)
        return
    if a.registry is not None:
        bundle = json.loads((a.existing_root / "current.json").read_bytes())
        selected, discovery = discover_pending(
            version, a.registry, bundle, a.snapshot, a.out,
            aligner_sha=a.aligner_sha, aligner_version=a.aligner_version,
            likelihood_only=a.likelihood_only, aliases=a.aliases)
        print("REGISTRY_DISCOVERY", json.dumps(discovery, sort_keys=True), flush=True)
    else:
        selected = batch_inputs(version, campaign=a.campaign, batches=a.batch)
    backfill(version, selected, a.out, aligner=a.aligner, aligner_sha=a.aligner_sha,
             aligner_version=a.aligner_version, scratch=a.scratch,
             likelihood_only=a.likelihood_only, retry_from=a.retry_refused_from)


if __name__ == "__main__":
    main()
