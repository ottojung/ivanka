"""Experimental abundance-weight MLE over exact paired-read marginals.

The frozen read-metric model mixes per-pair viable contigs uniformly.
This experiment is a separate model: it estimates nonnegative contig
weights on the simplex while keeping the noise fraction fixed.  Read
lengths are conditioned upon.  A component with no feasible fragment for
a pair's lengths cannot have zero probability for every possible read
of those lengths (that would be subnormalized), so
it emits the same normalized noise distribution as the background on
those lengths.  When every component (or the empty assembly) is
infeasible for a pair, the mixture is pure noise.  The log likelihood
is concave in the weights, so the simplex-gradient bound certifies how
far the reported optimum can be from the global maximum.  Gains over
the within-model uniform weights are not comparisons to the frozen
viable-uniform prior.  This is a diagnostic experiment, not a production
metric, qualification result, or MiCall change.
"""
import argparse
from dataclasses import asdict, replace
import json
import math

import numpy as np

from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, Config, bounded_fasta, canonical, fragment_count, logadd,
    original_pair_sample, rc, trim_adapter,
)
from benchmarks.read_metrics_exact_factorized import oriented_log_sum


SCHEMA = "read-metrics-abundance-mle-experimental-v1"
MODEL = ("abundance-weighted mixture with fixed noise, conditioned on "
         "observed read lengths; infeasible components emit the normalized "
         "noise distribution on those lengths (pure noise when all are "
         "infeasible or the assembly is empty); distinct from the frozen "
         "viable-uniform prior, not a direct improvement over it")
DEFAULT_CELL_BUDGET = 200_000_000
DEFAULT_MAX_MATRIX_ENTRIES = 1_000_000
DEFAULT_MAX_ITERATIONS = 20_000
DEFAULT_TOLERANCE = 1e-10
DEFAULT_FOLDS = 5


def component_marginals(seqs,left,right,cfg,counts,log_noise):
    """Log probability of one pair under each contig, before any weights.

    This is the per-component numerator of the frozen model: both
    orientations, every allowed fragment, divided by the two orientations
    and the contig's feasible fragment count.  A component with no
    feasible fragment for these lengths emits the normalized noise
    distribution instead of zero, preserving normalization conditional on
    the observed lengths and concavity in the weights.
    """
    out=np.full(len(seqs),log_noise)
    for index,(seq,n) in enumerate(zip(seqs,counts,strict=True)):
        if n:
            out[index]=logadd(oriented_log_sum(seq,left,right,cfg),
                              oriented_log_sum(rc(seq),left,right,cfg))-math.log(2*n)
    return out


def _components(contigs,cfg):
    seqs=set()
    bases=0
    for seq in contigs:
        seq=seq.upper().translate(AMBIGUOUS)
        bases+=len(seq)
        if bases>cfg.max_assembly_bases or set(seq)-(DNA|{"N"}):
            raise ValueError("invalid assembly or assembly base budget exceeded")
        if seq:
            seqs.add(canonical(seq))
    return sorted(seqs)


def _pair(left,right,cfg):
    for seq,qual in (left,right):
        if (not seq or len(seq)!=len(qual) or set(seq)-(DNA|{"N"})
                or any(not 33<=ord(q)<=126 for q in qual)):
            raise ValueError("invalid paired read")
    return tuple(trim_adapter(x,cfg.adapter_trim_min) for x in (left,right))


def marginal_matrix(contigs,pairs,cfg,*,cell_budget=DEFAULT_CELL_BUDGET,
                    max_matrix_entries=DEFAULT_MAX_MATRIX_ENTRIES):
    """Exact component log marginals for every pair, fail-closed on work.

    The charge is the same as the exact fixed-prior evaluator: two
    orientations, both read-window emission arrays and the linear range
    aggregation, for each viable contig.  The dense pairs-by-components
    matrix is bounded before any computation.  A prefix is never returned.
    """
    if type(cell_budget) is not int or cell_budget<0:
        raise ValueError("invalid exact likelihood cell budget")
    if type(max_matrix_entries) is not int or max_matrix_entries<0:
        raise ValueError("invalid marginal matrix budget")
    seqs=_components(contigs,cfg)
    from itertools import islice
    pairs=list(islice(pairs,cfg.max_pairs+1))
    if len(pairs)>cfg.max_pairs:
        raise ValueError("pair budget exceeded")
    if len(pairs)*len(seqs)>max_matrix_entries:
        raise ValueError("component marginal matrix budget exceeded")
    rows=[]
    noise=[]
    feasible=np.zeros(len(seqs),dtype=int)
    work=0
    for index,(left,right) in enumerate(pairs):
        if index>=cfg.max_pairs:
            raise ValueError("pair budget exceeded")
        left,right=_pair(left,right,cfg)
        a,b=len(left[0]),len(right[0])
        counts=[fragment_count(s,a,b,cfg) for s in seqs]
        work+=2*sum((len(s)-a+1)*a+(len(s)-b+1)*b+len(s)
                    for s,c in zip(seqs,counts,strict=True) if c)
        if work>cell_budget:
            raise ValueError("exact likelihood cell budget exceeded")
        pair_noise=-sum(c!="N" for c in left[0]+right[0])*math.log(4)
        noise.append(pair_noise)
        rows.append(component_marginals(seqs,left,right,cfg,counts,pair_noise))
        for k,n in enumerate(counts):
            feasible[k]+=1 if n else 0
    logp=(np.asarray(rows,dtype=float) if rows
          else np.empty((0,len(seqs)),dtype=float))
    return seqs,logp,np.asarray(noise,dtype=float),work,feasible


