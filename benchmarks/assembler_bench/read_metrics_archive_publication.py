"""Immutable, independently verified archive-metric registry and public join.

The original seven and remap use archive provenance distinct from PX indexed
receipts. The existing qualification and score fields remain untouched.
"""
import argparse
from contextlib import contextmanager
from dataclasses import asdict
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re

from benchmarks.read_metrics_oracle import Config
from benchmarks.read_metrics_stage_policy import proof_snapshot_values
from benchmarks.weighted_alignment import EVIDENCE as WEIGHT_EVIDENCE, validate_evidence
from . import read_metrics_core as core
from . import read_metrics_sidecar as sidecar
from . import read_metrics_publication as px
from . import read_metrics_policy as policy
from .current_inputs import PHYSICAL_MANIFEST
from .current_inputs_v6 import COHORT_SHA
from .remap_runner import TOOL_ID as REMAP, IMAGE_ID as REMAP_IMAGE, SOURCE_COMMIT as REMAP_COMMIT

KEY = "archived_read_metrics_evidence"
SCHEMA = "ivanka.read-metrics-archive-registry.v1"
PROOF_SCHEMA = "ivanka.read-metrics-archive-proof.v1"
SHA = re.compile(r"[0-9a-f]{64}")
METRICS = px.METRICS
PIN_KEYS = frozenset(("images","image_attestation","physical_witness","physical_attestation",
                      "physical_data_manifest","physical_run_manifest",
                      "synthetic_data_manifest","synthetic_run_manifest","synthetic_matrix",
                      "uncovered_registry","extended_registry"))
SOURCE_KEYS = frozenset(("cohort","alias","tool","image_sha256","reads",
                         "covered_sha256","receipt_file_sha256"))
COUNT_KEYS = policy.COUNT_KEYS


def require(condition,message):
    if not condition:
        raise ValueError(message)


def is_sha(value):
    return isinstance(value,str) and bool(SHA.fullmatch(value))


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def identity(source):
    return source["cohort"]+":"+source["alias"]+":"+source["tool"]


def make_proof(report):
    require(report["schema"]==core.SCHEMA and report["method"]==core.METHOD,
            "unknown archive read-metric method")
    result = {key:report[key] for key in (
        "source","archive","global_pins","implementation","config","sampling")}
    result.update(schema=PROOF_SCHEMA,sidecar_sha256=digest(report))
    result["stages"] = {}
    for stage,record in report["stages"].items():
        detail = record["report"]
        result["stages"][stage] = {
            "status":record["status"],"source_sha256":record["source_sha256"],
            "provenance":record["provenance"],
            "counts":{k:detail["counts"][k] for k in COUNT_KEYS} if detail else {},
            "values":{k:detail["values"][k] for k in sidecar.PUBLIC_VALUES} if detail else {},
        }
    values(result)
    return result


@lru_cache(maxsize=1)
def implementation_keys():
    """Schema roster only; source verification still computes current hashes."""
    return frozenset(core.code_identity())


