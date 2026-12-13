"""Separate immutable diagnostic: fitted mixture weights on full marginals.

A reported optimum is the achieved numerical objective with a documented
simplex gradient gap, not exact-real arithmetic or unrestricted genome ML.
The same-model uniform-weight value (fixed equal weights) is reported
alongside it for every completed calculation. No seeded placement,
approximate fallback, or changed qualification policy.
"""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import tempfile

from benchmarks import read_metrics_abundance_mle as model
from benchmarks import read_metrics_exact_budget as budget
from benchmarks.read_metrics_oracle import Config
from . import exact_likelihood as exact
from . import read_metrics_cache as cache

KEY="abundance_likelihood_evidence"
SCHEMA="ivanka.abundance-final-consensus-likelihood-proof.v1"
COMPLETION_SCHEMA="ivanka.abundance-final-consensus-crossfit-completion.v1"
FIT_COMPLETION_SCHEMA="ivanka.abundance-final-consensus-fit-completion.v1"
COMPLETION_SCHEMAS=frozenset((COMPLETION_SCHEMA,FIT_COMPLETION_SCHEMA))
POLICY="exact-component-abundance-mle-v1"
FIT="abundance_fitted_mean_pair_nll"
HELD="abundance_cross_fitted_mean_pair_nll"
UNIFORM="abundance_uniform_mean_pair_nll"
METRICS=frozenset(stage+"_"+key for stage in exact.STAGES for key in (FIT,HELD,UNIFORM))
CFG=Config()
CELL_BUDGET=exact.CELL_BUDGET
MATRIX_LIMIT=1_000_000
MAX_ITERATIONS=2000
TOLERANCE=1e-6
FOLDS=5
FIT_POLICY={"cell_budget":CELL_BUDGET,"matrix_limit":MATRIX_LIMIT,
            "max_iterations":MAX_ITERATIONS,"tolerance_total_nats":TOLERANCE,
            "folds":FOLDS}
# The original implementation's public simplex_gap helper could return a
# false zero on gradient overflow. Neither evaluate() nor fit() calls it;
# all existing proof-producing calculations used the log-domain gap.
# Preserve the exact old implementation identity for immutable proofs, but
# require the reviewed, corrected implementation for new measurements.
LEGACY_SCIENCE={**exact.SCIENCE,"benchmarks.read_metrics_abundance_mle":"ab0617cf146f56039020f0cc36becb3a741e6ffc06e5ee886c58f58dde3c090b"}
PRE_CANCELLATION_SCIENCE={**exact.SCIENCE,"benchmarks.read_metrics_abundance_mle":"f1b87c7a4b51ea986895402390e9719b819428396efb176da226d94dfca089ce"}
# Retain every previously authorized primary and completion implementation.
PRE_RELATIVE_SCIENCE={**exact.SCIENCE,"benchmarks.read_metrics_abundance_mle":"bb89b5f2a3d7aa20bd7e5fa76ca11f880d9c1737c16cc8f17d0ad4ae31b6bf21"}
SCIENCE={**exact.SCIENCE,"benchmarks.read_metrics_abundance_mle":"2df9327347b0ab1c0c909d7b709a2d80b992dbf9e0044da10b8ca9daa9dcf18d"}
HISTORICAL_SCIENCES=(LEGACY_SCIENCE,PRE_CANCELLATION_SCIENCE,PRE_RELATIVE_SCIENCE)
require=exact.require


def verify_implementation():
    exact.verify_implementation()
    require(hashlib.sha256(Path(model.__file__).read_bytes()).hexdigest()
            == SCIENCE[model.__name__],"abundance MLE science differs from policy")


def binding(base,stage):
    return {**exact.stage_binding(base,stage),"policy":POLICY,"fit_policy":FIT_POLICY}


def nonnegative(value):
    return type(value) in (int,float) and math.isfinite(value) and value>=0


def _nll(log_value):
    require(type(log_value) in (int,float) and math.isfinite(log_value)
            and log_value<=1e-8,"invalid abundance log likelihood")
    # Only rounding noise at a true zero is clamped.
    return max(0.,-log_value)


def _gap(value):
    require(value is None or nonnegative(value),"invalid abundance fit gap")
    return value