def _checked(logp,lognoise,noise):
    logp=np.asarray(logp,dtype=float)
    lognoise=np.asarray(lognoise,dtype=float)
    if logp.ndim!=2 or lognoise.shape!=(logp.shape[0],):
        raise ValueError("invalid component marginal matrix")
    if logp.shape[0] and logp.shape[1] and (
            np.isnan(logp).any() or not np.isfinite(logp).all()):
        raise ValueError("invalid component marginal value")
    if np.isnan(logp).any() or np.isposinf(logp).any() or (
            lognoise.size and not np.isfinite(lognoise).all()):
        raise ValueError("invalid component marginal value")
    if not 0<noise<1:
        raise ValueError("noise fraction must be strictly between zero and one")
    return logp,lognoise


def _log_weights(weights):
    out=np.full(len(weights),-math.inf)
    positive=weights>0
    out[positive]=np.log(weights[positive])
    return out


def _log_mixture(logp,lognoise,noise,log_weights):
    if not len(log_weights):
        return (np.full(logp.shape[0],-math.inf),
                np.asarray(lognoise,dtype=float))
    terms=log_weights[None,:]+logp
    log_signal=np.logaddexp.reduce(terms,axis=1)
    log_mix=np.logaddexp(math.log1p(-noise)+log_signal,
                         math.log(noise)+lognoise)
    return log_signal,log_mix


def log_likelihood(logp,lognoise,noise,weights):
    """Total observed log likelihood at a weight vector on the simplex.

    The empty assembly has no weights; its likelihood is pure noise.
    """
    logp,lognoise=_checked(logp,lognoise,noise)
    weights=np.asarray(weights,dtype=float)
    if weights.shape!=(logp.shape[1],) or (weights<0).any():
        raise ValueError("weights must lie on the simplex")
    if len(weights):
        if not math.isclose(weights.sum(),1.,rel_tol=0.,abs_tol=1e-9):
            raise ValueError("weights must lie on the simplex")
    elif weights.sum() != 0.:
        raise ValueError("weights must lie on the simplex")
    _,log_mix=_log_mixture(logp,lognoise,noise,_log_weights(weights))
    return float(log_mix.sum())


def gradient(logp,lognoise,noise,weights):
    """Derivative of the total log likelihood with respect to each weight."""
    logp,lognoise=_checked(logp,lognoise,noise)
    weights=np.asarray(weights,dtype=float)
    if not len(weights):
        return np.empty(0)
    _,log_mix=_log_mixture(logp,lognoise,noise,_log_weights(weights))
    terms=np.where(np.isfinite(logp),
                   math.log1p(-noise)+logp-log_mix[:,None],-math.inf)
    return np.exp(terms).sum(axis=0)


def simplex_gap(grad,weights):
    """Upper bound on f(optimum)-f(weights) from concavity and the simplex.

    For concave f, f(v) <= f(w) + grad(w).(v-w).  Maximizing the linear
    term over v>=0, sum(v)=1 gives f* <= f(w) + max(grad) - grad.w.
    """
    grad=np.asarray(grad,dtype=float)
    weights=np.asarray(weights,dtype=float)
    if grad.shape!=weights.shape or not len(grad):
        return 0.
    if not np.all(np.isfinite(grad)) or not np.all(np.isfinite(weights)):
        # An overflowed (+inf) probability-space gradient makes
        # grad.max()-grad@weights evaluate as inf-inf=nan, and
        # max(0.,nan) would silently return 0.: a false optimality
        # certificate. The honest bound is vacuous (infinite).
        return math.inf
    return max(0.,float(grad.max()-grad@weights))