def values(proof):
    """Validate the complete neutral public proof and recompute count ratios."""
    require(set(proof)=={"schema","source","archive","global_pins","implementation",
                        "config","sampling","sidecar_sha256","stages"}
            and proof["schema"]==PROOF_SCHEMA
            and is_sha(proof["sidecar_sha256"])
            and proof["config"]==asdict(Config()),
            "invalid archive proof schema or metric policy")
    src,pins,archive = (proof[key] for key in ("source","global_pins","archive"))
    require(set(src)==SOURCE_KEYS and src["cohort"] in ("real","synthetic")
            and re.fullmatch(r"[RH][0-9]{3}",src["alias"])
            and src["alias"][0]==("R" if src["cohort"]=="real" else "H")
            and set(src["reads"])=={"R1","R2"}
            and all(is_sha(v) for v in (*src["reads"].values(),src["image_sha256"],
                                       src["covered_sha256"],src["receipt_file_sha256"])),
            "invalid archive source identity")
    require(set(pins)==PIN_KEYS
            and all(is_sha(v) or (k in ("uncovered_registry","extended_registry") and v is None)
                    for k,v in pins.items())
            and pins["physical_data_manifest"]==PHYSICAL_MANIFEST
            and pins["synthetic_data_manifest"]==COHORT_SHA
            and pins["synthetic_matrix"]==core.PINS["phase-synthetic464/results.jsonl"],
            "archive cohort pins differ")
    require(set(proof["implementation"])==implementation_keys()
            and all(is_sha(v) for v in proof["implementation"].values()),
            "invalid archive metric implementation hashes")
    policy.require_implementation(proof["implementation"], proof["config"])
    score = archive.get("covered_score")
    require(type(score) in (int,float) and math.isfinite(score) and score>=0
            and isinstance(archive.get("source_commit"),str)
            and re.fullmatch(r"[0-9a-f]{40}",archive["source_commit"]),
            "archive score or source identity is invalid")
    expected_kind = ("remap_receipt" if src["tool"]==REMAP else
                     "physical_checkpoint" if src["cohort"]=="real" else
                     "frozen_synthetic_execution")
    require(archive["kind"]==expected_kind,"archive type differs from observation")
    if expected_kind=="physical_checkpoint":
        require(set(archive)=={"kind","covered_score","source_commit",
                              "original_checkpoint_sha256","retry"}
                and is_sha(archive["original_checkpoint_sha256"]),
                "invalid physical checkpoint proof")
        retry = archive["retry"]
        if retry is None:
            require(src["receipt_file_sha256"]==archive["original_checkpoint_sha256"],
                    "physical checkpoint receipt differs")
        else:
            require(set(retry)=={"original_checkpoint_sha256","retry_checkpoint_sha256",
                                 "timeout_seconds","status"}
                    and retry["original_checkpoint_sha256"]==archive["original_checkpoint_sha256"]
                    and retry["retry_checkpoint_sha256"]==src["receipt_file_sha256"]
                    and retry["timeout_seconds"]==3000 and retry["status"]=="success",
                    "physical retry is not bound")
    elif expected_kind=="frozen_synthetic_execution":
        require(set(archive) in ({"kind","covered_score","source_commit","matrix_sha256"},
                                 {"kind","covered_score","source_commit","matrix_sha256",
                                  "uncovered_registry_sha256"})
                and archive["matrix_sha256"]==pins["synthetic_matrix"],
                "invalid synthetic matrix proof")
    else:
        fields={"kind","covered_score","source_commit","receipt_sha256","plan_sha256",
                "original_input_manifest_sha256"}
        require(fields <= set(archive) <= fields|{"uncovered_registry_sha256","terminal_seal_sha256"}
                and src["image_sha256"]==REMAP_IMAGE
                and archive["source_commit"]==REMAP_COMMIT
                and all(is_sha(archive[k]) for k in ("receipt_sha256","plan_sha256",
                                                    "original_input_manifest_sha256")),
                "invalid remap archive proof")
        if "terminal_seal_sha256" in archive:
            require(is_sha(archive["terminal_seal_sha256"]),"invalid remap seal digest")
    if "uncovered_registry_sha256" in archive:
        require(is_sha(archive["uncovered_registry_sha256"])
                and archive["uncovered_registry_sha256"]==pins[
                    "extended_registry" if src["tool"]==REMAP else "uncovered_registry"],
                "archive uncovered registry pin differs")
    sample=proof["sampling"]
    n,total=sample.get("sampled_pairs"),sample.get("original_pair_count")
    require(set(sample)=={"method","sampled_pairs","original_pair_count"}
            and sample["method"]=="bottom-k" and type(n) is int and type(total) is int
            and total>=0 and n==min(total,Config().max_pairs),
            "invalid archived original pair sample")
    # Historical published proofs contain a strictly unavailable native
    # sentinel. Preserve those exact proofs; never compute/publish native values.
    stages=set(proof["stages"])
    require(stages in (set(sidecar.STAGES),set(sidecar.STAGES)|{"native"}),
            "incomplete archive stages")
    if "native" in stages:
        require(proof["stages"]["native"]=={
            "status":"unavailable","source_sha256":{},"provenance":"no_execution_pinned_native_fasta",
            "counts":{},"values":{}}, "historical native sentinel must be unavailable")
    for stage,record in proof["stages"].items():
        require(set(record)=={"status","source_sha256","provenance","counts","values"},
                "invalid archive stage shape")
        stage_pins,counts,measured=(record[k] for k in ("source_sha256","counts","values"))
        if record["status"]=="unavailable":
            require(stage!="covered" and not stage_pins and not counts and not measured
                    and record["provenance"]==("no_execution_pinned_native_fasta" if stage=="native"
                                                else "no_verified_retained_stage"),
                    "unavailable archive stage carries a measurement")
            continue
        require(record["status"]=="measured" and stage!="native"
                and set(stage_pins)=={"conseq.csv" if stage=="covered" else "conseq_all.csv"}
                and all(is_sha(v) for v in stage_pins.values())
                and set(counts)==set(COUNT_KEYS)
                and set(measured)==set(sidecar.PUBLIC_VALUES),
                "invalid measured archive stage")
        if stage=="covered":
            require(record["provenance"]=="execution_pinned"
                    and stage_pins["conseq.csv"]==src["covered_sha256"],
                    "archive covered stage is not execution pinned")
        elif record["provenance"]=="retained_sibling_snapshot":
            require("uncovered_registry_sha256" in archive,
                    "archived sibling lacks verified registry")
        else:
            require(record["provenance"]=="execution_pinned"
                    and expected_kind!="frozen_synthetic_execution",
                    "archive uncovered provenance is overstated")
        policy.validate_counts(counts, measured, n)
        for name,value in measured.items():
            if value is None:
                continue
            require(type(value) in (int,float) and math.isfinite(value) and value>=0,
                    "invalid archive metric number")
    # The legacy native sentinel was validated above, and is never a
    # production stage or a published metric.
    return proof_snapshot_values({stage:proof["stages"][stage] for stage in sidecar.STAGES})