PROOF_KEYS=frozenset({
    "schema","policy","binding_sha256","implementation","fit_policy","pairs",
    "components","matrix_entries","charged_cells","status","fit_nll",
    "fit_gap_total_nats","uniform_nll","held_out_nll","fold_gaps_total_nats"})


def can_complete_crossfit(prior):
    """A prior certified fit with a missing cross-fit under an older solver."""
    return (isinstance(prior,dict) and set(prior)==PROOF_KEYS
            and prior.get("schema")==SCHEMA and prior.get("implementation") in HISTORICAL_SCIENCES
            and prior.get("status")=="measured" and prior.get("held_out_nll") is None
            and type(prior.get("pairs")) is int and prior["pairs"]>=2)


def can_complete_fit(prior):
    """A previously uncertified fit, with no published fit or held-out value."""
    return (isinstance(prior,dict) and set(prior)==PROOF_KEYS
            and prior.get("schema")==SCHEMA
            and prior.get("implementation") in HISTORICAL_SCIENCES
            and prior.get("status")=="uncertified"
            and prior.get("fit_nll") is None and prior.get("held_out_nll") is None
            and type(prior.get("pairs")) is int and prior["pairs"]>=1)


def _completion_science(prior,current):
    """Allow only the historically reviewed forward implementation transitions."""
    previous=prior["implementation"]
    implementation=current.get("implementation")
    return ((implementation==PRE_RELATIVE_SCIENCE
             and previous in (LEGACY_SCIENCE,PRE_CANCELLATION_SCIENCE))
            or (implementation==SCIENCE and previous in HISTORICAL_SCIENCES))


def is_fit_completion(prior,current):
    """Only recover an uncertified fit under the corrected solver.

    This preserves all source and work identity, including the original
    uniform diagnostic; full proof validation certifies both gap bounds.
    Refusals for work, matrix size or no reads are not eligible.
    """
    return (can_complete_fit(prior) and isinstance(current,dict)
            and set(current)==PROOF_KEYS|{"prior_incomplete"}
            and current.get("schema")==FIT_COMPLETION_SCHEMA
            and current.get("prior_incomplete")==prior
            and _completion_science(prior,current)
            and current.get("status")=="measured"
            and nonnegative(current.get("fit_nll"))
            and all(current.get(k)==prior.get(k) for k in PROOF_KEYS-{
                "schema","implementation","status","fit_nll","fit_gap_total_nats",
                "held_out_nll","fold_gaps_total_nats"}))


def is_completion(prior,current):
    return is_crossfit_completion(prior,current) or is_fit_completion(prior,current)


def complete_fit(prior,recomputed,base,stage):
    """Build a one-time, source-bound recovery from a fresh certified fit."""
    validate(prior,base,stage)
    validate(recomputed,base,stage)
    require(recomputed["schema"]==SCHEMA and recomputed["implementation"]==SCIENCE,
            "fit completion must be current primary recomputation")
    result={**recomputed,"schema":FIT_COMPLETION_SCHEMA,"prior_incomplete":prior}
    validate(result,base,stage)
    return result


def is_crossfit_completion(prior,current):
    """Only append a missing held-out value; retain the original fit proof.

    Full validation of both proofs against the source occurs at the cache
    and publication boundaries. A different already-measured fit requires
    separate review, not a replacement under this completion protocol.
    """
    return (can_complete_crossfit(prior) and isinstance(current,dict)
            and set(current)==PROOF_KEYS|{"prior_incomplete"}
            and current.get("schema")==COMPLETION_SCHEMA
            and current.get("prior_incomplete")==prior
            and _completion_science(prior,current)
            and nonnegative(current.get("held_out_nll"))
            and all(current.get(k)==prior.get(k) for k in PROOF_KEYS-{
                "schema","implementation","held_out_nll","fold_gaps_total_nats",
                "fit_gap_total_nats"}))


def complete_crossfit(prior,recomputed,base,stage):
    """Build a one-time completion from an independently recomputed proof."""
    validate(prior,base,stage)
    validate(recomputed,base,stage)
    require(recomputed["schema"]==SCHEMA and recomputed["implementation"]==SCIENCE,
            "crossfit completion must be current primary recomputation")
    result={**recomputed,"schema":COMPLETION_SCHEMA,"prior_incomplete":prior}
    validate(result,base,stage)
    return result


