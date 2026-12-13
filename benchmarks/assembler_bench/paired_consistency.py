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
from benchmarks import read_metrics_paired_consistency_v3 as evaluator_v3
from benchmarks import read_metrics_paired_index as indexed
from benchmarks import read_metrics_paired_index_v3 as indexed_v3
from benchmarks.read_metrics_oracle import Config

from . import read_metrics_archive_publication as archive
from . import read_metrics_cache as cache
from . import read_metrics_policy as old_policy
from . import read_metrics_publication as px

KEY = "paired_consistency_evidence"
V3_KEY = "paired_consistency_v3_evidence"
STAGES = ("covered", "uncovered")
METRICS = frozenset(stage + "_" + metric for stage in STAGES for metric in evaluator.VALUES)
METRICS_V3 = frozenset(
    stage + "_v3_" + metric for stage in STAGES for metric in evaluator_v3.VALUES
) | frozenset(stage + "_v3_placement_representations" for stage in STAGES)
SCHEMA = "ivanka.final-consensus-paired-consistency-proof.v1"
INDEX_SCHEMA = "ivanka.final-consensus-paired-consistency-indexed-proof.v1"
POLICY = evaluator.POLICY
SCIENCE = {**old_policy.SCIENCE,
           "benchmarks.read_metrics_paired_consistency":
           "1f92e79ea35a32d05e7698d67adbb189b32080576fdda54b02bbf8b7bb23a2e2"}
INDEX_SCIENCE = {**SCIENCE, "benchmarks.read_metrics_paired_index":
                 "f71d0e269e733aef81a4a4130e2b1d811c556e7f873c65155b00d3d31132dba9"}
# Additive version 3 family. The version 2 schemas and science maps above are
# retained byte-identical: retained proofs keep validating at their historical
# identity, and version 2 evidence never claims a version 3 implementation.
# Version 3 pins its evaluator and the modules it reuses; the indexed variant
# additionally pins both the frozen version 2 index it builds on and the
# version 3 physical-placement index.
V3_SCHEMA = "ivanka.final-consensus-paired-consistency-v3-proof.v1"
V3_INDEX_SCHEMA = "ivanka.final-consensus-paired-consistency-v3-indexed-proof.v1"
V3_SCIENCE = {**SCIENCE,
              "benchmarks.read_metrics_paired_consistency_v3":
              "8dadf1ef52a39372a9036b989ee931714b130afaa6d097105532711029762230"}
V3_INDEX_SCIENCE = {**V3_SCIENCE,
                    "benchmarks.read_metrics_paired_index":
                    INDEX_SCIENCE["benchmarks.read_metrics_paired_index"],
                    "benchmarks.read_metrics_paired_index_v3":
                    "7716241f0f497b28cdfcd97a896cab285ea7f3fce05179559bbde6ebe02f82b8"}


REVISIONS = ("v2", "v3")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def require_revision(revision):
    """Return one explicit paired-consistency revision name."""
    require(revision in REVISIONS, "unknown paired support revision")
    return revision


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


def verify_v3_implementation():
    """Require every module of the version 3 family at its recorded digest."""
    from benchmarks import read_metrics_oracle, snv_q15_fastq, uncovered_consensus
    modules = (evaluator, evaluator_v3, indexed, indexed_v3,
               read_metrics_oracle, snv_q15_fastq, uncovered_consensus)
    actual = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
              for m in modules}
    require(actual == V3_INDEX_SCIENCE,
            "paired v3 support science differs from versioned policy")


def v3_stage_binding(base, stage):
    """Bind a validated source proof to the version 3 policy identity.

    The input, stage and common-sample checks are the retained version 2
    binding; only the declared policy differs, because a version 3 proof
    describes the version 3 physical-placement arithmetic on the same sample.
    """
    return {**stage_binding(base, stage), "policy": evaluator_v3.POLICY}