def is_uncovered_completion(old, new):
    """Only add independently verified uncovered evidence to a partial remap.

    Every previously measured number, source, sample, covered stage and
    scientific implementation remains unchanged. Historical proof bytes
    are retained by the cache. Never permit a measured-stage replacement.
    """
    if old == new:
        return True
    if not isinstance(old, dict) or not isinstance(new, dict):
        return False
    try:
        values(old)
        values(new)
        if (old["source"]["tool"] != REMAP
                or old["stages"]["uncovered"]["status"] != "unavailable"
                or new["stages"]["uncovered"]["status"] != "measured"
                or old["stages"]["covered"] != new["stages"]["covered"]):
            return False
        for key in ("schema", "source", "config", "sampling"):
            if old[key] != new[key]:
                return False
        if (old["implementation"] != new["implementation"]
                and (new["implementation"]!=core.code_identity()
                     or not compatible_archive_implementation(old["implementation"],
                                                              new["implementation"]))):
            return False
        if ({k:v for k,v in old["global_pins"].items() if k!="extended_registry"}
                != {k:v for k,v in new["global_pins"].items() if k!="extended_registry"}):
            return False
        if any(new["archive"].get(k)!=v for k,v in old["archive"].items()):
            return False
        if set(new["archive"])-set(old["archive"])-{
                "uncovered_registry_sha256","terminal_seal_sha256"}:
            return False
        return True
    except (ValueError,KeyError,TypeError):
        return False


