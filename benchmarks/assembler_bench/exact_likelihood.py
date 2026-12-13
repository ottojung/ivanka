"""Additive exact fixed-prior likelihood evidence, separate from v1 metrics.

A per-stage binding survives a genuine uncovered-stage completion but not a
change of input, final consensus, sampling, or execution receipt. No approximate
fallback; a measured value always uses the full finite placement marginal.
"""
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import re

from benchmarks import read_metrics_exact_factorized as evaluator
from benchmarks.read_metrics_oracle import Config
from . import read_metrics_archive_publication as archive
from . import read_metrics_publication as px
from . import read_metrics_policy as old_policy
from . import read_metrics_cache as cache

KEY = "exact_likelihood_evidence"
METRIC = "exact_mean_pair_nll"
STAGES = ("covered", "uncovered")
METRICS = frozenset(stage+"_"+METRIC for stage in STAGES)
SCHEMA = "ivanka.exact-final-consensus-likelihood-proof.v1"
POLICY = "exact-fixed-prior-pair-marginal-v1"
CELL_BUDGET = 20_000_000_000
RETRY_CELL_BUDGET = 80_000_000_000
RETRY_SCHEMA = "ivanka.exact-final-consensus-likelihood-budget-retry.v1"
SCIENCE = {**old_policy.SCIENCE,
           "benchmarks.read_metrics_exact_factorized":
           "3bf26356d3dabe58f2b91b52f952bccc79c52dfaac066e494e3ee137aa7e54d3"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(obj):
    return cache.digest(obj)


def verify_implementation():
    from benchmarks import read_metrics_oracle, snv_q15_fastq, uncovered_consensus
    modules = (evaluator, read_metrics_oracle, snv_q15_fastq, uncovered_consensus)
    actual = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() for m in modules}
    require(actual == SCIENCE, "exact likelihood science differs from versioned policy")


def stage_binding(base, stage):
    """Bind a validated v1 proof's exact input, stage, and common sample."""
    require(stage in STAGES and base["config"] == asdict(Config()),
            "unknown exact likelihood stage or original sample policy")
    record = base["stages"][stage]
    require(record["status"] == "measured", "exact likelihood source unavailable")
    sampling = base["sampling"]
    require(set(sampling) == {"method", "sampled_pairs", "original_pair_count"}
            and sampling["method"] == "bottom-k"
            and type(sampling["original_pair_count"]) is int
            and sampling["original_pair_count"] >= 0
            and type(sampling["sampled_pairs"]) is int
            and sampling["sampled_pairs"] == min(Config().max_pairs,sampling["original_pair_count"])
            and record["counts"]["pairs"] == sampling["sampled_pairs"],
            "exact likelihood sampling differs")
    # Receipt and stage digests are the scientific source, not the v1
    # collector revision or the unrelated other stage.
    return {"policy": POLICY, "source": base["source"], "stage": stage,
            "source_sha256": record["source_sha256"], "provenance": record["provenance"],
            "config": base["config"], "sampling": sampling}


PROOF_KEYS = frozenset({"schema","policy","binding_sha256","implementation",
                        "cell_budget","charged_cells","pairs","status","value"})


def is_budget_retry(prior, current):
    """Only a one-time larger allowance on the *same* scientific binding.

    Full validation against the original source still occurs at the normal
    publication boundary. No old measurement or refusal is discarded.
    """
    return (isinstance(prior,dict) and isinstance(current,dict)
            and set(prior)==PROOF_KEYS and prior.get("schema")==SCHEMA
            and prior.get("status")=="budget_exceeded" and prior.get("value") is None
            and prior.get("cell_budget")==CELL_BUDGET
            and type(prior.get("charged_cells")) is int and prior["charged_cells"]>CELL_BUDGET
            and set(current)==PROOF_KEYS|{"prior_refusal"}
            and current.get("schema")==RETRY_SCHEMA
            and current.get("prior_refusal")==prior
            and current.get("cell_budget")==RETRY_CELL_BUDGET
            and current.get("status") in ("measured","budget_exceeded")
            and all(current.get(k)==prior.get(k)
                    for k in ("policy","binding_sha256","implementation","pairs"))
            and type(current.get("charged_cells")) is int
            and current["charged_cells"]>=prior["charged_cells"])