def validate_v3(proof, base, stage):
    """Validate one version 3 proof against its source binding and payload."""
    binding = v3_stage_binding(base, stage)
    require(set(proof) == {"schema", "policy", "binding_sha256", "implementation",
                           "pairs", "status", "counts", "values"}
            and proof["schema"] in (V3_SCHEMA, V3_INDEX_SCHEMA)
            and proof["policy"] == evaluator_v3.POLICY
            and proof["binding_sha256"] == digest(binding)
            and proof["implementation"] == (
                V3_SCIENCE if proof["schema"] == V3_SCHEMA else V3_INDEX_SCIENCE)
            and type(proof["pairs"]) is int
            and proof["pairs"] == binding["sampling"]["sampled_pairs"],
            "paired v3 support proof differs from source or policy")
    counts, values = proof["counts"], proof["values"]
    require(isinstance(counts, dict) and isinstance(values, dict),
            "invalid paired v3 support proof payload")
    # The version 3 evaluator owns every count identity, value formula and
    # missingness rule, including the physical-placement representation bound.
    evaluator_v3.validate({"schema": evaluator_v3.SCHEMA,
                           "policy": evaluator_v3.POLICY,
                           "qualification_claim": False,
                           "config": binding["config"],
                           "status": proof["status"], "counts": counts,
                           "values": values})
    require(counts["pairs"] == proof["pairs"],
            "paired v3 support proof denominator differs")
    return values


def make_v3_proof(base, stage, result, *, indexed_calculation=False):
    """Build and validate a version 3 proof from an exact v3 calculation."""
    evaluator_v3.validate(result)
    require(result["config"] == asdict(Config())
            and result["policy"] == evaluator_v3.POLICY
            and result["qualification_claim"] is False,
            "unexpected paired v3 calculation")
    require(type(indexed_calculation) is bool,
            "invalid paired calculation identity")
    proof = {
        "schema": V3_INDEX_SCHEMA if indexed_calculation else V3_SCHEMA,
        "policy": evaluator_v3.POLICY,
        "binding_sha256": digest(v3_stage_binding(base, stage)),
        "implementation": (V3_INDEX_SCIENCE if indexed_calculation
                           else V3_SCIENCE),
        "pairs": result["counts"]["pairs"], "status": result["status"],
        "counts": result["counts"], "values": result["values"],
    }
    validate_v3(proof, base, stage)
    return proof


def revision_binding(revision, base, stage):
    """Policy binding for one explicit revision; version 2 stays the default."""
    require_revision(revision)
    return (v3_stage_binding(base, stage) if revision == "v3"
            else stage_binding(base, stage))


def revision_validate(revision, proof, base, stage):
    """Validate one proof under its explicit revision, never relabelled."""
    require_revision(revision)
    return (validate_v3(proof, base, stage) if revision == "v3"
            else validate(proof, base, stage))


def revision_make_proof(revision, base, stage, result, *, indexed_calculation=False):
    """Build a proof of one explicit revision from its own arithmetic."""
    require_revision(revision)
    if revision == "v3":
        return make_v3_proof(base, stage, result,
                             indexed_calculation=indexed_calculation)
    return make_proof(base, stage, result, indexed_calculation=indexed_calculation)


def revision_verify(revision):
    """Require the implementation digests of one explicit revision."""
    require_revision(revision)
    return (verify_v3_implementation() if revision == "v3"
            else verify_implementation())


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
    """Append-only stage-addressed private proofs; no mutable latest pointer.

    ``revision`` selects the proof family explicitly and defaults to the
    retained version 2. The cache address is the policy binding digest, so
    both revisions can share one root without either returning the other's
    proof; a proof of the other revision is refused rather than relabelled.
    """
    def __init__(self, root, *, readonly=False, revision="v2"):
        self.readonly = readonly
        self.revision = require_revision(revision)
        self.root = cache.private_directory(root, create=not readonly)

    def path(self, binding):
        require(isinstance(binding, str) and re.fullmatch(r"[a-f0-9]{64}", binding),
                "invalid paired support binding")
        return self.root / (binding + ".json")

    def get(self, base, stage):
        binding = digest(revision_binding(self.revision, base, stage))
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
        revision_validate(self.revision, doc["proof"], base, stage)
        return doc["proof"]

    def put(self, base, stage, proof):
        require(not self.readonly, "read-only support cache")
        import os
        import tempfile
        revision_validate(self.revision, proof, base, stage)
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


def v3_stages(base, store):
    """Cached version 3 proofs for one source as a stage-policy record slot.

    Returns ``{stage: proof}`` for measured stages with a cached version 3
    proof. A stage without one is absent, so the snapshot maps it to None and
    never to a zero. The store must be an explicit version 3 cache: version 2
    proofs never enter a version 3 slot.
    """
    require(isinstance(store, Cache) and store.revision == "v3",
            "version 3 proof readback needs a version 3 cache")
    record = {}
    for stage in STAGES:
        if base["stages"][stage]["status"] != "measured":
            continue
        proof = store.get(base, stage)
        if proof is not None:
            record[stage] = proof
    return record