def validate(proof,base,stage):
    """Return the exact set of authorized diagnostic numbers for this stage."""
    if isinstance(proof,dict) and proof.get("schema")==FIT_COMPLETION_SCHEMA:
        prior=proof.get("prior_incomplete")
        require(is_fit_completion(prior,proof),"invalid fit completion history")
        old=validate(prior,base,stage)
        new=validate({k:(SCHEMA if k=="schema" else v)
                      for k,v in proof.items() if k!="prior_incomplete"},base,stage)
        require(set(old)=={stage+"_"+UNIFORM} and stage+"_"+FIT in new
                and set(new)<={stage+"_"+FIT,stage+"_"+HELD,stage+"_"+UNIFORM}
                and new[stage+"_"+UNIFORM]==old[stage+"_"+UNIFORM],
                "fit completion did not recover an unavailable score")
        return new
    if isinstance(proof,dict) and proof.get("schema")==COMPLETION_SCHEMA:
        prior=proof.get("prior_incomplete")
        require(is_crossfit_completion(prior,proof),"invalid crossfit completion history")
        old=validate(prior,base,stage)
        new=validate({k:(SCHEMA if k=="schema" else v)
                      for k,v in proof.items() if k!="prior_incomplete"},base,stage)
        require(set(old)=={stage+"_"+FIT,stage+"_"+UNIFORM}
                and set(new)=={stage+"_"+FIT,stage+"_"+HELD,stage+"_"+UNIFORM}
                and all(new[k]==v for k,v in old.items()),"crossfit completion changed a measured score")
        return new
    source=binding(base,stage)
    n=source["sampling"]["sampled_pairs"]
    require(isinstance(proof,dict) and set(proof)==PROOF_KEYS
        and proof["schema"]==SCHEMA and proof["policy"]==POLICY
        and proof["binding_sha256"]==exact.digest(source)
        and proof["implementation"] in (SCIENCE,*HISTORICAL_SCIENCES) and proof["fit_policy"]==FIT_POLICY
        and type(proof["pairs"]) is int and proof["pairs"]==n
        and type(proof["components"]) is int and 0<=proof["components"]<=CFG.max_assembly_bases
        and type(proof["matrix_entries"]) is int
        and proof["matrix_entries"]==n*proof["components"]
        and type(proof["charged_cells"]) is int and proof["charged_cells"]>=0,
        "abundance likelihood proof differs from source or policy")
    status=proof["status"]
    fit=proof["fit_nll"]
    uniform=proof["uniform_nll"]
    held=proof["held_out_nll"]
    gap=_gap(proof["fit_gap_total_nats"])
    fold_gaps=proof["fold_gaps_total_nats"]
    require(isinstance(fold_gaps,list),"invalid abundance fold gap list")
    for g in fold_gaps:
        _gap(g)
    if status in ("no_reads","matrix_exceeded","budget_exceeded"):
        require(fit is None and uniform is None and held is None and gap is None
                and fold_gaps==[],"refused abundance calculation has values")
        if status=="no_reads":
            require(n==0 and proof["charged_cells"]==0,"invalid no-read proof")
        elif status=="matrix_exceeded":
            require(n>0 and proof["matrix_entries"]>MATRIX_LIMIT
                    and proof["charged_cells"]==0,"invalid matrix refusal")
        else:
            require(n>0 and proof["matrix_entries"]<=MATRIX_LIMIT
                    and proof["charged_cells"]>CELL_BUDGET,"invalid work refusal")
        return {}
    require(n>0 and proof["matrix_entries"]<=MATRIX_LIMIT
            and proof["charged_cells"]<=CELL_BUDGET
            and nonnegative(uniform),"invalid completed abundance calculation")
    if status=="uncertified":
        require(fit is None and held is None and (gap is None or gap>TOLERANCE)
                and fold_gaps==[],"uncertified abundance fit has a score")
        # Fixed equal weights need no fit certificate, so the uniform
        # value is publishable even though the fitted optimum is not.
        return {stage+"_"+UNIFORM:uniform}
    require(status=="measured" and nonnegative(fit) and gap is not None
            and gap<=TOLERANCE and fit<=uniform+1e-8,
            "invalid certified-to-tolerance abundance measurement")
    values={stage+"_"+FIT:fit,stage+"_"+UNIFORM:uniform}
    if n<2:
        require(held is None and fold_gaps==[],"crossfit requires at least two pairs")
    else:
        require(len(fold_gaps)==min(FOLDS,n),"missing crossfit training gaps")
        if all(g is not None and g<=TOLERANCE for g in fold_gaps):
            require(nonnegative(held),"certified training folds require held-out score")
            values[stage+"_"+HELD]=held
        else:
            require(held is None,"uncertified training fold has held-out score")
    return values