def validate(proof, base, stage):
    binding = stage_binding(base, stage)
    require(isinstance(proof,dict),"invalid exact likelihood proof")
    retry = proof.get("schema")==RETRY_SCHEMA
    budget = RETRY_CELL_BUDGET if retry else CELL_BUDGET
    if retry:
        prior=proof.get("prior_refusal")
        require(is_budget_retry(prior,proof),"invalid exact likelihood budget retry history")
        validate(prior,base,stage)
    require(set(proof) == (PROOF_KEYS|{"prior_refusal"} if retry else PROOF_KEYS)
            and proof["schema"] == (RETRY_SCHEMA if retry else SCHEMA)
            and proof["policy"] == POLICY
            and proof["binding_sha256"] == digest(binding)
            and proof["implementation"] == SCIENCE
            and type(proof["cell_budget"]) is int and proof["cell_budget"] == budget
            and type(proof["charged_cells"]) is int and proof["charged_cells"] >= 0
            and type(proof["pairs"]) is int and proof["pairs"] == binding["sampling"]["sampled_pairs"],
            "exact likelihood proof differs from source or policy")
    status, value, n = proof["status"], proof["value"], proof["pairs"]
    if status == "measured":
        require(n > 0 and proof["charged_cells"] <= budget
                and type(value) in (float,int) and math.isfinite(value) and value >= 0,
                "invalid exact likelihood measurement")
        approx = base["stages"][stage]["values"]["seeded_mean_pair_nll_upper_bound"]
        require(approx is None or value <= approx + 1e-8,
                "exact NLL exceeds existing seeded upper bound")
    elif status == "budget_exceeded":
        require(n > 0 and value is None and proof["charged_cells"] > budget,
                "invalid exact likelihood budget refusal")
    else:
        require(not retry and status == "no_reads" and n == 0 and value is None
                and proof["charged_cells"] == 0, "invalid exact likelihood missingness")
    return value


def make_proof(base, stage, result, *, prior_refusal=None):
    budget=RETRY_CELL_BUDGET if prior_refusal is not None else CELL_BUDGET
    require(result["schema"] == evaluator.SCHEMA and result["config"] == asdict(Config())
            and result["cell_budget"] == budget and result["seeded_status"] == "not_requested"
            and result["qualification_claim"] is False, "unexpected exact calculation")
    proof = {"schema": RETRY_SCHEMA if prior_refusal is not None else SCHEMA,
             "policy": POLICY, "binding_sha256": digest(stage_binding(base,stage)),
             "implementation": SCIENCE, "cell_budget": budget,
             "charged_cells": result["charged_cells"], "pairs": result["pairs"],
             "status": result["exact_status"], "value": result["exact_mean_pair_nll"]}
    if prior_refusal is not None:
        proof["prior_refusal"]=prior_refusal
    validate(proof,base,stage)
    return proof


def base_proof(row, tool):
    archived = row.get(archive.KEY,{}).get(tool)
    indexed = row.get("measurement_evidence",{}).get(tool,{}).get(px.KEY)
    require(archived is None or indexed is None, "conflicting likelihood source proofs")
    return archived or indexed


def row_identity(run,row,tool,base):
    cohort,alias = run["cohort"],row["alias"]
    if cohort == "combined":
        require(alias.startswith(("R-R","S-H")), "unknown combined likelihood alias")
        cohort,alias = ("real" if alias.startswith("R-") else "synthetic"),alias[2:]
    source = base["source"]
    require((cohort,alias,tool) == (source["cohort"],source["alias"],source["tool"])
            and tool not in row.get("failures",[]),
            "exact likelihood proof belongs to a different public arm")
    if tool in row.get(archive.KEY,{}):
        require(run["images"].get(tool) == source["image_sha256"],
                "exact likelihood archive image differs")
    else:
        arm = row.get("measurement_evidence",{}).get(tool,{})
        require(arm.get("image_sha256") == source["image_sha256"]
                and arm.get("input_sha256") == source["reads"]
                and arm.get("output_sha256") == source["covered_sha256"],
                "exact likelihood PX arm identity differs")


class _ControllerLock:
    """Process-local capability valid only inside the owning lock context."""
    def __init__(self, root, fd):
        import os
        self.root = Path(root).absolute()
        self.fd = fd
        self.pid = os.getpid()
        self.active = True