def require_v3_refines_v2(stage, v2_proof, v3_proof):
    """Require version 3 to be the documented refinement of version 2.

    Version 3 only collapses mirrored representations of one physical
    placement, so for one stage the two proofs must keep the pair and
    distinct-molecule denominators, the placed-pair and mate-concordant
    classes and the joint/mate fractions, with version 3 unique placements
    no smaller and ambiguous placements no larger than version 2. Any other
    relation means the slots do not describe the same assembly.
    """
    old_counts, new_counts = v2_proof["counts"], v3_proof["counts"]
    require(old_counts["pairs"] == new_counts["pairs"]
            and old_counts["distinct_molecules"]
            == new_counts["distinct_molecules"]
            and old_counts["placed_pairs"] == new_counts["placed_pairs"]
            and old_counts["mate_concordant_pairs"]
            == new_counts["mate_concordant_pairs"]
            and new_counts["unique_pairs"] >= old_counts["unique_pairs"]
            and new_counts["ambiguous_pairs"]
            <= old_counts["ambiguous_pairs"],
            f"paired-consistency v3 does not refine v2 for stage {stage}")
    for key in ("joint_placement_fraction", "mate_concordant_fraction"):
        require(v2_proof["values"][key] == v3_proof["values"][key],
                f"paired-consistency v3 does not refine v2 for stage {stage}")


def _diag_updates(found, revision):
    """Diagnostic fields one revision's proofs contribute to a row."""
    updates = {}
    for stage, proof in found.items():
        prefix = stage + ("_v3_" if revision == "v3" else "_")
        for metric, value in proof["values"].items():
            if value is not None:
                updates[prefix + metric] = value
        if revision == "v3":
            updates[prefix + "placement_representations"] = (
                proof["counts"]["placement_representations"])
    return updates