def prepare(base,stage,seqs,pairs,lengths,*,histogram=False):
    """Construct the immutable stage identity and exact budget decision."""
    n=len(pairs)
    require(n==base["sampling"]["sampled_pairs"],"abundance sample differs")
    components,charge,refused=budget.plan(seqs,lengths,CFG,CELL_BUDGET,histogram=histogram)
    p={"schema":SCHEMA,"policy":POLICY,"binding_sha256":exact.digest(binding(base,stage)),
       "implementation":SCIENCE,"fit_policy":FIT_POLICY,"pairs":n,
       "components":components,"matrix_entries":n*components,"charged_cells":charge,
       "status":"no_reads","fit_nll":None,"fit_gap_total_nats":None,
       "uniform_nll":None,"held_out_nll":None,"fold_gaps_total_nats":[]}
    if n==0:
        pass
    elif p["matrix_entries"]>MATRIX_LIMIT:
        p.update(status="matrix_exceeded",charged_cells=0)
    elif refused:
        p["status"]="budget_exceeded"
    else:
        p["status"]="pending"
    return p


def finish(p,r):
    """Use the same fail-closed numerical gate for either complete readback."""
    require(p["status"]=="pending","abundance fit was not admitted")
    f=r["fitted"]
    gap=f["gradient_gap_upper_bound_nats"]
    p["fit_gap_total_nats"]=gap
    uniform=r["uniform_same_model_mean_log_likelihood"]
    if p["components"]==0:
        uniform=f["mean_log_likelihood"]
    p["uniform_nll"]=_nll(uniform)
    if not f["converged"] or gap is None or gap>TOLERANCE:
        p["status"]="uncertified"
    else:
        p.update(status="measured",fit_nll=_nll(f["mean_log_likelihood"]))
        h=r["cross_fitted"]
        if h is not None:
            gaps=[fold["fit"]["gradient_gap_upper_bound_nats"] for fold in h["per_fold"]]
            p["fold_gaps_total_nats"]=gaps
            if h["all_training_fits_converged"] and all(
                    g is not None and g<=TOLERANCE for g in gaps):
                p["held_out_nll"]=_nll(h["mean_held_out_log_likelihood"])
    return p


def evaluate(base,stage,seqs,pairs,*,histogram=False):
    """Full exact component marginals and certified-to-tolerance fit only."""
    seqs=tuple(seqs)
    pairs,lengths=budget.pair_lengths(pairs,CFG)
    p=prepare(base,stage,seqs,pairs,lengths,histogram=histogram)
    if p["status"]=="pending":
        r=model.evaluate(seqs,pairs,CFG,cell_budget=CELL_BUDGET,
                         max_matrix_entries=MATRIX_LIMIT,folds=FOLDS,
                         max_iterations=MAX_ITERATIONS,tolerance=TOLERANCE)
        require(r["schema"]==model.SCHEMA and r["config"]==asdict(CFG)
                and all(r[k]==p[k] for k in ("pairs","components","matrix_entries","charged_cells"))
                and r["qualification_claim"] is False
                and r["noise_fitted"] is False,"abundance evaluator result differs from policy")
        finish(p,r)
    validate(p,base,stage)
    return p