def _mixed_components(logp, lognoise, noise):
    return np.logaddexp(math.log1p(-noise)+logp,
                        math.log(noise)+lognoise[:,None])


def _log_gradient(components, weights):
    logs=np.logaddexp.reduce(components+_log_weights(weights)[None,:],axis=1)
    return np.logaddexp.reduce(components-logs[:,None],axis=0), logs


def _gap_from_log_gradient(log_grad, weights):
    """Finite gap in nats, or infinity if it is not representable.

    With normalized weights the mixture is affine, hence sum(w*g)=n.
    Use the direct log-domain dot product instead of subtracting huge
    gradients in ordinary probability space.
    """
    maximum=float(np.max(log_grad))
    dot=float(np.logaddexp.reduce(log_grad+_log_weights(weights)))
    delta=max(0.,maximum-dot)
    if delta == 0.:
        return 0.
    # exp(max)-exp(dot) = exp(max)*(-expm1(dot-max)).
    log_gap=maximum+math.log(-math.expm1(-delta))
    return math.exp(log_gap) if log_gap < math.log(np.finfo(float).max) else math.inf


def _exchange(components,weights,log_grad):
    """Maximize the objective on an exact mass-transfer line by bisection.

    Move mass from the lowest-gradient active component to the highest
    gradient component. Concavity makes the line derivative monotone.
    Evaluate its sign via two log gradients, including boundary points;
    this avoids overflow and supports reactivation of a zero weight.
    """
    i=int(np.argmax(log_grad))
    active=np.flatnonzero(weights>0)
    j=int(active[np.argmin(log_grad[active])])
    if i==j or log_grad[i]<=log_grad[j]:
        return weights
    mass=float(weights[i]+weights[j])
    old=float(weights[i])
    others=weights.copy()
    others[i]=others[j]=0.
    background=np.logaddexp.reduce(components+_log_weights(others)[None,:],axis=1)
    left,right=components[:,i],components[:,j]
    def derivative(t):
        a=math.log(t) if t>0 else -math.inf
        b=math.log(mass-t) if t<mass else -math.inf
        logs=np.logaddexp(background,np.logaddexp(a+left,b+right))
        return float(np.logaddexp.reduce(left-logs)-np.logaddexp.reduce(right-logs))
    if derivative(mass)>=0:
        best=mass
    else:
        lo,hi=old,mass
        # Binary64 line solution. Stop at adjacent representable endpoints.
        for _ in range(64):
            mid=lo+(hi-lo)/2
            if mid==lo or mid==hi:
                break
            if derivative(mid)>0:
                lo=mid
            else:
                hi=mid
        best=lo+(hi-lo)/2
    candidate=weights.copy()
    candidate[i]=best
    candidate[j]=mass-best
    candidate/=candidate.sum()
    return candidate


def _small_step_objective_delta(components,weights,candidate,logs):
    """Resolve cancellation in a rejected near-flat mixture step.

    For each row, log(new_mix/old_mix) = log1p(sum_j (v_j-w_j)*a_j/old_mix).
    Keep the signed contributions in relative probability space rather than
    subtracting large negative logarithms. Restrict this retry to small,
    finite row-wise relative changes; other steps retain the original guard.
    """
    delta=candidate-weights
    active=delta!=0.
    if not active.any():
        return 0.
    with np.errstate(over="ignore",under="ignore",invalid="ignore"):
        terms=np.exp(components[:,active]+np.log(np.abs(delta[active]))[None,:]
                     -logs[:,None])
    # A bound on the sum of absolute contributions excludes cancellation
    # near -1 and excludes large transfers from this numerical retry.
    if not np.isfinite(terms).all() or np.any(terms.sum(axis=1)>.25):
        return None
    relative=np.sum(terms*np.sign(delta[active])[None,:],axis=1)
    return math.fsum(np.log1p(relative))