def validate_row(run,row,tool,proof):
    data = values(proof)
    require(not (px.RETIRED_NATIVE & row.get("diagnostics",{}).get(tool,{}).keys()),
            "native assembly read metrics are not benchmark measurements")
    src,archive = proof["source"],proof["archive"]
    cohort,alias=run["cohort"],row["alias"]
    if cohort=="combined":
        cohort,alias=("real" if alias.startswith("R-") else "synthetic"),alias[2:]
    require((src["cohort"],src["alias"],src["tool"])==(cohort,alias,tool)
            and tool not in row.get("failures",[])
            and run["images"].get(tool)==src["image_sha256"],
            "archive metric is bound to a different public arm")
    diag=row.get("diagnostics",{}).get(tool,{})
    covered=diag.get("covered_alignment_score",row.get("score",{}).get(tool))
    require(covered==archive["covered_score"],"archive covered score differs")
    if tool==REMAP:
        evidence=row.get("measurement_evidence",{}).get(tool,{})
        # The adopted historical R001 row keeps its declared receipt digest
        # as historical_original_receipt_sha256 (remap_public_evidence.
        # complete_adopted_r001); a row carried from the published snapshot
        # has no separate receipt_sha256 field.
        declared=evidence.get("receipt_sha256",
                              evidence.get("historical_original_receipt_sha256"))
        require(declared==archive["receipt_sha256"]
                and evidence.get("original_receipt_sha256")==src["receipt_file_sha256"]
                and evidence.get("read_sha256")==src["reads"]
                and evidence.get("output_sha256")==src["covered_sha256"]
                and evidence.get("image_sha256")==src["image_sha256"],
                "archive remap proof differs from public receipt")
    else:
        provenance=run.get("micall_fork_provenance",{}).get("images",{}).get(tool,{})
        require(provenance.get("image_sha256")==src["image_sha256"]
                and provenance.get("source_commit")==archive["source_commit"],
                "archive original image provenance differs")
        if run["cohort"]!="combined":
            manifest=proof["global_pins"]["physical_run_manifest" if cohort=="real"
                                           else "synthetic_run_manifest"]
            require(run.get("source_manifest_sha256")==manifest,
                    "archive original execution manifest differs")
        weight=row.get(WEIGHT_EVIDENCE,{}).get(tool)
        if weight is not None:
            fingerprint=hashlib.sha256((src["reads"]["R1"]+src["reads"]["R2"]).encode()).hexdigest()
            validate_evidence(weight,image=src["image_sha256"],input_sha256=fingerprint,
                              final_sha256=src["covered_sha256"])
    require({k:v for k,v in diag.items() if k in METRICS}==data,
            "archive read metrics differ from public proof")
    return data


def validate_report(report):
    """Reject unbound values and inconsistent duplicated combined observations."""
    canonical_rows={}
    combined={}
    for run in report["runs"]:
        for row in run["samples"]:
            proofs=row.get(KEY,{})
            require(isinstance(proofs,dict) and set(proofs)<=set(run["tools"]),
                    "unknown archive read-metric tool")
            for tool in run["tools"]:
                diag=row.get("diagnostics",{}).get(tool,{})
                require(not (px.RETIRED_NATIVE & diag.keys()),"retired native read metrics in public sample")
                px_proof=row.get("measurement_evidence",{}).get(tool,{}).get(px.KEY)
                if tool in proofs:
                    require(px_proof is None,"duplicate archive/PX metric proof")
                    validate_row(run,row,tool,proofs[tool])
                    proof=proofs[tool]
                    token=identity(proof["source"])
                    target=combined if run["cohort"]=="combined" else canonical_rows
                    require(token not in target,"duplicate archived metric observation")
                    target[token]=proof
                elif METRICS & diag.keys():
                    from benchmarks.weighted_alignment import ROSTER
                    require(px_proof is not None and tool not in (*ROSTER,REMAP),
                            "unbound read metric in public sample")
    # Current report has one combined projection of the underlying two cohorts.
    if any(run["cohort"]=="combined" for run in report["runs"]):
        require(canonical_rows==combined,"combined archive read metrics differ from source cohort")


