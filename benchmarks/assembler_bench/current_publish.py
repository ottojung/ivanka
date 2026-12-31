"""Transactional, monotone publication of current MiCall cohorts to ordinary UI."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

from . import run_storage
from .current_inputs import PANEL, PHYSICAL_MANIFEST, PROGRESS_SCHEMA
from .current_validation_v2 import V6_COHORT_SHA
from .remap_diagnostic import TOOL_ID
from .remap_runner import (IMAGE_ID, INVOCATION_SHA256,
                           SOURCE_COMMIT, digest as runner_digest)
from .current_runs import current,write
from .public_view import merge_evidence, sanitize_document
from .site_build import validate_public_site
from .workload_activity import snapshot as worker_snapshot


def frozen_date(root):
    manifest=Path(root)/"run_manifest.json"
    if not manifest.is_file():
        raise ValueError("cannot publish before the source run is frozen")
    return datetime.fromtimestamp(
        manifest.stat().st_mtime,timezone.utc).strftime("%Y-%m-%d")


HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _verified_remap_retry(prior_row, row, alias, cohort):
    """Independently verify a failed->measured diagnostic retry at publish.

    The published hash alone is not proof. Every identity must match the
    canonical cohort/alias/read/image/source pins, the previous failure
    receipt must be retained, and both readings must be finite.
    """
    evidence = (row.get("measurement_evidence") or {}).get(TOOL_ID)
    if not isinstance(evidence, dict):
        return False
    receipt = evidence.get("receipt_sha256")
    old = (prior_row.get("measurement_evidence") or {}).get(TOOL_ID)
    prior_receipt = old.get("receipt_sha256") if isinstance(old, dict) else None
    if not (isinstance(receipt, str) and HEX64.fullmatch(receipt)
            and isinstance(prior_receipt, str) and HEX64.fullmatch(prior_receipt)):
        return False
    if evidence.get("prior_failure_receipt_sha256") != prior_receipt:
        return False
    # A combined cohort publishes R-R### / S-H### aliases; canonicalize back
    # to the underlying real/synthetic case before checking any pin.
    source_alias, source_cohort = alias, cohort
    if cohort == "combined" and isinstance(alias, str):
        if alias.startswith("R-"):
            source_alias, source_cohort = alias[2:], "real"
        elif alias.startswith("S-"):
            source_alias, source_cohort = alias[2:], "synthetic"
    manifest = {"real": PHYSICAL_MANIFEST,
                "synthetic": V6_COHORT_SHA}.get(source_cohort)
    if (manifest is None
            or evidence.get("canonical_manifest_sha256") != manifest
            or evidence.get("reference_panel_sha256") != PANEL
            or evidence.get("image_sha256") != IMAGE_ID
            or evidence.get("frozen_master_commit") != SOURCE_COMMIT
            or evidence.get("invocation_sha256") != INVOCATION_SHA256):
        return False
    reads = evidence.get("read_sha256")
    if (not isinstance(reads, dict) or set(reads) != {"R1", "R2"}
            or any(not (isinstance(reads[key], str) and HEX64.fullmatch(reads[key]))
                   for key in ("R1", "R2"))):
        return False
    pair = evidence.get("paired_input_sha256")
    if not (isinstance(pair, str) and HEX64.fullmatch(pair)):
        return False
    # Bind the pair digest to these exact reads; a bare 64-hex string is not
    # evidence. The retry must use the SAME attested pair as the failed case.
    if runner_digest(reads) != pair:
        return False
    prior_reads = old.get("read_sha256") if isinstance(old, dict) else None
    if (prior_reads != reads or old.get("paired_input_sha256") != pair):
        return False
    if (evidence.get("canonical_alias") is not None
            and evidence["canonical_alias"] != source_alias):
        return False
    score = (row.get("score") or {}).get(TOOL_ID)
    if score is None:
        score = row.get("diagnostics", {}).get(TOOL_ID, {}).get("covered_alignment_score")
    seconds = (row.get("seconds") or {}).get(TOOL_ID)
    if not (type(score) in (int, float) and math.isfinite(score) and score >= 0):
        return False
    return bool(type(seconds) in (int, float) and math.isfinite(seconds)
                and 0 < seconds <= 2400)


def monotone(prior,current, *, migrate_alignment=False):
    old={run["cohort"]:run for run in prior["runs"]}
    new={run["cohort"]:run for run in current["runs"]}
    if set(old)!=set(new):
        raise ValueError("current cohort identities disappeared")
    for cohort,now in new.items():
        before=old[cohort]
        from .uncovered_publication import REVISION
        was_uncovered = before.get("alignment_revision") == REVISION
        is_uncovered = now.get("alignment_revision") == REVISION
        if was_uncovered and not is_uncovered:
            raise ValueError("uncovered score revision cannot revert")
        alignment_rollover = is_uncovered and not was_uncovered
        if alignment_rollover and not migrate_alignment:
            raise ValueError("uncovered metric migration requires explicit approval")
        if (now["id"]!=before["id"] or now["images"]!=before["images"]
                or now["expected_sample_count"]!=before["expected_sample_count"]):
            raise ValueError("current MiCall source identity changed")
        # A live publish may never erase the diagnostic roster arm.
        old_entry = next((item for item in before.get("roster", [])
                          if item.get("id") == TOOL_ID), None)
        new_entry = next((item for item in now.get("roster", [])
                          if item.get("id") == TOOL_ID), None)
        if (TOOL_ID in before.get("tools", [])
                and (TOOL_ID not in now.get("tools", [])
                     or new_entry is None)):
            raise ValueError("live publish erased the remap roster")
        if (old_entry is not None and new_entry is not None
                and old_entry.get("status") == "measured"
                and new_entry.get("status") in ("pending", "unavailable")):
            raise ValueError("live publish reverted a measured remap arm")
        for name in now["tools"]:
            before_finished = before.get("tool_progress", {}).get(
                name, {}).get("finished", 0)
            if (now.get("tool_progress", {}).get(name, {}).get("finished", 0)
                    < before_finished):
                raise ValueError("live result count regressed")
        previous={row["alias"]:row for row in before["samples"]}
        observed={row["alias"]:row for row in now["samples"]}
        for alias,row in previous.items():
            newer=observed.get(alias)
            if newer is None:
                raise ValueError("verified case vanished")
            for tool in now["tools"]:
                old_score = row.get("score", {}).get(tool)
                prior_covered = row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score")
                new_covered = newer.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score")
                old_correction = row.get("measurement_evidence", {}).get(tool, {}).get("legacy_covered_truth_correction")
                new_correction = newer.get("measurement_evidence", {}).get(tool, {}).get("legacy_covered_truth_correction")
                if old_correction is not None and new_correction != old_correction:
                    raise ValueError("legacy correction disappeared or changed")
                historical = new_covered
                if new_correction is not None:
                    from .uncovered_legacy_pilots import check_correction
                    source_cohort = cohort if cohort != "combined" else ("real" if alias.startswith("R-") else "synthetic")
                    source_alias = alias if cohort != "combined" else alias[2:]
                    historical = check_correction(source_cohort, source_alias, tool, new_correction, new_covered)
                    if old_correction is not None and prior_covered != new_covered:
                        raise ValueError("corrected covered score changed")
                expected_prior = new_covered if old_correction else historical
                if prior_covered is not None and prior_covered != expected_prior:
                    raise ValueError("previously preserved covered score changed")
                new_score = historical if alignment_rollover else newer.get("score", {}).get(tool)
                if old_score is not None and new_score != old_score:
                    raise ValueError("previously scored MiCall arm changed")
                # Verified sidecar diagnostics belong to immutable scored arms.
                # A publication without the pinned registry may not erase them.
                old_profile = row.get("exact_profiles", {}).get(tool)
                if old_score is not None and old_profile is not None and tool in before["images"]:
                    if newer.get("exact_profiles", {}).get(tool) != old_profile:
                        raise ValueError("previously verified exact coverage profile changed")
                    original = row.get("diagnostics", {}).get(tool, {})
                    published = newer.get("diagnostics", {}).get(tool, {})
                    for key, value in original.items():
                        if key.startswith("exact_coverage_") and published.get(key) != value:
                            raise ValueError("previously verified exact coverage metric changed")
                from .read_metrics_archive_publication import KEY as ARCHIVE_KEY, is_uncovered_completion
                from .read_metrics_publication import KEY as PX_READ_KEY, METRICS as READ_KEYS
                prior_read = row.get(ARCHIVE_KEY, {}).get(tool)
                new_read = newer.get(ARCHIVE_KEY, {}).get(tool)
                prior_px = row.get("measurement_evidence", {}).get(tool, {}).get(PX_READ_KEY)
                new_px = newer.get("measurement_evidence", {}).get(tool, {}).get(PX_READ_KEY)
                if prior_read is not None or prior_px is not None:
                    completion=(prior_read is not None and new_read != prior_read
                                and is_uncovered_completion(prior_read,new_read))
                    keys=READ_KEYS if not completion else {
                        k for k in READ_KEYS if not k.startswith("uncovered_")}
                    if ((prior_read is not None and new_read != prior_read and not completion)
                            or (prior_px is not None and new_px != prior_px)
                            or any(row.get("diagnostics", {}).get(tool, {}).get(k)
                                   != newer.get("diagnostics", {}).get(tool, {}).get(k)
                                   for k in keys)):
                        raise ValueError("previously verified read metric changed or disappeared")
                from .exact_likelihood import KEY as NLL_KEY, METRICS as NLL_KEYS, is_budget_retry
                prior_nll = row.get(NLL_KEY,{}).get(tool,{})
                new_nll = newer.get(NLL_KEY,{}).get(tool,{})
                if (any(new_nll.get(stage)!=proof and not is_budget_retry(proof,new_nll.get(stage))
                        for stage,proof in prior_nll.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in NLL_KEYS)):
                    raise ValueError("previously verified exact likelihood changed or disappeared")
                from .kmer_support import KEY as KMER_KEY, METRICS as KMER_KEYS
                prior_kmer = row.get(KMER_KEY,{}).get(tool,{})
                new_kmer = newer.get(KMER_KEY,{}).get(tool,{})
                if (any(new_kmer.get(stage)!=proof for stage,proof in prior_kmer.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in KMER_KEYS)):
                    raise ValueError("previously verified k-mer support changed or disappeared")
                from .abundance_likelihood import KEY as MLE_KEY, METRICS as MLE_KEYS, is_completion
                prior_mle = row.get(MLE_KEY,{}).get(tool,{})
                new_mle = newer.get(MLE_KEY,{}).get(tool,{})
                if (any(new_mle.get(stage)!=proof and not is_completion(proof,new_mle.get(stage))
                        for stage,proof in prior_mle.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in MLE_KEYS)):
                    raise ValueError("previously verified abundance likelihood changed or disappeared")
                from .continuity_support import KEY as CONTINUITY_KEY, METRICS as CONTINUITY_KEYS
                prior_continuity = row.get(CONTINUITY_KEY,{}).get(tool,{})
                new_continuity = newer.get(CONTINUITY_KEY,{}).get(tool,{})
                if (any(new_continuity.get(stage)!=proof for stage,proof in prior_continuity.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in CONTINUITY_KEYS)):
                    raise ValueError("previously verified continuity support changed or disappeared")
                from .paired_consistency import KEY as PAIRED_KEY, METRICS as PAIRED_KEYS
                prior_paired = row.get(PAIRED_KEY,{}).get(tool,{})
                new_paired = newer.get(PAIRED_KEY,{}).get(tool,{})
                if (any(new_paired.get(stage)!=proof for stage,proof in prior_paired.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in PAIRED_KEYS)):
                    raise ValueError("previously verified paired consistency changed or disappeared")
                from .paired_consistency import V3_KEY as PAIRED_V3_KEY, METRICS_V3 as PAIRED_V3_KEYS
                prior_paired_v3 = row.get(PAIRED_V3_KEY,{}).get(tool,{})
                new_paired_v3 = newer.get(PAIRED_V3_KEY,{}).get(tool,{})
                if (any(new_paired_v3.get(stage)!=proof for stage,proof in prior_paired_v3.items())
                        or any(newer.get("diagnostics",{}).get(tool,{}).get(k)!=v
                               for k,v in row.get("diagnostics",{}).get(tool,{}).items() if k in PAIRED_V3_KEYS)):
                    raise ValueError("previously verified paired consistency v3 changed or disappeared")
                old_seconds = row.get("seconds", {}).get(tool)
                if old_seconds is not None and newer.get("seconds", {}).get(
                        tool) != old_seconds:
                    raise ValueError("previously timed MiCall arm changed")
                old_failures = row.get("failures", [])
                if tool in old_failures and tool not in newer.get("failures", []):
                    if tool == TOOL_ID:
                        # A genuine diagnostic retry may replace a failed
                        # observation with a measured one without the MiCall
                        # checkpoint proof only when the generation path has
                        # verified the receipt against canonical pins and
                        # retained the prior failure receipt. No other arm
                        # gets this exception.
                        if not _verified_remap_retry(row, newer, alias, cohort):
                            raise ValueError("unverified remap retry success")
                        continue
                    proof=newer.get("recovery",{}).get(tool)
                    if (not isinstance(proof,dict)
                            or proof.get("timeout_seconds")!=3000
                            or proof.get("status")!="success"
                            or not isinstance(
                                proof.get("original_checkpoint_sha256"),str)
                            or not isinstance(
                                proof.get("retry_checkpoint_sha256"),str)):
                        raise ValueError("unverified old arm failure disappeared")


def _same_json(left, right, depth=4):
    """Compare exact sorted compact JSON while bounding serialization size.

    Split JSON objects with string keys and lists at structural boundaries.
    Four levels reach each individual sample of the runs report. Keep the
    ordinary JSON encoder for leaves, including numeric types and escaping;
    do not replace serialized equality with Python's 1 == 1.0 semantics.
    """
    if depth and isinstance(left, dict) and isinstance(right, dict) and all(
            type(k) is str for k in left) and all(type(k) is str for k in right):
        return left.keys() == right.keys() and all(
            _same_json(left[k], right[k], depth-1) for k in left)
    if depth and isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _same_json(a, b, depth-1) for a, b in zip(left, right))
    return json.dumps(left, sort_keys=True, separators=(",", ":")) == json.dumps(
        right, sort_keys=True, separators=(",", ":"))


def _check_predecessor(site, generated, *, migrate):
    """Check monotonicity and exact no-op equality in a bounded lifetime."""
    old=run_storage.read(site)
    before=all(run.get("progress_schema")==PROGRESS_SCHEMA
               for run in old["runs"])
    old_synth = next((r for r in old["runs"]
                      if r.get("cohort") == "synthetic"), {})
    new_synth = next((r for r in generated["runs"]
                      if r.get("cohort") == "synthetic"), {})
    rollover = (migrate and old_synth.get("expected_sample_count") == 400
                and new_synth.get("expected_sample_count") == 464
                and new_synth.get("score_origin") ==
                    "micall_final_max_abundant_truths_balanced_v2"
                and new_synth.get("cohort_manifest_sha256") ==
                    "90990f6109553347d37f7754cde63398a4dce57c388f90c2ce4b648530bfdfe4")
    if rollover:
        # A source change invalidates synthetic scores, but does not erase
        # completed physical measurements or allow their replacement.
        physical_before = next(r for r in old["runs"]
                               if r.get("cohort") == "real")
        physical_new = next(r for r in generated["runs"]
                            if r.get("cohort") == "real")
        monotone({"runs":[physical_before]},
                 {"runs":[physical_new]})
    elif before:
        monotone(old,generated,migrate_alignment=migrate)
    elif not migrate:
        raise ValueError("old misleading current cohorts require explicit migration")
    elif any(r.get("progress_schema")==PROGRESS_SCHEMA for r in old["runs"]):
        raise ValueError("partially migrated current runs are unsafe")
    # Exact JSON no-op comparison, without retaining complete serializations.
    # Returning from this function releases the entire predecessor before
    # the caller stages and validates the new site.
    return before and _same_json(generated, {k:v for k,v in old.items() if k!="published_at"})


def _bind_public_attestation(generated, attestation):
    # The source attestation is private evidence: scrub acceptance framing at
    # the publication boundary and bind the published digest to those bytes.
    neutral_attestation=sanitize_document(json.loads(Path(attestation).read_text()))
    attestation_bytes=(json.dumps(neutral_attestation,sort_keys=True,indent=2)+
                       "\n").encode()
    attestation_digest=hashlib.sha256(attestation_bytes).hexdigest()
    for run in generated["runs"]:
        proof=run.get("micall_fork_provenance",{})
        if proof.get("status")=="verified":
            proof["attestation_sha256"]=attestation_digest
    return neutral_attestation


def _check_legacy_remap(generated, evidence):
    # Fail closed: the historical Ivanka-image R001 remap observation must
    # never be published as verified upstream base-image remap data.
    from .remap_legacy_archive import legacy_case, legacy_measurement
    for item in evidence.get("assemblers", []):
        if item.get("id") == TOOL_ID:
            for case in item.get("cases", []):
                if legacy_case(case):
                    raise ValueError("legacy remap R001 observation is not publishable")
    for run in generated.get("runs", []):
        for sample in run.get("samples", []):
            if legacy_measurement(sample, run.get("cohort")):
                raise ValueError("legacy remap R001 observation is not publishable")


def update(site,synth,physical,data,runner,attestation,images,physical_witness,physical_attestation,*,migrate=False,include_workload=False,cohort_order=("real","synthetic"),resources=None,real_retries=None,synthetic_data=None,synthetic_runner=None,px_images=None,remap_root=None,remap_registry=None,coverage=None,uncovered=None,archive_read_metrics=None,exact_likelihood_cache=None,kmer_support_cache=None,abundance_likelihood_cache=None,continuity_support_cache=None,paired_consistency_cache=None,paired_consistency_v3_cache=None):
    site=Path(site)
    if uncovered is not None:
        coverage = uncovered
    when=frozen_date(synth)
    generated=current(synth,physical,data,runner,attestation,images,when,
                      physical_witness,physical_attestation,resources,real_retries,
                      synthetic_data=synthetic_data,synthetic_runner=synthetic_runner,coverage=coverage)
    # Private canonical-seven validation happens on the source artifact,
    # before the neutral public transform. Nothing below this point carries
    # project acceptance into /bench/.
    from .current_validation_v2 import check_current as check_canonical_seven
    check_canonical_seven(generated)
    neutral_attestation = _bind_public_attestation(generated, attestation)
    evidence_path=site/"data/assembler-evidence.json"
    evidence=json.loads(evidence_path.read_text())
    prior_evidence=json.dumps(evidence,sort_keys=True)
    _check_legacy_remap(generated, evidence)
    generated,_=merge_evidence(generated,evidence)
    if remap_registry is not None:
        if remap_root is None:
            raise ValueError("remap receipt root is required with its registry")
        from .remap_cohort_publication import prepare_remap_report
        generated, proof = prepare_remap_report(
            report=generated, root=remap_root, registry=remap_registry,
            public_evidence=evidence)
        print("REMAP_PUBLICATION_PROOF " + json.dumps(proof, sort_keys=True),
              flush=True)
        del proof
    if include_workload:
        generated["workload"]=worker_snapshot(synth,physical,images,
            order=cohort_order,
            storage_conf=os.environ.get("PX_STORAGE_CONF"),
            cohort_roots={"synthetic":synthetic_data,"real":data},
            px_images=px_images)
    if uncovered is not None:
        generated = uncovered.migrate(generated, evidence=evidence)
    if archive_read_metrics is not None:
        archive_read_metrics.apply(generated)
    stores=(exact_likelihood_cache,kmer_support_cache,abundance_likelihood_cache,
            continuity_support_cache,paired_consistency_cache,paired_consistency_v3_cache)
    if any(store is not None for store in stores):
        # A cache entry that is no longer on this machine keeps the exact
        # proof already published for the same binding.
        from .exact_likelihood import KEY as NLL_KEY, Published, published_proofs
        from .abundance_likelihood import KEY as MLE_KEY
        from .kmer_support import KEY as KMER_KEY
        from .continuity_support import KEY as CONTINUITY_KEY
        from .paired_consistency import KEY as PAIRED_KEY, V3_KEY as PAIRED_V3_KEY
        prior=run_storage.read(site)
        def carried(store,key):
            return None if store is None else Published(store,published_proofs(prior,key))
        exact_likelihood_cache=carried(exact_likelihood_cache,NLL_KEY)
        kmer_support_cache=carried(kmer_support_cache,KMER_KEY)
        abundance_likelihood_cache=carried(abundance_likelihood_cache,MLE_KEY)
        continuity_support_cache=carried(continuity_support_cache,CONTINUITY_KEY)
        paired_consistency_cache=carried(paired_consistency_cache,PAIRED_KEY)
        paired_consistency_v3_cache=carried(paired_consistency_v3_cache,PAIRED_V3_KEY)
        del prior
    if exact_likelihood_cache is not None:
        from .exact_likelihood import apply
        apply(generated,exact_likelihood_cache)
    if kmer_support_cache is not None:
        from .kmer_support import apply
        apply(generated,kmer_support_cache)
    if abundance_likelihood_cache is not None:
        from .abundance_likelihood import apply as apply_abundance
        apply_abundance(generated,abundance_likelihood_cache)
    if continuity_support_cache is not None:
        from .continuity_support import apply as apply_continuity
        apply_continuity(generated,continuity_support_cache)
    if paired_consistency_cache is not None:
        from .paired_consistency import apply as apply_paired
        apply_paired(generated,paired_consistency_cache)
    if paired_consistency_v3_cache is not None:
        from .paired_consistency import apply as apply_paired_v3
        apply_paired_v3(generated,paired_consistency_v3_cache)
    same = _check_predecessor(site, generated, migrate=migrate)
    # An additive catalogue can be published without any new sample
    # measurements. Do not leave the site's metric selector on the old schema.
    from .current_mapping import catalog
    snapshot = json.loads((site/"data/mapping-diagnostics.json").read_text())
    if (same and json.dumps(evidence,sort_keys=True)==prior_evidence
            and snapshot.get("metric_catalog") == catalog()):
        print("CURRENT_RUNS_UNCHANGED",flush=True)
        return False
    del prior_evidence, snapshot
    generated["published_at"]=datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix="active-bench-") as scratch:
        stage=Path(scratch)/"bench"
        shutil.copytree(site,stage)
        write(stage,generated,neutral_attestation)
        (stage/"data/assembler-evidence.json").write_text(
            json.dumps(evidence,sort_keys=True,separators=(",",":"))+"\n")
        # Validation reads the staged bytes independently. The source
        # objects are no longer needed and can be released before that read.
        del generated, evidence, neutral_attestation
        validate_public_site(stage)
        for name in (run_storage.path(stage).name,"assembler-evidence.json","mapping-diagnostics.json",
                     "live-fork-attestation.json"):
            source=stage/"data"/name
            destination=site/"data"/name
            pending=destination.with_suffix(".json.pending")
            pending.write_bytes(source.read_bytes())
            pending.replace(destination)
    return True


def archive_registry_options(args, parser):
    """Keep archive readback pins independent of changing live registries."""
    registry = (args.verified_archive_read_metrics_registry,
                args.verified_archive_read_metrics_sha256)
    original = (args.archive_read_metrics_uncovered_registry,
                args.archive_read_metrics_uncovered_sha256)
    extended = (args.archive_read_metrics_extended_registry,
                args.archive_read_metrics_extended_sha256)
    for name, pair in (("archive read metrics", registry),
                       ("archive uncovered", original),
                       ("archive extended uncovered", extended)):
        if bool(pair[0]) != bool(pair[1]):
            parser.error(name + " requires registry and digest")
    if not registry[0]:
        if any(original) or any(extended):
            parser.error("archive uncovered pins require archive read metrics")
        return None
    if not args.synthetic_data or not args.synthetic_runner:
        parser.error("archive read metrics require the current v6 sources")
    if extended[0] and not args.remap_root:
        parser.error("archive extended uncovered pins require remap root")
    # The old CLI implicitly inherited the original uncovered registry.
    # Retain compatibility, but allow a separately pinned historical readback.
    if not original[0]:
        original = (args.verified_uncovered_registry,
                    args.verified_uncovered_sha256)
    return dict(uncovered_registry=original[0], uncovered_sha256=original[1],
                extended_registry=extended[0], extended_sha256=extended[1])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("site","synthetic","real","real-data","runner",
                 "attestation","images","physical-witness","physical-attestation"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--migrate",action="store_true")
    parser.add_argument("--with-activity",action="store_true")
    parser.add_argument("--cohort-order",default="real,synthetic")
    parser.add_argument("--resources",type=Path)
    parser.add_argument("--real-retries",type=Path)
    parser.add_argument("--synthetic-data",type=Path)
    parser.add_argument("--synthetic-runner",type=Path)
    parser.add_argument("--px-identity-inventory",type=Path)
    parser.add_argument("--remap-root", type=Path)
    parser.add_argument("--remap-registry", type=Path)
    # Exact coverage is already carried inside verified case diagnostics.
    # These legacy flags are accepted so the long-running service CLI remains
    # compatible; they never add or replace a measurement.
    parser.add_argument("--exact-real",type=Path)
    parser.add_argument("--exact-synthetic",type=Path)
    parser.add_argument("--verified-exact-registry", type=Path)
    parser.add_argument("--verified-exact-sha256")
    parser.add_argument("--verified-uncovered-registry", type=Path)
    parser.add_argument("--verified-uncovered-sha256")
    parser.add_argument("--verified-extended-uncovered-registry", type=Path)
    parser.add_argument("--verified-extended-uncovered-sha256")
    parser.add_argument("--extended-uncovered-root", type=Path)
    parser.add_argument("--verified-weight-registry", type=Path)
    parser.add_argument("--verified-weight-sha256")
    parser.add_argument("--automatic-read-metrics-cache",type=Path)
    parser.add_argument("--exact-likelihood-cache",type=Path)
    parser.add_argument("--kmer-support-cache",type=Path)
    parser.add_argument("--abundance-likelihood-cache",type=Path)
    parser.add_argument("--continuity-support-cache",type=Path)
    parser.add_argument("--paired-consistency-cache",type=Path)
    parser.add_argument("--paired-consistency-v3-cache",type=Path)
    parser.add_argument("--automatic-read-metrics-registry-versions",type=Path)
    parser.add_argument("--verified-archive-read-metrics-registry",type=Path)
    parser.add_argument("--verified-archive-read-metrics-sha256")
    # Archive readback may use an older pinned retained-sibling registry than
    # the live uncovered publisher. Keep their configuration independent.
    parser.add_argument("--archive-read-metrics-uncovered-registry",type=Path)
    parser.add_argument("--archive-read-metrics-uncovered-sha256")
    parser.add_argument("--archive-read-metrics-extended-registry",type=Path)
    parser.add_argument("--archive-read-metrics-extended-sha256")
    args=parser.parse_args()
    archive_options=archive_registry_options(args,parser)
    if args.automatic_read_metrics_cache and archive_options is None:
        parser.error("automatic read metrics require verified archive source pins")
    if bool(args.verified_exact_registry) != bool(args.verified_exact_sha256):
        parser.error("provide both verified exact coverage registry and digest")
    coverage = None
    if args.verified_exact_registry:
        from .current_exact import Registry
        coverage = Registry(args.verified_exact_registry, args.verified_exact_sha256)
    if bool(args.verified_uncovered_registry) != bool(args.verified_uncovered_sha256):
        parser.error("provide both uncovered registry and digest")
    extended = None
    extended_args = (args.verified_extended_uncovered_registry,
                     args.verified_extended_uncovered_sha256, args.extended_uncovered_root)
    if any(extended_args):
        if not all(extended_args) or not args.verified_uncovered_registry:
            parser.error("extended uncovered registry requires root, both digests and original registry")
        from .uncovered_extended_registry import ExtendedRegistry
        extended = ExtendedRegistry(*extended_args)
    from benchmarks.weighted_alignment import WeightRegistry
    weights = WeightRegistry.optional(args.verified_weight_registry, args.verified_weight_sha256)
    if weights is not None and not args.verified_uncovered_registry:
        parser.error("weight registry requires original uncovered registry")
    uncovered = None
    if args.verified_uncovered_registry:
        from .uncovered_publication import Registry as UncoveredRegistry
        uncovered = UncoveredRegistry(args.verified_uncovered_registry,
                                      args.verified_uncovered_sha256,
                                      args.real_data, args.synthetic_data, coverage, extended, weights)
    archive_read_metrics=None
    if archive_options is not None:
        from .read_metrics_core import CoreArchive
        from .read_metrics_archive_publication import Registry
        archive=CoreArchive(real_root=args.real,real_data=args.real_data,
            real_runner=args.runner,retries=args.real_retries,
            synthetic_root=args.synthetic,synthetic_data=args.synthetic_data,
            synthetic_runner=args.synthetic_runner,images=args.images,
            attestation=args.attestation,physical_witness=args.physical_witness,
            physical_attestation=args.physical_attestation,
            remap_root=args.remap_root, **archive_options)
        cache=None
        if args.automatic_read_metrics_cache:
            from .read_metrics_cache import Cache
            cache=Cache(args.automatic_read_metrics_cache)
        versions=None
        if args.automatic_read_metrics_registry_versions:
            from .read_metrics_registry_versions import Versions
            versions=Versions(args.automatic_read_metrics_registry_versions)
        archive_read_metrics=Registry(args.verified_archive_read_metrics_registry,
                                      args.verified_archive_read_metrics_sha256,archive,cache,versions)
    images=json.loads(Path(args.images).read_text())
    px_images=None
    if args.px_identity_inventory:
        inventory=json.loads(Path(args.px_identity_inventory).read_text())
        px_images={tool:item["local_id"]
                   for tool,item in inventory["images"].items()}
    exact_likelihood_cache=None
    if args.exact_likelihood_cache:
        from .exact_likelihood import Cache as ExactLikelihoodCache
        exact_likelihood_cache=ExactLikelihoodCache(args.exact_likelihood_cache)
    kmer_support_cache=None
    if args.kmer_support_cache:
        from .kmer_support import Cache as KmerSupportCache
        kmer_support_cache=KmerSupportCache(args.kmer_support_cache, readonly=True)
    abundance_likelihood_cache=None
    if args.abundance_likelihood_cache:
        from .abundance_likelihood import Cache as AbundanceLikelihoodCache
        abundance_likelihood_cache=AbundanceLikelihoodCache(args.abundance_likelihood_cache)
    continuity_support_cache=None
    if args.continuity_support_cache:
        from .continuity_support import Cache as ContinuitySupportCache
        continuity_support_cache=ContinuitySupportCache(args.continuity_support_cache, readonly=True)
    paired_consistency_cache=None
    if args.paired_consistency_cache:
        from .paired_consistency import Cache as PairedConsistencyCache
        paired_consistency_cache=PairedConsistencyCache(args.paired_consistency_cache, readonly=True)
    paired_consistency_v3_cache=None
    if args.paired_consistency_v3_cache:
        from .paired_consistency import Cache as PairedConsistencyV3Cache
        paired_consistency_v3_cache=PairedConsistencyV3Cache(args.paired_consistency_v3_cache, readonly=True, revision="v3")
    update(args.site,args.synthetic,args.real,args.real_data,args.runner,
           args.attestation,images,args.physical_witness,args.physical_attestation,
           migrate=args.migrate,include_workload=args.with_activity,
           cohort_order=tuple(args.cohort_order.split(",")),
           resources=args.resources,real_retries=args.real_retries,
           synthetic_data=args.synthetic_data,
           synthetic_runner=args.synthetic_runner,px_images=px_images,
           remap_root=args.remap_root,remap_registry=args.remap_registry,coverage=coverage,uncovered=uncovered,
           archive_read_metrics=archive_read_metrics,exact_likelihood_cache=exact_likelihood_cache,
           kmer_support_cache=kmer_support_cache,
           abundance_likelihood_cache=abundance_likelihood_cache,
           continuity_support_cache=continuity_support_cache,
           paired_consistency_cache=paired_consistency_cache,
           paired_consistency_v3_cache=paired_consistency_v3_cache)


if __name__=="__main__":
    main()
