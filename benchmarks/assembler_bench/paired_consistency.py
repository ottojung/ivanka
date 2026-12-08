"""Additive joint paired-read consistency evidence, separate from v1.

A per-stage binding survives a genuine uncovered-stage completion but not a
change of input, final consensus, sampling or execution receipt.  No value is
inferred from a different stage, and the frozen v1 proof is never rewritten.
"""
import hashlib
import json
import re
from dataclasses import asdict
from pathlib import Path

from benchmarks import read_metrics_paired_consistency as evaluator
from benchmarks import read_metrics_paired_index as indexed
from benchmarks.read_metrics_oracle import Config

from . import read_metrics_archive_publication as archive
from . import read_metrics_cache as cache
from . import read_metrics_policy as old_policy
from . import read_metrics_publication as px

KEY = "paired_consistency_evidence"
STAGES = ("covered", "uncovered")
METRICS = frozenset(stage + "_" + metric for stage in STAGES for metric in evaluator.VALUES)
SCHEMA = "ivanka.final-consensus-paired-consistency-proof.v1"
INDEX_SCHEMA = "ivanka.final-consensus-paired-consistency-indexed-proof.v1"
POLICY = evaluator.POLICY
SCIENCE = {**old_policy.SCIENCE,
           "benchmarks.read_metrics_paired_consistency":
           "1f92e79ea35a32d05e7698d67adbb189b32080576fdda54b02bbf8b7bb23a2e2"}
INDEX_SCIENCE = {**SCIENCE, "benchmarks.read_metrics_paired_index":
                 "f71d0e269e733aef81a4a4130e2b1d811c556e7f873c65155b00d3d31132dba9"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(obj):
    return cache.digest(obj)


def verify_implementation():
    from benchmarks import read_metrics_oracle, snv_q15_fastq, uncovered_consensus
    modules = (evaluator, indexed, read_metrics_oracle, snv_q15_fastq, uncovered_consensus)
    actual = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
              for m in modules}
    require(actual == INDEX_SCIENCE, "paired support science differs from versioned policy")


def stage_binding(base, stage):
    """Bind a validated v1 proof's exact input, stage and common sample."""
    require(stage in STAGES and base["config"] == asdict(Config()),
            "unknown paired support stage or original sample policy")
    record = base["stages"][stage]
    require(record["status"] == "measured", "paired support source unavailable")
    sampling = base["sampling"]
    require(set(sampling) == {"method", "sampled_pairs", "original_pair_count"}
            and sampling["method"] == "bottom-k"
            and type(sampling["original_pair_count"]) is int
            and sampling["original_pair_count"] >= 0
            and type(sampling["sampled_pairs"]) is int
            and sampling["sampled_pairs"] == min(Config().max_pairs,
                                                 sampling["original_pair_count"])
            and record["counts"]["pairs"] == sampling["sampled_pairs"],
            "paired support sampling differs")
    return {"policy": POLICY, "source": base["source"], "stage": stage,
            "source_sha256": record["source_sha256"], "provenance": record["provenance"],
            "config": base["config"], "sampling": sampling}


def validate(proof, base, stage):
    binding = stage_binding(base, stage)
    require(set(proof) == {"schema", "policy", "binding_sha256", "implementation",
                           "pairs", "status", "counts", "values"}
            and proof["schema"] in (SCHEMA, INDEX_SCHEMA) and proof["policy"] == POLICY
            and proof["binding_sha256"] == digest(binding)
            and proof["implementation"] == (SCIENCE if proof["schema"] == SCHEMA
                                            else INDEX_SCIENCE)
            and type(proof["pairs"]) is int
            and proof["pairs"] == binding["sampling"]["sampled_pairs"],
            "paired support proof differs from source or policy")
    counts, values = proof["counts"], proof["values"]
    require(isinstance(counts, dict) and isinstance(values, dict),
            "invalid paired support proof payload")
    # The evaluator owns every count identity, value formula and missingness
    # rule; validating a proof through it cannot drift from the calculation.
    evaluator.validate({"schema": evaluator.SCHEMA, "policy": evaluator.POLICY,
                        "qualification_claim": False, "config": binding["config"],
                        "status": proof["status"], "counts": counts,
                        "values": values})
    require(counts["pairs"] == proof["pairs"],
            "paired support proof denominator differs")
    return values


def make_proof(base, stage, result, *, indexed_calculation=False):
    evaluator.validate(result)
    require(result["config"] == asdict(Config()) and result["policy"] == POLICY
            and result["qualification_claim"] is False,
            "unexpected paired calculation")
    require(type(indexed_calculation) is bool, "invalid paired calculation identity")
    proof = {"schema": INDEX_SCHEMA if indexed_calculation else SCHEMA, "policy": POLICY,
             "binding_sha256": digest(stage_binding(base, stage)),
             "implementation": INDEX_SCIENCE if indexed_calculation else SCIENCE, "pairs": result["counts"]["pairs"],
             "status": result["status"], "counts": result["counts"],
             "values": result["values"]}
    validate(proof, base, stage)
    return proof


def base_proof(row, tool):
    archived = row.get(archive.KEY, {}).get(tool)
    indexed = row.get("measurement_evidence", {}).get(tool, {}).get(px.KEY)
    require(archived is None or indexed is None,
            "conflicting paired support source proofs")
    return archived or indexed


