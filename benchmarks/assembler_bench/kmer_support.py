"""Additive molecule-deduplicated k-mer support evidence, separate from v1.

A per-stage binding survives a genuine uncovered-stage completion but not a
change of input, final consensus, sampling or execution receipt.  No value is
inferred from a different stage, and the frozen v1 proof is never rewritten.
"""
import hashlib
import json
import re
from dataclasses import asdict
from pathlib import Path

from benchmarks import read_metrics_kmer_support as evaluator
from benchmarks.read_metrics_oracle import Config

from . import read_metrics_archive_publication as archive
from . import read_metrics_cache as cache
from . import read_metrics_policy as old_policy
from . import read_metrics_publication as px

KEY = "kmer_support_evidence"
STAGES = ("covered", "uncovered")
METRICS = frozenset(stage + "_" + metric for stage in STAGES for metric in evaluator.VALUES)
SCHEMA = "ivanka.final-consensus-kmer-support-proof.v1"
POLICY = evaluator.POLICY
HISTORICAL_POLICY = evaluator.V2_POLICY
SCIENCE = {**old_policy.SCIENCE,
           "benchmarks.read_metrics_kmer_support":
           "c08e76daafc88027baa226894a2bb7995885d6d31da16cf86504bd2b860fc0bf"}
HISTORICAL_SCIENCE = {**old_policy.SCIENCE,
                      "benchmarks.read_metrics_kmer_support":
                      "9194badccad6a5893a73528495420b1a02ad94e39fbab12c7e9caad9f2cabe34"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(obj):
    return cache.digest(obj)


def verify_implementation():
    from benchmarks import read_metrics_oracle, snv_q15_fastq, uncovered_consensus
    modules = (evaluator, read_metrics_oracle, snv_q15_fastq, uncovered_consensus)
    actual = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
              for m in modules}
    require(actual == SCIENCE, "k-mer support science differs from versioned policy")


def stage_binding(base, stage):
    """Bind a validated v1 proof's exact input, stage and common sample."""
    require(stage in STAGES and base["config"] == asdict(Config()),
            "unknown k-mer support stage or original sample policy")
    record = base["stages"][stage]
    require(record["status"] == "measured", "k-mer support source unavailable")
    sampling = base["sampling"]
    require(set(sampling) == {"method", "sampled_pairs", "original_pair_count"}
            and sampling["method"] == "bottom-k"
            and type(sampling["original_pair_count"]) is int
            and sampling["original_pair_count"] >= 0
            and type(sampling["sampled_pairs"]) is int
            and sampling["sampled_pairs"] == min(Config().max_pairs,
                                                 sampling["original_pair_count"])
            and record["counts"]["pairs"] == sampling["sampled_pairs"],
            "k-mer support sampling differs")
    return {"policy": POLICY, "source": base["source"], "stage": stage,
            "source_sha256": record["source_sha256"], "provenance": record["provenance"],
            "config": base["config"], "sampling": sampling}


def validate(proof, base, stage):
    binding = stage_binding(base, stage)
    require(set(proof) == {"schema", "policy", "binding_sha256", "implementation",
                           "pairs", "status", "counts", "values"}
            and proof["schema"] == SCHEMA
            and proof["policy"] in (POLICY, HISTORICAL_POLICY)
            and type(proof["pairs"]) is int
            and proof["pairs"] == binding["sampling"]["sampled_pairs"],
            "k-mer support proof differs from source or policy")
    counts = proof["counts"]
    require(isinstance(counts, dict) and isinstance(proof["values"], dict),
            "invalid k-mer support proof payload")
    is_v3 = "assembly_contigs" in counts
    if is_v3:
        require(proof["policy"] == POLICY and proof["implementation"] == SCIENCE,
                "k-mer support v3 proof needs current policy and science")
        expected_binding = binding
    else:
        require(proof["policy"] == HISTORICAL_POLICY
                and proof["implementation"] == HISTORICAL_SCIENCE,
                "k-mer support v2 proof needs retained policy and science")
        expected_binding = {**binding, "policy": HISTORICAL_POLICY}
    require(proof["binding_sha256"] == digest(expected_binding),
            "k-mer support proof differs from source or policy")
    # The evaluator owns every count identity, fraction formula and missingness
    # rule; validating a proof through it cannot drift from the calculation.
    # Retained v2 proofs validate under the v2 schema with all-absent strata
    # when pairs exist but no read word is usable; v3 proofs validate under
    # the current schema with unavailable strata there.
    evaluator_schema = evaluator.SCHEMA if is_v3 else evaluator.V2_SCHEMA
    evaluator_policy = evaluator.POLICY if is_v3 else evaluator.V2_POLICY
    evaluator.validate({"schema": evaluator_schema, "policy": evaluator_policy,
                        "qualification_claim": False, "config": binding["config"],
                        "status": proof["status"], "counts": counts,
                        "values": proof["values"]})
    require(counts["pairs"] == proof["pairs"],
            "k-mer support proof denominator differs")
    return proof["values"]


def make_proof(base, stage, result):
    evaluator.validate(result)
    require(result["config"] == asdict(Config()) and result["policy"] == POLICY
            and result["qualification_claim"] is False, "unexpected k-mer calculation")
    proof = {"schema": SCHEMA, "policy": POLICY,
             "binding_sha256": digest(stage_binding(base, stage)),
             "implementation": SCIENCE, "pairs": result["counts"]["pairs"],
             "status": result["status"], "counts": result["counts"],
             "values": result["values"]}
    validate(proof, base, stage)
    return proof