def require_controller_lock(root, token):
    import os
    require(isinstance(token, _ControllerLock) and token.active
            and token.pid == os.getpid() and token.root == Path(root).absolute(),
            "exact controller lock is not held by this context")
    info = os.fstat(token.fd)
    path_info = (token.root/"scheduler"/"worker.lock").lstat()
    require((info.st_dev, info.st_ino)==(path_info.st_dev,path_info.st_ino),
            "exact controller lock identity changed")


@contextmanager
def controller_lock(root):
    """One exact-backfill controller per durable cache, including its pool."""
    import fcntl
    import os
    import stat
    directory=cache.private_directory(Path(root)/"scheduler")
    fd=os.open(directory/"worker.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid()
                and not info.st_mode&0o077,"unsafe exact backfill lock")
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        token = _ControllerLock(root, fd)
        try:
            yield token
        finally:
            token.active = False
    finally:
        os.close(fd)


class Cache:
    """Append-only stage-addressed private proofs; no mutable latest pointer."""
    def __init__(self, root, *, readonly=False):
        self.readonly=readonly
        self.root = cache.private_directory(root,create=not readonly)
        self.upgrades = cache.private_directory(self.root/"budget-upgrades",
                                                create=not readonly,optional=readonly)

    def path(self, binding, *, retry=False):
        require(isinstance(binding,str) and re.fullmatch(r"[a-f0-9]{64}",binding),
                "invalid exact likelihood binding")
        return (self.upgrades if retry else self.root)/(binding+".json")

    def _read(self, path, base, stage):
        if not path.exists() and not path.is_symlink():
            return None
        import os
        import stat
        info = path.lstat()
        require(path.resolve() == path and stat.S_ISREG(info.st_mode)
                and info.st_uid == os.getuid() and not info.st_mode & 0o077,
                "unsafe exact likelihood cache file")
        doc = json.loads(path.read_bytes())
        require(set(doc) == {"proof","proof_sha256"} and digest(doc["proof"]) == doc["proof_sha256"],
                "exact likelihood cache digest differs")
        validate(doc["proof"],base,stage)
        return doc["proof"]

    def get(self, base, stage):
        binding=digest(stage_binding(base,stage))
        original=self._read(self.path(binding),base,stage)
        upgraded=self._read(self.path(binding,retry=True),base,stage)
        require(original is None or original["schema"]==SCHEMA,
                "exact likelihood cache original is not a primary proof")
        if upgraded is not None:
            require(is_budget_retry(original,upgraded),
                    "exact likelihood retry has no matching original refusal")
            return upgraded
        return original

    def put(self, base, stage, proof):
        require(not self.readonly,"read-only exact likelihood cache")
        import os
        import tempfile
        validate(proof,base,stage)
        original=self.get(base,stage)
        if original==proof:
            return False
        retry=proof["schema"]==RETRY_SCHEMA
        require((retry and is_budget_retry(original,proof))
                or (not retry and original is None),
                "immutable exact likelihood proof differs")
        target = self.path(proof["binding_sha256"],retry=retry)
        fd,name = tempfile.mkstemp(prefix=".exact-",dir=target.parent)
        pending = Path(name)
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(cache.encode({"proof":proof,"proof_sha256":digest(proof)})+b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(pending,target)
            except FileExistsError:
                require(self.get(base,stage) == proof,"immutable exact likelihood proof differs")
                return False
            dfd = os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            return True
        finally:
            pending.unlink(missing_ok=True)


def validate_report(report):
    """Reject unbound values and unequal canonical/combined stage evidence."""
    canonical,combined = {},{}
    for run in report["runs"]:
        for row in run["samples"]:
            proofs = row.get(KEY,{})
            require(isinstance(proofs,dict) and set(proofs) <= set(run["tools"]),
                    "unknown exact likelihood tool")
            for tool in run["tools"]:
                diag = row.get("diagnostics",{}).get(tool,{})
                stages = proofs.get(tool,{})
                require(isinstance(stages,dict) and set(stages) <= set(STAGES),
                        "unknown exact likelihood stage")
                expected = {}
                if stages:
                    base = base_proof(row,tool)
                    require(base is not None,"exact likelihood has no v1 source proof")
                    row_identity(run,row,tool,base)
                    for stage,proof in stages.items():
                        value = validate(proof,base,stage)
                        if value is not None:
                            expected[stage+"_"+METRIC] = value
                    source = base["source"]
                    token = (source["cohort"],source["alias"],tool)
                    target = combined if run["cohort"] == "combined" else canonical
                    require(token not in target,"duplicate exact likelihood observation")
                    target[token] = stages
                require({k:v for k,v in diag.items() if k in METRICS} == expected,
                        "exact likelihood values differ from proof")
    if any(run["cohort"] == "combined" for run in report["runs"]):
        require(canonical == combined,"combined exact likelihood differs from source cohort")


def validate_runs_streaming(runs):
    """Streaming equivalent of :func:`validate_report` over spooled runs.

    ``runs`` yields ``(meta, samples_factory)`` pairs. Cross-run retention
    is one canonical digest per observation instead of the stage proofs;
    combined rows are copies of canonical rows, so digest equality is the
    same check as object equality here.
    """
    canonical, combined = {}, {}
    has_combined = False
    for meta, samples in runs:
        if meta["cohort"] == "combined":
            has_combined = True
        for row in samples():
            proofs = row.get(KEY, {})
            require(isinstance(proofs, dict) and set(proofs) <= set(meta["tools"]),
                    "unknown exact likelihood tool")
            for tool in meta["tools"]:
                diag = row.get("diagnostics", {}).get(tool, {})
                stages = proofs.get(tool, {})
                require(isinstance(stages, dict) and set(stages) <= set(STAGES),
                        "unknown exact likelihood stage")
                expected = {}
                if stages:
                    base = base_proof(row, tool)
                    require(base is not None, "exact likelihood has no v1 source proof")
                    row_identity(meta, row, tool, base)
                    for stage, proof in stages.items():
                        value = validate(proof, base, stage)
                        if value is not None:
                            expected[stage + "_" + METRIC] = value
                    source = base["source"]
                    token = (source["cohort"], source["alias"], tool)
                    target = combined if meta["cohort"] == "combined" else canonical
                    require(token not in target, "duplicate exact likelihood observation")
                    target[token] = digest(stages)
                require({k: v for k, v in diag.items() if k in METRICS} == expected,
                        "exact likelihood values differ from proof")
    if has_combined:
        require(canonical == combined, "combined exact likelihood differs from source cohort")


class PublicationReadback:
    """One immutable cache observation per scientific binding in a cycle.

    The combined cohort repeats canonical rows. A worker may append a new
    proof (or a budget retry) between those reads. Cache absent observations
    too, but revalidate each nonmissing proof against the local base and
    keep the row dictionaries independent.
    """
    def __init__(self,store,binding_for,validate_proof):
        self.store=store
        self.binding_for=binding_for
        self.validate=validate_proof
        self.observed={}

    def get(self,base,stage):
        from copy import deepcopy
        key=digest(self.binding_for(base,stage))
        if key not in self.observed:
            self.observed[key]=self.store.get(base,stage)
        proof=self.observed[key]
        if proof is not None:
            self.validate(proof,base,stage)
        return deepcopy(proof)


def apply(report, store):
    """Project independently measured cache entries without replacing old evidence."""
    validate_report(report)
    plans = []
    readback=PublicationReadback(store,stage_binding,validate)
    for run in report["runs"]:
        for row in run["samples"]:
            for tool in run["tools"]:
                base = base_proof(row,tool)
                old = row.get(KEY,{}).get(tool,{})
                if base is None:
                    require(not old,"exact likelihood source proof disappeared")
                    continue
                row_identity(run,row,tool,base)
                found = {}
                for stage in STAGES:
                    if base["stages"][stage]["status"] != "measured":
                        continue
                    proof = readback.get(base,stage)
                    if proof is not None:
                        found[stage] = proof
                require(all(found.get(stage)==proof or is_budget_retry(proof,found.get(stage))
                            for stage,proof in old.items()),
                        "existing exact likelihood proof changed or disappeared")
                if found:
                    diag = row.get("diagnostics",{}).get(tool,{})
                    require(all(k in METRICS and k.removesuffix("_"+METRIC) in old
                                for k in diag.keys() & METRICS),
                            "unbound prior exact likelihood value")
                    updated = {**diag, **{stage+"_"+METRIC:p["value"] for stage,p in found.items()
                                          if p["status"] == "measured"}}
                    plans.append((row,tool,found,updated))
    from .publication_projection import apply_plans
    return apply_plans(report, KEY, plans, validate_report)