def row_identity(run, row, tool, base):
    from .exact_likelihood import row_identity as exact_identity
    exact_identity(run, row, tool, base)


class Cache:
    """Append-only stage-addressed private proofs; no mutable latest pointer."""
    def __init__(self, root, *, readonly=False):
        self.readonly = readonly
        self.root = cache.private_directory(root, create=not readonly)

    def path(self, binding):
        require(isinstance(binding, str) and re.fullmatch(r"[a-f0-9]{64}", binding),
                "invalid paired support binding")
        return self.root / (binding + ".json")

    def get(self, base, stage):
        binding = digest(stage_binding(base, stage))
        path = self.path(binding)
        if not path.exists() and not path.is_symlink():
            return None
        import os
        import stat
        info = path.lstat()
        require(path.resolve() == path and stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid() and not info.st_mode & 0o077,
                "unsafe paired support cache file")
        doc = json.loads(path.read_bytes())
        require(set(doc) == {"proof", "proof_sha256"}
                and digest(doc["proof"]) == doc["proof_sha256"],
                "paired support cache digest differs")
        validate(doc["proof"], base, stage)
        return doc["proof"]

    def put(self, base, stage, proof):
        require(not self.readonly, "read-only support cache")
        import os
        import tempfile
        validate(proof, base, stage)
        target = self.path(proof["binding_sha256"])
        fd, name = tempfile.mkstemp(prefix=".paired-", dir=self.root)
        pending = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(cache.encode({"proof": proof,
                                           "proof_sha256": digest(proof)}) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(pending, target)
            except FileExistsError:
                require(self.get(base, stage) == proof,
                        "immutable paired support proof differs")
                return False
            dfd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            return True
        finally:
            pending.unlink(missing_ok=True)


def validate_report(report):
    """Reject unbound values and unequal canonical/combined stage evidence."""
    canonical, combined = {}, {}
    for run in report["runs"]:
        for row in run["samples"]:
            proofs = row.get(KEY, {})
            require(isinstance(proofs, dict) and set(proofs) <= set(run["tools"]),
                    "unknown paired support tool")
            for tool in run["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                stages = proofs.get(tool, {})
                require(isinstance(stages, dict) and set(stages) <= set(STAGES),
                        "unknown paired support stage")
                expected = {}
                if stages:
                    base = base_proof(row, tool)
                    require(base is not None, "paired support has no v1 source proof")
                    row_identity(run, row, tool, base)
                    for stage, proof in stages.items():
                        for metric, value in validate(proof, base, stage).items():
                            if value is not None:
                                expected[stage + "_" + metric] = value
                    source = base["source"]
                    token = (source["cohort"], source["alias"], tool)
                    target = combined if run["cohort"] == "combined" else canonical
                    require(token not in target, "duplicate paired support observation")
                    target[token] = stages
                require({k: v for k, v in diag.items() if k in METRICS} == expected,
                        "paired support values differ from proof")
    if any(run["cohort"] == "combined" for run in report["runs"]):
        require(canonical == combined,
                "combined paired support differs from source cohort")


def apply(report, store):
    """Project independently measured cache entries without replacing old evidence."""
    validate_report(report)
    from .exact_likelihood import PublicationReadback
    plans = []
    readback = PublicationReadback(store, stage_binding, validate)
    for run in report["runs"]:
        for row in run["samples"]:
            for tool in run["tools"]:
                base = base_proof(row, tool)
                old = row.get(KEY, {}).get(tool, {})
                if base is None:
                    require(not old, "paired support source proof disappeared")
                    continue
                row_identity(run, row, tool, base)
                found = {}
                for stage in STAGES:
                    if base["stages"][stage]["status"] != "measured":
                        continue
                    proof = readback.get(base, stage)
                    if proof is not None:
                        found[stage] = proof
                require(all(found.get(stage) == proof for stage, proof in old.items()),
                        "existing paired support proof changed or disappeared")
                if found:
                    diag = row.get("diagnostics", {}).get(tool, {})
                    for key in diag.keys() & METRICS:
                        stage, metric = key.split("_", 1)
                        require(stage in old and metric in evaluator.VALUES
                                and old[stage]["values"].get(metric) == diag[key],
                                "unbound prior paired support value")
                    updated = {**diag, **{stage + "_" + metric: value
                                         for stage, proof in found.items()
                                         for metric, value in proof["values"].items()
                                         if value is not None}}
                    plans.append((row, tool, found, updated))
    # Validate the entire proposed projection before mutating caller-owned rows.
    from copy import deepcopy
    candidate = deepcopy(report)
    by_id = {id(row): copied for run, clone in zip(report["runs"], candidate["runs"], strict=True)
             for row, copied in zip(run["samples"], clone["samples"], strict=True)}
    for row, tool, found, updated in plans:
        target = by_id[id(row)]
        target.setdefault(KEY, {})[tool] = found
        target.setdefault("diagnostics", {})[tool] = updated
    validate_report(candidate)
    for row, tool, found, updated in plans:
        row.setdefault(KEY, {})[tool] = found
        row.setdefault("diagnostics", {})[tool] = updated
    return len(plans)