def validate_report(report):
    """Reject unbound values and unequal canonical/combined stage evidence.

    Both revisions are validated in their own evidence slots: version 2
    under ``KEY`` with bare diagnostic keys, version 3 under ``V3_KEY``
    with ``v3_``-namespaced diagnostic keys. When both slots carry a stage
    they must describe the same assembly, with version 3 refining version 2
    exactly as the stage-policy readback requires.
    """
    slots = (("v2", KEY, validate, METRICS),
             ("v3", V3_KEY, validate_v3, METRICS_V3))
    observed = {revision: ({}, {}) for revision, _, _, _ in slots}
    for run in report["runs"]:
        for row in run["samples"]:
            for tool in run["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                expected = {}
                by_revision = {}
                base = None
                for revision, key, validator, _ in slots:
                    proofs = row.get(key, {})
                    require(isinstance(proofs, dict)
                            and set(proofs) <= set(run["tools"]),
                            f"unknown paired support {revision} tool")
                    stages = proofs.get(tool, {})
                    require(isinstance(stages, dict)
                            and set(stages) <= set(STAGES),
                            f"unknown paired support {revision} stage")
                    by_revision[revision] = stages
                    if stages:
                        if base is None:
                            base = base_proof(row, tool)
                            require(base is not None,
                                    "paired support has no v1 source proof")
                            row_identity(run, row, tool, base)
                        for stage, proof in stages.items():
                            validator(proof, base, stage)
                        expected.update(_diag_updates(stages, revision))
                        source = base["source"]
                        token = (source["cohort"], source["alias"], tool)
                        canonical, combined = observed[revision]
                        target = (combined if run["cohort"] == "combined"
                                  else canonical)
                        require(token not in target,
                                f"duplicate paired support {revision} observation")
                        target[token] = stages
                for stage, v3_proof in by_revision["v3"].items():
                    if stage in by_revision["v2"]:
                        require_v3_refines_v2(
                            stage, by_revision["v2"][stage], v3_proof)
                require({k: v for k, v in diag.items()
                         if k in METRICS or k in METRICS_V3} == expected,
                        "paired support values differ from proof")
    if any(run["cohort"] == "combined" for run in report["runs"]):
        for revision, (canonical, combined) in observed.items():
            require(canonical == combined,
                    f"combined paired support {revision} differs from source cohort")


def validate_runs_streaming(runs):
    """Streaming equivalent of :func:`validate_report` over spooled runs.

    Cross-run retention is one canonical digest per observation instead of
    the stage proofs; combined rows copy canonical rows, so digest equality
    is the same check as object equality here.
    """
    slots = (("v2", KEY, validate, METRICS),
             ("v3", V3_KEY, validate_v3, METRICS_V3))
    observed = {revision: ({}, {}) for revision, _, _, _ in slots}
    has_combined = False
    for meta, samples in runs:
        if meta["cohort"] == "combined":
            has_combined = True
        for row in samples():
            for tool in meta["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                expected = {}
                by_revision = {}
                base = None
                for revision, key, validator, _ in slots:
                    proofs = row.get(key, {})
                    require(isinstance(proofs, dict)
                            and set(proofs) <= set(meta["tools"]),
                            f"unknown paired support {revision} tool")
                    stages = proofs.get(tool, {})
                    require(isinstance(stages, dict)
                            and set(stages) <= set(STAGES),
                            f"unknown paired support {revision} stage")
                    by_revision[revision] = stages
                    if stages:
                        if base is None:
                            base = base_proof(row, tool)
                            require(base is not None,
                                    "paired support has no v1 source proof")
                            row_identity(meta, row, tool, base)
                        for stage, proof in stages.items():
                            validator(proof, base, stage)
                        expected.update(_diag_updates(stages, revision))
                        source = base["source"]
                        token = (source["cohort"], source["alias"], tool)
                        canonical, combined = observed[revision]
                        target = (combined if meta["cohort"] == "combined"
                                  else canonical)
                        require(token not in target,
                                f"duplicate paired support {revision} observation")
                        target[token] = digest(stages)
                for stage, v3_proof in by_revision["v3"].items():
                    if stage in by_revision["v2"]:
                        require_v3_refines_v2(
                            stage, by_revision["v2"][stage], v3_proof)
                require({k: v for k, v in diag.items()
                         if k in METRICS or k in METRICS_V3} == expected,
                        "paired support values differ from proof")
    if has_combined:
        for revision, (canonical, combined) in observed.items():
            require(canonical == combined,
                    f"combined paired support {revision} differs from source cohort")


def apply(report, store):
    """Project independently measured cache entries without replacing old evidence.

    The cache's explicit revision selects the projection: a version 2 cache
    (the default) projects version 2 proofs under ``KEY`` exactly as before;
    a version 3 cache projects version 3 proofs under ``V3_KEY`` with
    ``v3_``-namespaced diagnostics and never rewrites version 2 evidence.
    """
    declared = getattr(store, "revision", "v2")
    # A real Cache always declares a validated revision; duck-typed stores
    # without one keep the historical version 2 projection.
    revision = (require_revision(declared) if isinstance(declared, str)
                else "v2")
    validate_report(report)
    from .exact_likelihood import PublicationReadback
    if revision == "v3":
        binding_for, validator, slot, metrics = (
            v3_stage_binding, validate_v3, V3_KEY, METRICS_V3)
        values = evaluator_v3.VALUES
    else:
        binding_for, validator, slot, metrics = (
            stage_binding, validate, KEY, METRICS)
        values = evaluator.VALUES
    plans = []
    readback = PublicationReadback(store, binding_for, validator)
    for run in report["runs"]:
        for row in run["samples"]:
            for tool in run["tools"]:
                base = base_proof(row, tool)
                old = row.get(slot, {}).get(tool, {})
                label = "paired support v3" if revision == "v3" else "paired support"
                if base is None:
                    require(not old, f"{label} source proof disappeared")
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
                        f"existing {label} proof changed or disappeared")
                if found:
                    diag = row.get("diagnostics", {}).get(tool, {})
                    for key in diag.keys() & metrics:
                        stage = key.split("_", 1)[0]
                        metric = key[len(stage) + (4 if revision == "v3" else 1):]
                        bound = (stage in old and metric in values
                                 and old[stage]["values"].get(metric) == diag[key])
                        if not bound and revision == "v3" and stage in old:
                            bound = (metric == "placement_representations"
                                     and old[stage]["counts"].get(metric)
                                     == diag[key])
                        require(bound, f"unbound prior {label} value")
                    updated = {**diag, **_diag_updates(found, revision)}
                    plans.append((row, tool, found, updated))
    from .publication_projection import apply_plans
    return apply_plans(report, slot, plans, validate_report)
