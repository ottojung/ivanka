"""Experimental factorized contig-abundance and insert-bin likelihood.

For each observed pair of read lengths, choose a contig and insert bin
independently; then a feasible inward fragment within that component uniformly.
An infeasible component emits independent uniform calls. The fixed noise
component remains separate. Hold out original pairs when fitting both priors.
Seed-truncated placement sums give an NLL upper bound at fitted parameters.
"""
import argparse
from bisect import bisect_left
from dataclasses import asdict, replace
import json
import math

import numpy as np

from benchmarks.read_metrics_crossfit import noise_log_probability
from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, CandidateBudgetExceeded, Config, bounded_fasta, canonical,
    emission, fragment_count, logadd, original_pair_sample, rc, seed_starts,
    trim_adapter,
)

SCHEMA = "read-metrics-insert-crossfit-experimental-v1"
BIN_COUNT = 6
MAX_CONTIGS = 128
MAX_CELLS = 768000
FOLDS = 2


def insert_bins(cfg):
    """Partition the configured inclusive range into near-equal fixed bins."""
    size = cfg.insert_max-cfg.insert_min+1
    n = min(BIN_COUNT, size)
    return [(cfg.insert_min+i*size//n, cfg.insert_min+(i+1)*size//n-1)
            for i in range(n)]


def component_bins(seq, left, right, cfg, bins, remaining):
    """Enumerate seeded placements once; normalize each bin independently."""
    a, aq = left
    b, bq = right
    counts = [fragment_count(seq,len(a),len(b),
                             replace(cfg,insert_min=lo,insert_max=hi)) for lo,hi in bins]
    accum = [-math.inf]*len(bins)
    if not any(counts):
        return [noise_log_probability(left,right)]*len(bins)
    highs = [hi for _,hi in bins]
    for oriented in (seq,rc(seq)):
        starts = seed_starts(oriented,a,cfg.seed_blocks,remaining)
        ends = seed_starts(oriented,rc(b),cfg.seed_blocks,remaining)
        right_scores = {}
        for start in starts:
            lo = max(start,start+len(a)-len(b),start+cfg.insert_min-len(b))
            hi = start+cfg.insert_max-len(b)
            j = bisect_left(ends,lo)
            if j == len(ends) or ends[j] > hi:
                continue
            first = emission(a,aq,oriented[start:start+len(a)])
            while j < len(ends) and ends[j] <= hi:
                remaining[0] -= 1
                if remaining[0] < 0:
                    raise CandidateBudgetExceeded
                end = ends[j]
                if end not in right_scores:
                    right_scores[end] = emission(b,bq,rc(oriented[end:end+len(b)]))
                insert = end+len(b)-start
                idx = bisect_left(highs,insert)
                if idx >= len(bins) or not bins[idx][0] <= insert <= bins[idx][1] or not counts[idx]:
                    raise ValueError("invalid fragment bin")
                accum[idx] = logadd(accum[idx],first+right_scores[end])
                j += 1
    noise = noise_log_probability(left,right)
    return [value-math.log(2*n) if n else noise for value,n in zip(accum,counts,strict=True)]


def component_matrix(contigs,pairs,cfg,bins):
    unique,bases = set(),0
    for seq in contigs:
        seq=seq.upper().translate(AMBIGUOUS)
        bases+=len(seq)
        if bases>cfg.max_assembly_bases or set(seq)-(DNA|{"N"}):
            raise ValueError("invalid assembly or assembly base budget exceeded")
        if seq:
            unique.add(canonical(seq))
    if len(unique)>MAX_CONTIGS:
        raise CandidateBudgetExceeded
    seqs=sorted(unique)
    rows,noise=[],[]
    remaining=[cfg.seeded_candidate_budget]
    for left,right in pairs:
        if len(noise)>=cfg.max_pairs:
            raise ValueError("pair budget exceeded")
        if (len(noise)+1)*len(seqs)*len(bins)>MAX_CELLS:
            raise CandidateBudgetExceeded
        for seq,qual in (left,right):
            if (not seq or len(seq)!=len(qual) or set(seq)-(DNA|{"N"})
                    or any(not 33<=ord(q)<=126 for q in qual)):
                raise ValueError("invalid paired read")
        left,right=(trim_adapter(x,cfg.adapter_trim_min) for x in (left,right))
        noise.append(noise_log_probability(left,right))
        rows.append([component_bins(s,left,right,cfg,bins,remaining) for s in seqs])
    return (np.asarray(rows,dtype=float).reshape(len(noise),len(seqs),len(bins)),
            np.asarray(noise,dtype=float))


def log_mixture(matrix,noise,contig_weights,bin_weights,noise_fraction):
    weighted=(matrix+np.log(contig_weights)[None,:,None]
              +np.log(bin_weights)[None,None,:]+math.log1p(-noise_fraction))
    baseline=noise+math.log(noise_fraction)
    maximum=np.maximum(weighted.max(axis=(1,2)),baseline)
    shifted=np.exp(weighted-maximum[:,None,None])
    sums=shifted.sum(axis=(1,2))+np.exp(baseline-maximum)
    logs=maximum+np.log(sums)
    return logs,np.exp(weighted-logs[:,None,None])


def fit(matrix,noise,noise_fraction,*,fit_bins=True,pseudocount=1.,
        max_iterations=100,tolerance=1e-8):
    """MAP EM under independent symmetric Dirichlet priors (alpha=2)."""
    _,k,b=matrix.shape
    if not k or not b or not (pseudocount>0 and max_iterations>=1 and tolerance>0):
        raise ValueError("invalid joint fitting parameters")
    w,v=np.full(k,1/k),np.full(b,1/b)
    for i in range(1,max_iterations+1):
        _,resp=log_mixture(matrix,noise,w,v,noise_fraction)
        counts=resp.sum(axis=(0,2))+pseudocount
        next_w=counts/counts.sum()
        next_v=v
        if fit_bins:
            counts=resp.sum(axis=(0,1))+pseudocount
            next_v=counts/counts.sum()
        delta=max(np.max(np.abs(next_w-w)),np.max(np.abs(next_v-v)))
        w,v=next_w,next_v
        if delta<=tolerance:
            return w,v,i,True
    return w,v,max_iterations,False


def crossfit(matrix,noise,noise_fraction):
    n,k,b=matrix.shape
    if len(noise)!=n or not b:
        raise ValueError("inconsistent mixture dimensions")
    keys=("uniform_nll_upper_bound","abundance_only_heldout_nll_upper_bound",
          "joint_heldout_nll_upper_bound")
    result={"pairs":n,"components":k,"bins":b}
    if n<FOLDS:
        return {**result,"status":"insufficient_pairs",**dict.fromkeys(keys)}
    if not k:
        return {**result,"status":"measured",**dict.fromkeys(keys,float(-noise.mean())),"folds":[]}
    w,v=np.full(k,1/k),np.full(b,1/b)
    base,_=log_mixture(matrix,noise,w,v,noise_fraction)
    total_ab,total_joint=0.,0.
    folds=[]
    for i in range(FOLDS):
        heldout=np.arange(n)%FOLDS==i
        train=~heldout
        info={"train_pairs":int(train.sum()),"heldout_pairs":int(heldout.sum())}
        for use_bins,label in ((False,"abundance_only"),(True,"joint")):
            fw,fv,iterations,converged=fit(matrix[train],noise[train],noise_fraction,fit_bins=use_bins)
            logs,_=log_mixture(matrix[heldout],noise[heldout],fw,fv,noise_fraction)
            loss=max(0.,float(-logs.sum()))
            info[label]={"iterations":iterations,"converged":converged,
                         "heldout_nll_upper_bound":loss/int(heldout.sum()),
                         "bin_weights":fv.tolist()}
            if use_bins:
                total_joint+=loss
            else:
                total_ab+=loss
        folds.append(info)
    return {**result,"status":"measured","uniform_nll_upper_bound":max(0.,float(-base.mean())),
            "abundance_only_heldout_nll_upper_bound":total_ab/n,
            "joint_heldout_nll_upper_bound":total_joint/n,"folds":folds}


def evaluate(contigs,pairs,cfg=None):
    cfg=cfg or Config()
    bins=insert_bins(cfg)
    try:
        matrix,noise=component_matrix(contigs,pairs,cfg,bins)
        result=crossfit(matrix,noise,cfg.noise)
    except CandidateBudgetExceeded:
        result={"status":"budget_exceeded","uniform_nll_upper_bound":None,
                "abundance_only_heldout_nll_upper_bound":None,"joint_heldout_nll_upper_bound":None}
    return {"schema":SCHEMA,"config":asdict(cfg),"insert_bins":[list(b) for b in bins],**result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("assembly","reads1","reads2"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--max-pairs",type=int,default=500)
    a=p.parse_args()
    cfg=replace(Config(),max_pairs=a.max_pairs)
    pairs,total=original_pair_sample(a.reads1,a.reads2,cfg.max_pairs)
    result=evaluate(bounded_fasta(a.assembly,cfg.max_assembly_bases),pairs,cfg)
    print(json.dumps({**result,"original_pairs":total},sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