def evaluate_many(requests,pairs):
    """First independent readback, with shared exact component placement sums."""
    from itertools import islice
    from benchmarks import read_metrics_abundance_grouped as grouped
    from benchmarks.read_metrics_exact_grouped import MAX_ASSEMBLIES
    requests=list(islice(requests,MAX_ASSEMBLIES+1))
    require(len(requests)<=MAX_ASSEMBLIES,"grouped abundance request count exceeded")
    requests=[(b,s,tuple(seqs)) for b,s,seqs in requests]
    pairs,lengths=budget.pair_lengths(pairs,CFG)
    plans=[prepare(b,s,seqs,pairs,lengths,histogram=True) for b,s,seqs in requests]
    pending=[i for i,p in enumerate(plans) if p["status"]=="pending"]
    indices=iter(pending)
    for batch in grouped.marginal_batches((requests[i][2] for i in pending),pairs,CFG,
            cell_budget=CELL_BUDGET,max_matrix_entries=MATRIX_LIMIT):
        for matrix in batch:
            i=next(indices)
            p=plans[i]
            _,logp,_,work,_=matrix
            require((logp.shape[0],logp.shape[1],logp.size,work)==(
                p["pairs"],p["components"],p["matrix_entries"],p["charged_cells"]),
                "grouped abundance evaluator differs from policy")
            finish(p,grouped.fit_report(matrix,CFG,max_iterations=MAX_ITERATIONS,
                                       tolerance=TOLERANCE,folds=FOLDS))
        del matrix,batch
    require(next(indices,None) is None,"grouped abundance evaluation incomplete")
    for (base,stage,_),p in zip(requests,plans,strict=True):
        validate(p,base,stage)
    return plans


class Cache:
    """Append-only proof files, separately scoped from fixed-prior cache."""
    def __init__(self,root,*,readonly=False):
        self.readonly=readonly
        self.root=cache.private_directory(root,create=not readonly)
        self.completions=cache.private_directory(self.root/"crossfit-completions",
                                                 create=not readonly,optional=readonly)
        self.fit_completions=cache.private_directory(self.root/"fit-completions",
                                                     create=not readonly,optional=readonly)

    def path(self,base,stage,*,completion=False,fit_completion=False):
        require(not (completion and fit_completion),"ambiguous abundance completion path")
        directory=self.fit_completions if fit_completion else self.completions if completion else self.root
        return directory/(exact.digest(binding(base,stage))+".json")

    def _read(self,path,base,stage):
        if not path.exists() and not path.is_symlink():
            return None
        info=path.lstat()
        require(path.resolve()==path and stat.S_ISREG(info.st_mode)
                and info.st_uid==os.getuid() and not info.st_mode&0o077,
                "unsafe abundance cache file")
        doc=json.loads(path.read_bytes())
        require(set(doc)=={"proof","proof_sha256"}
                and doc["proof_sha256"]==exact.digest(doc["proof"]),
                "abundance cache digest differs")
        validate(doc["proof"],base,stage)
        return doc["proof"]

    def get(self,base,stage):
        original=self._read(self.path(base,stage),base,stage)
        upgraded=self._read(self.path(base,stage,completion=True),base,stage)
        fit_upgraded=self._read(self.path(base,stage,fit_completion=True),base,stage)
        require(upgraded is None or fit_upgraded is None,"multiple abundance completion files")
        require(original is None or original["schema"]==SCHEMA,
                "abundance cache original is not a primary proof")
        if upgraded is not None:
            require(is_crossfit_completion(original,upgraded),
                    "crossfit completion has no matching immutable primary proof")
            return upgraded
        if fit_upgraded is not None:
            require(is_fit_completion(original,fit_upgraded),
                    "fit completion has no matching immutable primary proof")
            return fit_upgraded
        return original

    def put(self,base,stage,proof):
        require(not self.readonly,"read-only abundance likelihood cache")
        validate(proof,base,stage)
        previous=self.get(base,stage)
        if previous==proof:
            return False
        completion=proof["schema"] in COMPLETION_SCHEMAS
        require((completion and is_completion(previous,proof))
                or (not completion and previous is None),"immutable abundance proof differs")
        path=self.path(base,stage,completion=proof["schema"]==COMPLETION_SCHEMA,
                       fit_completion=proof["schema"]==FIT_COMPLETION_SCHEMA)
        fd,name=tempfile.mkstemp(prefix=".mle-",dir=path.parent)
        temporary=Path(name)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(cache.encode({"proof":proof,"proof_sha256":exact.digest(proof)})+b"\n")
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(temporary,path)
            except FileExistsError:
                require(self.get(base,stage)==proof,"immutable abundance proof differs")
                return False
            dfd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            return True
        finally:
            temporary.unlink(missing_ok=True)