def base_proof(row, tool):
    archived = row.get(archive.KEY, {}).get(tool)
    indexed = row.get("measurement_evidence", {}).get(tool, {}).get(px.KEY)
    require(archived is None or indexed is None, "conflicting k-mer support source proofs")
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
                "invalid k-mer support binding")
        return self.root / (binding + ".json")

    def get(self, base, stage):
        binding = stage_binding(base, stage)
        # Existing v2 observations remain authoritative for their exact
        # source stage. A v3 calculation must not replace published v2
        # evidence merely because its policy has a new cache address.
        historical = digest({**binding, "policy": HISTORICAL_POLICY})
        prior = self._read(base, stage, historical)
        return prior if prior is not None else self._read(base, stage, digest(binding))

    def _read(self, base, stage, binding):
        path = self.path(binding)
        if not path.exists() and not path.is_symlink():
            return None
        import os
        import stat
        info = path.lstat()
        require(path.resolve() == path and stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid() and not info.st_mode & 0o077,
                "unsafe k-mer support cache file")
        doc = json.loads(path.read_bytes())
        require(set(doc) == {"proof", "proof_sha256"}
                and digest(doc["proof"]) == doc["proof_sha256"],
                "k-mer support cache digest differs")
        require(doc["proof"]["binding_sha256"] == binding,
                "k-mer support cache address differs")
        validate(doc["proof"], base, stage)
        return doc["proof"]

    def put(self, base, stage, proof):
        require(not self.readonly, "read-only support cache")
        import os
        import tempfile
        validate(proof, base, stage)
        target = self.path(proof["binding_sha256"])
        fd, name = tempfile.mkstemp(prefix=".kmer-", dir=self.root)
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
                require(self._read(base, stage, proof["binding_sha256"]) == proof,
                        "immutable k-mer support proof differs")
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
                    "unknown k-mer support tool")
            for tool in run["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                stages = proofs.get(tool, {})
                require(isinstance(stages, dict) and set(stages) <= set(STAGES),
                        "unknown k-mer support stage")
                expected = {}
                if stages:
                    base = base_proof(row, tool)
                    require(base is not None, "k-mer support has no v1 source proof")
                    row_identity(run, row, tool, base)
                    for stage, proof in stages.items():
                        for metric, value in validate(proof, base, stage).items():
                            if value is not None:
                                expected[stage + "_" + metric] = value
                    source = base["source"]
                    token = (source["cohort"], source["alias"], tool)
                    target = combined if run["cohort"] == "combined" else canonical
                    require(token not in target, "duplicate k-mer support observation")
                    target[token] = stages
                require({k: v for k, v in diag.items() if k in METRICS} == expected,
                        "k-mer support values differ from proof")
    if any(run["cohort"] == "combined" for run in report["runs"]):
        require(canonical == combined, "combined k-mer support differs from source cohort")


def validate_runs_streaming(runs):
    """Streaming equivalent of :func:`validate_report` over spooled runs.

    Cross-run retention is one canonical digest per observation instead of
    the stage proofs; combined rows copy canonical rows, so digest equality
    is the same check as object equality here.
    """
    canonical, combined = {}, {}
    has_combined = False
    for meta, samples in runs:
        if meta["cohort"] == "combined":
            has_combined = True
        for row in samples():
            proofs = row.get(KEY, {})
            require(isinstance(proofs, dict) and set(proofs) <= set(meta["tools"]),
                    "unknown k-mer support tool")
            for tool in meta["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                stages = proofs.get(tool, {})
                require(isinstance(stages, dict) and set(stages) <= set(STAGES),
                        "unknown k-mer support stage")
                expected = {}
                if stages:
                    base = base_proof(row, tool)
                    require(base is not None, "k-mer support has no v1 source proof")
                    row_identity(meta, row, tool, base)
                    for stage, proof in stages.items():
                        for metric, value in validate(proof, base, stage).items():
                            if value is not None:
                                expected[stage + "_" + metric] = value
                    source = base["source"]
                    token = (source["cohort"], source["alias"], tool)
                    target = combined if meta["cohort"] == "combined" else canonical
                    require(token not in target, "duplicate k-mer support observation")
                    target[token] = digest(stages)
                require({k: v for k, v in diag.items() if k in METRICS} == expected,
                        "k-mer support values differ from proof")
    if has_combined:
        require(canonical == combined, "combined k-mer support differs from source cohort")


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
                    require(not old, "k-mer support source proof disappeared")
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
                        "existing k-mer support proof changed or disappeared")
                if found:
                    diag = row.get("diagnostics", {}).get(tool, {})
                    for key in diag.keys() & METRICS:
                        stage, metric = key.split("_", 1)
                        require(stage in old and metric in evaluator.VALUES
                                and old[stage]["values"].get(metric) == diag[key],
                                "unbound prior k-mer support value")
                    updated = {**diag, **{stage + "_" + metric: value
                                         for stage, proof in found.items()
                                         for metric, value in proof["values"].items()
                                         if value is not None}}
                    plans.append((row, tool, found, updated))
    from .publication_projection import apply_plans
    return apply_plans(report, KEY, plans, validate_report)