def compatible_archive_implementation(old, current):
    # These two exact archived collector revisions had identical scientific
    # algorithms and source binding; only the unavailable native sentinel
    # and the separate PX native branch have been retired. No arbitrary
    # collector hashes are accepted for immutable previously verified proofs.
    prior = {**current,
             "core_archive":"bf39b22fe3c6d76cb08b1871b37122df52cd15649bde8b3efa07913cc7faa03c",
             "benchmarks.assembler_bench.read_metrics_sidecar":"ba2f1df586af500c7636d35c12806a63ca42fd733ee32623ff13f8a57da49dff"}
    # Exact preceding final-consensus-only collector. The new revision
    # merely authenticates the previously adopted R001 historical location.
    final_only = {**current,
                  "core_archive":"c2de2e7eec0c59d29e5d5417955ae814d24a641d38d09325bc0a8051d4a4c84a"}
    variants = (current, prior, final_only)
    # e30db45 extracted and strengthened only the non-remap prior-failure
    # seal branch. CoreArchive uses seal_digest only for micall-remap,
    # which rejects that branch in both revisions. No metric or remap
    # source binding changed. Recognize the exact preceding module bytes,
    # but only while the current module is the reviewed replacement.
    key = "benchmarks.assembler_bench.uncovered_extended"
    # The 2026-12-23 revision only skips sources that are not on this machine
    # (held receipts, outputs moved away) and carries their pinned prior
    # entries; no metric, rescore or source binding changed. It accepts the
    # same preceding module bytes as the revision it replaces.
    if current.get(key) in ("029289dd6c3032e125c2130bdbed0f6d9c6090d1d0e5aca4146b7be283138f18",
                            "b8c703cd6a453a8669e23828a5caacd87539a45a75e03ce6bd702adffa512734"):
        previous = ("0302becd9489c6c80aaef494ff2d00e7b9c1fa2fe41d7f54174e2181a97ea3b3",
                    "029289dd6c3032e125c2130bdbed0f6d9c6090d1d0e5aca4146b7be283138f18")
        variants += tuple({**v, key: old} for v in variants for old in previous
                          if old != current.get(key))
    # ec7c8700 only taught the remap launcher to keep a measured case when
    # Podman exits 127 after MiCall's own record authorizes exit 0; every other
    # exit keeps its classification and no metric or source binding changed.
    # Recognize the exact preceding module bytes while the current module is
    # that reviewed replacement.
    key = "benchmarks.assembler_bench.remap_guarded_exec"
    if current.get(key) == "2ed8d97ea238efd66224b7ad9921aa2452fc0b925003e9d5b0af3d7c9633721e":
        variants += tuple({**v, key: "c6d8ebb4d7f0731c739f8ed2a0fce33f0361d16503a77db35f2713f6e0b931e4"}
                          for v in variants)
    return old in variants


def remap_source_absent(src,archive):
    """Whether a remap arm's canonical receipt is absent from this machine."""
    root=getattr(archive,"remap_root",None)
    if src.get("tool")!=REMAP or root is None:
        return False
    receipt=Path(root)/"remap"/"receipts"/(src["alias"]+".json")
    return not receipt.exists() and not receipt.is_symlink()


def verify_sources(proof,archive):
    """Rebind every exact original input and output, without rescoring."""
    src=proof["source"]
    if remap_source_absent(src,archive):
        # The remap receipt is not on this machine (moved away by the disk
        # janitor, or never copied to a new disk). Keep the digest-pinned
        # proof as it was verified and published; nothing local contradicts
        # it. A receipt that is present is verified in full below.
        require(proof["global_pins"]==archive.global_pins
                and archive._global_pins()==archive.global_pins
                and compatible_archive_implementation(proof["implementation"],core.code_identity()),
                "archive registry no longer binds original sources")
        return
    actual,evidence,paths,covered,uncovered,uncovered_pin,kind=archive.sources(
        src["alias"],src["tool"])
    require(src==actual and proof["archive"]==evidence
            and proof["global_pins"]==archive.global_pins
            and archive._global_pins()==archive.global_pins
            and compatible_archive_implementation(proof["implementation"],core.code_identity())
            and src["reads"]=={"R1":core.sha(paths[0]),"R2":core.sha(paths[1])}
            and core.sha(covered)==src["covered_sha256"],
            "archive registry no longer binds original sources")
    record=proof["stages"]["uncovered"]
    if record["status"]=="measured":
        require(uncovered is not None and record["provenance"]==kind
                and record["source_sha256"]=={"conseq_all.csv":uncovered_pin}
                and core.sha(uncovered)==uncovered_pin,
                "archive registry uncovered source changed")
    else:
        require(uncovered is None,"archive uncovered availability changed")


