"""Full component marginals with lossless sharing across same-sample stages.

This is an alternative readback of the pinned scalar abundance model.
Only identical contig/pair placement sums are reused; every viable
fragment, orientation and base emission remains in the sum. Per-stage
work and matrix budgets are unchanged. Batches bound simultaneous dense
matrix storage, while each result preserves its original component order.
"""
from itertools import islice
import math

import numpy as np

from benchmarks import read_metrics_abundance_mle as model
from benchmarks import read_metrics_exact_budget as budget
from benchmarks import read_metrics_exact_emissions as emission
from benchmarks import read_metrics_exact_grouped as grouped
from benchmarks.read_metrics_oracle import Config, fragment_count, rc, trim_adapter

MAX_GROUP_ENTRIES=2_000_000


def _batch_matrices(seqs,pairs,cfg,*,cell_budget):
    encoded={s:(emission.encode(s),emission.encode(rc(s)))
             for s in {s for assembly in seqs for s in assembly}}
    matrices=[np.empty((len(pairs),len(assembly)),dtype=float) for assembly in seqs]
    feasible=[np.zeros(len(assembly),dtype=int) for assembly in seqs]
    work=[0]*len(seqs)
    noise=[]
    for i,(left,right) in enumerate(pairs):
        left,right=(trim_adapter(x,cfg.adapter_trim_min) for x in (left,right))
        a,b=len(left[0]),len(right[0])
        lognoise=-sum(c!="N" for c in left[0]+right[0])*math.log(4)
        noise.append(lognoise)
        pair=emission.Pair(left,right,cfg)
        counts={}
        raw={}
        for j,assembly in enumerate(seqs):
            for k,seq in enumerate(assembly):
                if seq not in counts:
                    counts[seq]=fragment_count(seq,a,b,cfg)
                n=counts[seq]
                if not n:
                    matrices[j][i,k]=lognoise
                    continue
                work[j]+=2*((len(seq)-a+1)*a+(len(seq)-b+1)*b+len(seq))
                if work[j]>cell_budget:
                    raise ValueError("exact likelihood cell budget exceeded")
                if seq not in raw:
                    raw[seq]=pair.component(encoded[seq])
                matrices[j][i,k]=raw[seq]-math.log(2*n)
                feasible[j][k]+=1
    return [(assembly,logp,np.asarray(noise,dtype=float),charge,counts)
            for assembly,logp,charge,counts in zip(seqs,matrices,work,feasible,strict=True)]


def marginal_batches(assemblies,pairs,cfg=Config(),*,cell_budget=model.DEFAULT_CELL_BUDGET,
                     max_matrix_entries=model.DEFAULT_MAX_MATRIX_ENTRIES,
                     max_group_entries=MAX_GROUP_ENTRIES):
    """Yield each bounded batch's complete matrices in input order.

    Validate the full sample and preflight every stage before placement
    work. The caller should consume and release a batch before requesting
    the next. An oversized individual stage is refused, not truncated.
    """
    assemblies=list(islice(assemblies,grouped.MAX_ASSEMBLIES+1))
    if len(assemblies)>grouped.MAX_ASSEMBLIES:
        raise ValueError("grouped abundance assembly count exceeded")
    if (type(cell_budget) is not int or cell_budget<0
            or type(max_matrix_entries) is not int or max_matrix_entries<0
            or type(max_group_entries) is not int or max_group_entries<1):
        raise ValueError("invalid abundance matrix or work budget")
    pairs,lengths=budget.pair_lengths(pairs,cfg)
    # Normalize once; plan also validates input multiplicity before dedup.
    normalized=[]
    expected=[]
    for assembly in assemblies:
        assembly=tuple(assembly)
        count,charge,refused=budget.plan(assembly,lengths,cfg,cell_budget,histogram=True)
        if count*len(pairs)>min(max_matrix_entries,max_group_entries):
            raise ValueError("component marginal matrix budget exceeded")
        if refused:
            raise ValueError("exact likelihood cell budget exceeded")
        normalized.append(grouped.normalize(assembly,cfg))
        expected.append(charge)
    start=0
    while start<len(normalized):
        end=start
        size=0
        while end<len(normalized):
            next_size=len(normalized[end])*len(pairs)
            if end>start and size+next_size>max_group_entries:
                break
            size+=next_size
            end+=1
        batch=_batch_matrices(normalized[start:end],pairs,cfg,cell_budget=cell_budget)
        if [x[3] for x in batch]!=expected[start:end]:
            raise ValueError("grouped abundance work differs from preflight")
        yield batch
        del batch
        start=end


def fit_report(matrix,cfg,*,max_iterations,tolerance,folds):
    """Only fields needed for the public proof, with pinned solver/reductions."""
    seqs,logp,lognoise,work,feasible=matrix
    fitted=model.fit(logp,lognoise,cfg.noise,max_iterations=max_iterations,tolerance=tolerance)
    count=logp.shape[1]
    rows=logp.shape[0]
    uniform=(np.full(count,1./count) if count else np.empty(0))
    total=(model.log_likelihood(logp,lognoise,cfg.noise,uniform)
           if rows and count else 0. if count else None)
    held=model.cross_fit(logp,lognoise,cfg.noise,folds=folds,
                         max_iterations=max_iterations,tolerance=tolerance)
    return {"fitted":fitted,"uniform_same_model_mean_log_likelihood":(
        total/rows if total is not None and rows else None),"cross_fitted":held}