def fit(logp,lognoise,noise,*,max_iterations=DEFAULT_MAX_ITERATIONS,
        tolerance=DEFAULT_TOLERANCE):
    """EM plus safeguarded mass-transfer MLE with fixed noise.

    Every component emits a normalized length-conditioned distribution on
    every pair (noise on infeasible lengths), so all components stay in
    the simplex.  The empty assembly has no parameters and scores pure
    noise; no sampled pairs leaves uniform weights with zero total.
    """
    if type(max_iterations) is not int or max_iterations<1:
        raise ValueError("invalid iteration budget")
    if not 0<tolerance<1:
        raise ValueError("invalid optimality tolerance")
    logp,lognoise=_checked(logp,lognoise,noise)
    rows,count=logp.shape
    if not count:
        total=float(np.asarray(lognoise).sum())
        return {"status":"no_components","weights":[],
                "log_likelihood":total,
                "mean_log_likelihood":total/rows if rows else 0.,
                "gradient_gap_upper_bound_nats":0.,
                "mean_gap_upper_bound_nats":0.,"iterations":0,
                "converged":True,"support_size":0,"max_weight":0.,
                "weight_entropy":0.,"effective_components":0.}
    if not rows:
        weights=np.full(count,1./count)
        return {"status":"no_reads","weights":weights.tolist(),
                "log_likelihood":0.,"mean_log_likelihood":0.,
                "gradient_gap_upper_bound_nats":0.,
                "mean_gap_upper_bound_nats":0.,"iterations":0,
                "converged":True,"support_size":count,"max_weight":1./count,
                "weight_entropy":float(math.log(count)) if count else 0.,
                "effective_components":float(count)}
    weights=np.full(count,1./count)
    components=_mixed_components(logp,lognoise,noise)
    converged=False
    iterations=0
    exchanges=0
    warm_start=True
    # Fast EM warm start. Thereafter exact one-dimensional pairwise
    # exchanges can remove inactive components and reactivate zero weights.
    # Both steps optimize the identical fixed-noise model.
    log_grad,logs=_log_gradient(components,weights)
    for iterations in range(1,max_iterations+1):
        gap=_gap_from_log_gradient(log_grad,weights)
        if gap<=tolerance:
            converged=True
            break
        if warm_start and iterations<=32:
            # EM for the equivalent mixture whose component includes noise.
            # Responsibilities normalized in log space, no overflow.
            update=np.logaddexp.reduce(components+_log_weights(weights)[None,:]-logs[:,None],axis=0)
            candidate=np.exp(update-math.log(rows))
            candidate/=candidate.sum()
        else:
            candidate=_exchange(components,weights,log_grad)
            exchanges+=1
        new_grad,new_logs=_log_gradient(components,candidate)
        # Compare changes before summing: two large negative totals can
        # round differently even when the row-wise objective is unchanged.
        # A rejected EM step should try a safeguarded exchange, not end
        # the fit with an unnecessarily large simplex gap.
        change=math.fsum(new_logs-logs)
        if change<-1e-10:
            if warm_start and iterations<=32:
                warm_start=False
                continue
            stable=_small_step_objective_delta(components,weights,candidate,logs)
            if stable is None or stable<-1e-10:
                break
        if np.array_equal(candidate,weights):
            if warm_start and iterations<=32:
                warm_start=False
                continue
            break
        weights,log_grad,logs=candidate,new_grad,new_logs
    total=float(logs.sum())
    gap=_gap_from_log_gradient(log_grad,weights)
    converged=gap<=tolerance
    positive=weights[weights>0]
    entropy=float(-(positive*np.log(positive)).sum()) if len(positive) else 0.
    return {"status":"fitted","weights":weights.tolist(),
            "log_likelihood":total,
            "mean_log_likelihood":total/rows if rows else 0.,
            "gradient_gap_upper_bound_nats":gap if math.isfinite(gap) else None,
            "mean_gap_upper_bound_nats":gap/rows if math.isfinite(gap) else None,
            "iterations":iterations,"exchange_steps":exchanges,"converged":converged,
            "optimum_status":"certified_to_tolerance" if converged else "uncertified",
            "support_size":int((weights>1e-8).sum()),
            "max_weight":float(weights.max()) if count else 0.,
            "weight_entropy":entropy,
            "effective_components":float(math.exp(entropy))}


def _fit_summary(result):
    return {k:v for k,v in result.items() if k!="weights"}


def cross_fit(logp,lognoise,noise,*,folds=DEFAULT_FOLDS,
              max_iterations=DEFAULT_MAX_ITERATIONS,tolerance=DEFAULT_TOLERANCE):
    """Round-robin cross-fitted log likelihood, or None if too small.

    Each held-out pair is scored exactly once by weights fitted without
    its fold.  This is the honest out-of-sample counterpart of the
    in-sample fitted maximum, which is optimistic by construction.  Folds
    whose training pairs admit no component still fit normalized weights
    (every component falls back to noise there), so held-out scoring is
    always on the simplex.
    """
    logp,lognoise=_checked(logp,lognoise,noise)
    rows=logp.shape[0]
    if type(folds) is not int or folds<1:
        raise ValueError("invalid fold count")
    if rows<2 or folds==1:
        return None
    count=min(folds,rows)
    assignment=np.arange(rows)%count
    total=0.
    per_fold=[]
    for fold in range(count):
        held=assignment==fold
        trained=fit(logp[~held],lognoise[~held],noise,
                    max_iterations=max_iterations,tolerance=tolerance)
        weights=np.asarray(trained["weights"])
        score=log_likelihood(logp[held],lognoise[held],noise,weights)
        total+=score
        per_fold.append({"fold":fold,"held_out_pairs":int(held.sum()),
                         "held_out_log_likelihood":score,
                         "mean_held_out_log_likelihood":score/held.sum(),
                         "fit":_fit_summary(trained)})
    return {"score_kind":"held_out_cross_fitted","folds":count,
            "assignment":"round-robin by sampled pair order",
            "total_held_out_log_likelihood":total,
            "mean_held_out_log_likelihood":total/rows,
            "all_training_fits_converged":all(x["fit"]["converged"] for x in per_fold),
            "per_fold":per_fold}


