"""Experimental full-marginal reuse across same-input consensus stages.

The scalar factorized evaluator remains the authoritative implementation.
This module preserves its exact per-pair computation and binary64 reduction
order while sharing only identical unnormalized component placement sums.
The original charged-cell budget is per stage, not the physical work saved
by reuse. No seeded calculation or approximation is performed.
"""
from dataclasses import asdict
import math

from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, Config, canonical, fragment_count, logadd, rc, trim_adapter,
)

MAX_ASSEMBLIES=64


def normalize(contigs,cfg):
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


def pair_nll(seqs,counts,left,right,cfg,components,component=None):
    log_noise=-sum(c!="N" for c in left[0]+right[0])*math.log(4)
    viable=sum(n>0 for n in counts)
    if not viable:
        return -log_noise
    total=-math.inf
    for seq,n in zip(seqs,counts,strict=True):
        if not n:
            continue
        if seq not in components:
            components[seq]=(component(seq) if component is not None else
                logadd(scalar.oriented_log_sum(seq,left,right,cfg),
                       scalar.oriented_log_sum(rc(seq),left,right,cfg)))
        total=logadd(total,components[seq]-math.log(2*n*viable))
    return max(0.,-logadd(math.log1p(-cfg.noise)+total,math.log(cfg.noise)+log_noise))


def evaluate_many(assemblies,pairs,cfg=Config(),*,budgets=None,emission_reuse=False,native_kernel=None):
    """List of exact-only scalar reports, with shared per-pair component sums.

    Keep at most one pair's scalar component sums; no pairs-by-contigs
    matrix. The input assemblies and their budgets remain distinct.
    Optional emission reuse preserves the exact ordered additions and
    shares read-dependent tables and encoded contigs.
    """
    from itertools import islice
    assemblies=list(islice(assemblies,MAX_ASSEMBLIES+1))
    if len(assemblies)>MAX_ASSEMBLIES:
        raise ValueError("grouped exact assembly count exceeded")
    if budgets is None:
        budgets=[scalar.DEFAULT_CELL_BUDGET]*len(assemblies)
    else:
        budgets=list(islice(budgets,MAX_ASSEMBLIES+1))
    if len(budgets)!=len(assemblies) or any(type(b) is not int or b<0 for b in budgets):
        raise ValueError("invalid grouped exact likelihood budgets")
    seqs=[normalize(assembly,cfg) for assembly in assemblies]
    encoded={}
    if native_kernel is not None and not emission_reuse:
        raise ValueError("native emission requires table reuse")
    if emission_reuse:
        from benchmarks import read_metrics_exact_emissions as emissions
        for seq in {s for assembly in seqs for s in assembly}:
            encoded[seq]=(emissions.encode(seq),emissions.encode(rc(seq)))
    # Use the same scalar accumulation order, never sum across pairs
    # in NumPy or normalize a component before the original reduction.
    states=[{"work":0,"total":0.,"available":True} for _ in assemblies]
    n=0
    for left,right in pairs:
        if n>=cfg.max_pairs:
            raise ValueError("pair budget exceeded")
        for seq,qual in (left,right):
            if (not seq or len(seq)!=len(qual) or set(seq)-(DNA|{"N"})
                    or any(not 33<=ord(q)<=126 for q in qual)):
                raise ValueError("invalid paired read")
        left,right=(trim_adapter(x,cfg.adapter_trim_min) for x in (left,right))
        n+=1
        a,b=len(left[0]),len(right[0])
        counts_by_seq={}
        components={}
        component=None
        if emission_reuse:
            pair=emissions.Pair(left,right,cfg,kernel=native_kernel or emissions.windows)
            def component(seq,pair=pair):
                return pair.component(encoded[seq])
        for assembly,state,budget in zip(seqs,states,budgets,strict=True):
            if not state["available"]:
                continue
            counts=[]
            for seq in assembly:
                if seq not in counts_by_seq:
                    counts_by_seq[seq]=fragment_count(seq,a,b,cfg)
                counts.append(counts_by_seq[seq])
            state["work"]+=2*sum((len(s)-a+1)*a+(len(s)-b+1)*b+len(s)
                                for s,c in zip(assembly,counts,strict=True) if c)
            if state["work"]>budget:
                state["available"]=False
                continue
            state["total"]+=pair_nll(assembly,counts,left,right,cfg,components,component)
    return [{"schema":scalar.SCHEMA,"config":asdict(cfg),"pairs":n,
             "components":len(assembly),"cell_budget":budget,
             "charged_cells":state["work"],
             "exact_status":"budget_exceeded" if not state["available"] else
                            "measured" if n else "no_reads",
             "seeded_status":"not_requested",
             "exact_mean_pair_nll":state["total"]/n if n and state["available"] else None,
             "seeded_mean_pair_nll_upper_bound":None,
             "mean_seed_truncation_gap":None,"max_pair_seed_truncation_gap":None,
             "qualification_claim":False}
            for assembly,state,budget in zip(seqs,states,budgets,strict=True)]