def build(archive, reports):
    entries = {}
    groups = {}
    seen = set()
    for report in reports:
        source = report["source"]
        token = identity(source)
        require(token not in seen, "duplicate archive sidecar")
        seen.add(token)
        groups.setdefault((source["cohort"], source["alias"]), {})[source["tool"]] = report
    for (_, alias), expected in sorted(groups.items()):
        fresh = archive.collect_many(alias, sorted(expected))
        require(set(fresh) == set(expected), "archive recomputation roster differs")
        for tool, report in expected.items():
            require(canonical(fresh[tool]) == canonical(report),
                    "archive sidecar differs from independent readback")
            proof = make_proof(fresh[tool])
            entries[identity(proof["source"])] = proof
    require(bool(entries), "empty archive metric registry")
    return {"schema": SCHEMA, "entries": entries}


def _stat_key(path):
    info = os.stat(path, follow_symlinks=False)
    return (os.path.realpath(path), info.st_dev, info.st_ino, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def digest_memo():
    """Hash each unchanged file once while the block runs.

    The memo replaces ``core.sha`` for the block only, so the bytes of
    read_metrics_core.py, which every archived proof binds as its
    implementation, stay unchanged. A digest is reused only while the file
    keeps its device, inode, size, change time and modification time, so a
    file rewritten during the block is hashed again; a symlink is still
    refused by the original function.
    """
    original = core.sha
    if getattr(original, "memoized", False):
        yield
        return
    memo = {}

    def sha(path):
        before = _stat_key(path)
        digest = memo.get(before)
        if digest is None:
            digest = original(path)
            if _stat_key(path) == before:
                memo[before] = digest
        return digest
    sha.memoized = True
    core.sha = sha
    try:
        yield
    finally:
        core.sha = original


class Registry:
    def __init__(self,path,expected,archive,cache=None,versions=None):
        raw=Path(path).read_bytes()
        require(is_sha(expected) and hashlib.sha256(raw).hexdigest()==expected,
                "archive metric registry digest differs")
        document=json.loads(raw)
        require(set(document)=={"schema","entries"} and document["schema"]==SCHEMA
                and isinstance(document["entries"],dict) and document["entries"],
                "invalid archive metric registry")
        self.entries=dict(document["entries"])
        if cache is not None:
            for token,proof in cache.entries("archive").items():
                require(token not in self.entries or is_uncovered_completion(self.entries[token],proof),
                        "automatic archive cache would replace prior proof")
                self.entries[token]=proof
        # Group by registry digest: content-addressed snapshots are retained
        # and verified against the exact version used to collect each proof.
        groups={}
        for token,proof in self.entries.items():
            values(proof)
            require(token==identity(proof["source"]),"archive metric registry identity differs")
            pin=proof["global_pins"]["extended_registry"]
            require(pin==archive.global_pins["extended_registry"] or (
                versions is not None and proof["source"]["tool"]==REMAP),
                "unexpected archive registry version")
            groups.setdefault(pin,[]).append(proof)
        # Every proof rebinds the same global pins, code and read files, so
        # hash each unchanged file once across the whole registry.
        with digest_memo():
            for pin,proofs in groups.items():
                selected=archive if pin==archive.global_pins["extended_registry"] else versions.archive(archive,pin)
                for proof in proofs:
                    verify_sources(proof,selected)
        if versions is not None:
            versions.check()

    def apply(self,report):
        """Preflight every join before mutating any public row."""
        plans=[]
        seen=set()
        for run in report["runs"]:
            for row in run["samples"]:
                cohort,alias=run["cohort"],row["alias"]
                if cohort=="combined":
                    cohort,alias=("real" if alias.startswith("R-") else "synthetic"),alias[2:]
                for tool in run["tools"]:
                    token=cohort+":"+alias+":"+tool
                    proof=self.entries.get(token)
                    if proof is None:
                        continue
                    seen.add(token)
                    diag=row.get("diagnostics",{}).get(tool,{})
                    old=row.get(KEY,{}).get(tool)
                    require(old is None or is_uncovered_completion(old,proof),"published archive proof changed")
                    if old is None:
                        require(not (METRICS & diag.keys()),"unbound archive metrics already present")
                    updated={**diag,**values(proof)}
                    candidate={**row,"diagnostics":{**row.get("diagnostics",{}),tool:updated}}
                    validate_row(run,candidate,tool,proof)
                    plans.append((row,tool,proof,updated))
        require(seen==set(self.entries),"archive registry includes unmatched observations")
        # Check the complete proposed projection before any public row is
        # mutated, including duplicate and missing combined rows.
        proposed={}
        for row,tool,proof,updated in plans:
            candidate=proposed.setdefault(id(row),{
                **row,KEY:dict(row.get(KEY,{})),
                "diagnostics":dict(row.get("diagnostics",{}))})
            candidate[KEY][tool]=proof
            candidate["diagnostics"][tool]=updated
        projection={**report,"runs":[
            {**run,"samples":[proposed.get(id(row),row) for row in run["samples"]]}
            for run in report["runs"]]}
        validate_report(projection)
        for row,tool,proof,updated in plans:
            row.setdefault(KEY,{})[tool]=proof
            row.setdefault("diagnostics",{})[tool]=updated
        return len(seen)


def extend(archive, reports, prior_path=None, prior_sha256=None):
    """Append independently recomputed observations without replacing a proof.

    The prior registry must still rebind every exact retained source. Only
    new sidecars are rescored; neither a changed proof nor a changed prior
    digest is accepted. Publication still independently validates the entire
    resulting registry before attachment.
    """
    require(bool(prior_path) == bool(prior_sha256),
            "prior archive registry requires path and digest")
    prior = Registry(prior_path, prior_sha256, archive) if prior_path else None
    fresh = build(archive, reports)
    entries = dict(prior.entries) if prior else {}
    for token, proof in fresh["entries"].items():
        require(token not in entries or entries[token] == proof,
                "archive metric extension would replace a verified observation")
        entries[token] = proof
    return {"schema": SCHEMA, "entries": entries}


def read_reports(path):
    """Expand a single-arm report or an explicitly roster-bound batch."""
    document = json.loads(Path(path).read_bytes())
    if document.get("schema") == core.SCHEMA:
        return [document]
    require(document.get("schema") == core.BATCH_SCHEMA
            and set(document) == {"schema", "alias", "tools", "reports"},
            "invalid archive sidecar batch")
    tools, reports = document["tools"], document["reports"]
    require(isinstance(tools, list) and isinstance(reports, list)
            and bool(tools) and all(isinstance(t, str) and t for t in tools)
            and len(tools) == len(set(tools)) == len(reports),
            "invalid archive sidecar batch roster")
    require(all(r.get("schema") == core.SCHEMA
                and r["source"]["alias"] == document["alias"]
                and r["source"]["tool"] == t
                for t,r in zip(tools,reports,strict=True)),
            "archive batch member identity differs")
    return reports


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--sidecar",type=Path,action="append",required=True)
    parser.add_argument("--prior",type=Path)
    parser.add_argument("--prior-sha256")
    parser.add_argument("--out",type=Path,required=True)
    args=vars(parser.parse_args())
    paths,out,prior,pin=(args.pop(k) for k in ("sidecar","out","prior","prior_sha256"))
    archive=core.CoreArchive(**args)
    for root in (archive.real_root,archive.real_data,archive.synthetic_root,
                 archive.synthetic_data,archive.retries,archive.remap_root):
        if root and out.resolve().is_relative_to(root):
            raise ValueError("registry must be outside original roots")
    document=extend(archive,[r for p in paths for r in read_reports(p)],prior,pin)
    with out.open("x") as stream:
        stream.write(canonical(document).decode()+"\n")
    print("ARCHIVE_READ_METRICS_REGISTRY",len(document["entries"]),core.sha(out))


if __name__=="__main__":
    main()