def evaluate(contigs,pairs,cfg=Config(),*,cell_budget=DEFAULT_CELL_BUDGET,
             max_matrix_entries=DEFAULT_MAX_MATRIX_ENTRIES,
             folds=DEFAULT_FOLDS,max_iterations=DEFAULT_MAX_ITERATIONS,
             tolerance=DEFAULT_TOLERANCE):
    """Fit abundance weights and report the certified gap and cross-fit."""
    seqs,logp,lognoise,work,feasible=marginal_matrix(
        contigs,pairs,cfg,cell_budget=cell_budget,
        max_matrix_entries=max_matrix_entries)
    fitted=fit(logp,lognoise,cfg.noise,max_iterations=max_iterations,
               tolerance=tolerance)
    uniform=(np.full(logp.shape[1],1./logp.shape[1])
             if logp.shape[1] else np.empty(0))
    uniform_total=(log_likelihood(logp,lognoise,cfg.noise,uniform)
                   if logp.shape[0] and logp.shape[1] else
                   0. if logp.shape[1] else None)
    held=cross_fit(logp,lognoise,cfg.noise,folds=folds,
                   max_iterations=max_iterations,tolerance=tolerance)
    report={"schema":SCHEMA,"model":MODEL,"config":asdict(cfg),
            "pairs":logp.shape[0],"components":logp.shape[1],
            "components_with_feasible_pair":int((feasible>0).sum()),
            "always_infeasible_components":int((feasible==0).sum()),
            "feasible_pair_counts":feasible.tolist(),
            "charged_cells":work,"cell_budget":cell_budget,
            "matrix_entries":int(logp.size),
            "max_matrix_entries":max_matrix_entries,
            "noise":cfg.noise,"noise_fitted":False,
            "score_kind":"in_sample_fitted",
            "optimum_log_likelihood_interval_nats":(
                [fitted["log_likelihood"],fitted["log_likelihood"]+fitted["gradient_gap_upper_bound_nats"]]
                if fitted["gradient_gap_upper_bound_nats"] is not None and logp.shape[0]
                else None),
            "frozen_prior_comparison":"not_computed_not_comparable",
            "fitted":_fit_summary(fitted),
            "uniform_same_model_mean_log_likelihood":uniform_total/logp.shape[0]
            if uniform_total is not None and logp.shape[0] else None,
            "mle_gain_over_uniform_same_model_nats":(
                fitted["log_likelihood"]-uniform_total
                if uniform_total is not None else None),
            "cross_fitted":held,
            "optimism_vs_cross_fitted_nats":(
                fitted["log_likelihood"]-held["total_held_out_log_likelihood"]
                if held else None),
            "qualification_claim":False}
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("assembly","reads1","reads2"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--max-pairs",type=int,default=30)
    parser.add_argument("--cell-budget",type=int,default=DEFAULT_CELL_BUDGET)
    parser.add_argument("--max-matrix-entries",type=int,
                        default=DEFAULT_MAX_MATRIX_ENTRIES)
    parser.add_argument("--folds",type=int,default=DEFAULT_FOLDS)
    parser.add_argument("--max-iterations",type=int,default=DEFAULT_MAX_ITERATIONS)
    parser.add_argument("--tolerance",type=float,default=DEFAULT_TOLERANCE)
    args=parser.parse_args()
    cfg=replace(Config(),max_pairs=args.max_pairs)
    pairs,total=original_pair_sample(args.reads1,args.reads2,cfg.max_pairs)
    report=evaluate(bounded_fasta(args.assembly,cfg.max_assembly_bases),pairs,cfg,
                    cell_budget=args.cell_budget,
                    max_matrix_entries=args.max_matrix_entries,
                    folds=args.folds,max_iterations=args.max_iterations,
                    tolerance=args.tolerance)
    report["original_pairs"]=total
    print(json.dumps(report,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