def validate_report(report):
    canonical,combined={},{}
    for run in report["runs"]:
        for row in run["samples"]:
            proofs=row.get(KEY,{})
            require(isinstance(proofs,dict) and set(proofs)<=set(run["tools"]),
                    "unknown abundance likelihood tool")
            for tool in run["tools"]:
                stages=proofs.get(tool,{})
                require(isinstance(stages,dict) and set(stages)<=set(exact.STAGES),
                        "unknown abundance likelihood stage")
                expected={}
                if stages:
                    base=exact.base_proof(row,tool)
                    require(base is not None,"abundance likelihood has no source proof")
                    exact.row_identity(run,row,tool,base)
                    for stage,p in stages.items():
                        expected.update(validate(p,base,stage))
                    source=base["source"]
                    token=(source["cohort"],source["alias"],tool)
                    target=combined if run["cohort"]=="combined" else canonical
                    require(token not in target,"duplicate abundance likelihood observation")
                    target[token]=stages
                actual=row.get("diagnostics",{}).get(tool,{})
                published={k:v for k,v in actual.items() if k in METRICS}
                # Retained reports published before the uniform-weight key
                # was a diagnostic lack exactly those entries. Any uniform
                # value that is present must still match the proof, and
                # apply() upgrades retained reports from the proof field.
                historical={k:v for k,v in expected.items()
                            if not k.endswith("_"+UNIFORM)}
                require(published in (expected,historical),
                        "abundance likelihood values differ from proof")
    if any(run["cohort"]=="combined" for run in report["runs"]):
        require(canonical==combined,"combined abundance evidence differs from source cohort")


def validate_runs_streaming(runs):
    """Streaming equivalent of :func:`validate_report` over spooled runs.

    Cross-run retention is one canonical digest per observation instead of
    the stage proofs; combined rows copy canonical rows, so digest equality
    is the same check as object equality here.
    """
    canonical,combined={},{}
    has_combined=False
    for meta,samples in runs:
        if meta["cohort"]=="combined":
            has_combined=True
        for row in samples():
            proofs=row.get(KEY,{})
            require(isinstance(proofs,dict) and set(proofs)<=set(meta["tools"]),
                    "unknown abundance likelihood tool")
            for tool in meta["tools"]:
                stages=proofs.get(tool,{})
                require(isinstance(stages,dict) and set(stages)<=set(exact.STAGES),
                        "unknown abundance likelihood stage")
                expected={}
                if stages:
                    base=exact.base_proof(row,tool)
                    require(base is not None,"abundance likelihood has no source proof")
                    exact.row_identity(meta,row,tool,base)
                    for stage,p in stages.items():
                        expected.update(validate(p,base,stage))
                    source=base["source"]
                    token=(source["cohort"],source["alias"],tool)
                    target=combined if meta["cohort"]=="combined" else canonical
                    require(token not in target,"duplicate abundance likelihood observation")
                    target[token]=cache.digest(stages)
                actual=row.get("diagnostics",{}).get(tool,{})
                published={k:v for k,v in actual.items() if k in METRICS}
                historical={k:v for k,v in expected.items()
                            if not k.endswith("_"+UNIFORM)}
                require(published in (expected,historical),
                        "abundance likelihood values differ from proof")
    if has_combined:
        require(canonical==combined,"combined abundance evidence differs from source cohort")


def apply(report,store):
    """Validate the complete additive projection before mutating input."""
    validate_report(report)
    candidate=deepcopy(report)
    readback=exact.PublicationReadback(store,binding,validate)
    count=0
    for run in candidate["runs"]:
        for row in run["samples"]:
            for tool in run["tools"]:
                base=exact.base_proof(row,tool)
                old=row.get(KEY,{}).get(tool,{})
                if base is None:
                    require(not old,"abundance source proof disappeared")
                    continue
                exact.row_identity(run,row,tool,base)
                found={}
                values={}
                for stage in exact.STAGES:
                    if base["stages"][stage]["status"]!="measured":
                        continue
                    p=readback.get(base,stage)
                    if p is not None:
                        found[stage]=p
                        values.update(validate(p,base,stage))
                require(all(found.get(s)==p or is_completion(p,found.get(s))
                            for s,p in old.items()),
                        "existing abundance likelihood proof changed or disappeared")
                if found:
                    row.setdefault(KEY,{})[tool]=found
                    row.setdefault("diagnostics",{}).setdefault(tool,{}).update(values)
                    count+=1
    validate_report(candidate)
    report.update(candidate)
    return count
