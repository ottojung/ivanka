"""Exact placement-work admission without calculating a discarded prefix.

The pinned likelihood evaluator charges work up to and including the first
pair exceeding the cell budget. That charge depends only on lengths after
adapter trimming and deduplicated contigs, not on the placement scores.
A refusal can therefore be proved without evaluating any likelihood cells.
The two arithmetic routes intentionally differ: one uses the frozen
fragment-count helper, the other uses a length histogram and feasibility.
"""
from collections import Counter
from dataclasses import asdict
from itertools import islice

from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks import read_metrics_exact_grouped as grouped
from benchmarks.read_metrics_oracle import DNA, fragment_count, trim_adapter


def pair_lengths(pairs,cfg):
    pairs=list(islice(pairs,cfg.max_pairs+1))
    if len(pairs)>cfg.max_pairs:
        raise ValueError("pair budget exceeded")
    lengths=[]
    for left,right in pairs:
        for seq,qual in (left,right):
            if (not seq or len(seq)!=len(qual) or set(seq)-(DNA|{"N"})
                    or any(not 33<=ord(q)<=126 for q in qual)):
                raise ValueError("invalid paired read")
        lengths.append(tuple(len(trim_adapter(mate,cfg.adapter_trim_min)[0])
                             for mate in (left,right)))
    return pairs,lengths


def plan(assembly,lengths,cfg,budget,*,histogram=False):
    """Return normalized component count, first crossing charge, refusal.

    Includes the entire validated sample in the resulting refusal proof,
    not only the prefix used for the accounting charge.
    """
    if type(budget) is not int or budget<0:
        raise ValueError("invalid exact likelihood cell budget")
    seqs=grouped.normalize(assembly,cfg)
    bins=Counter(map(len,seqs))
    memo={}
    work=0
    for a,b in lengths:
        key=(a,b)
        if key not in memo:
            if histogram:
                # A contig is feasible iff its length and insert_max both
                # reach the minimum allowed fragment. Collect sum of lengths
                # and number of distinct components above this threshold.
                lo=max(a,b,cfg.insert_min)
                if lo>cfg.insert_max:
                    charge=0
                else:
                    count=sum(n for length,n in bins.items() if length>=lo)
                    total=sum(length*n for length,n in bins.items() if length>=lo)
                    charge=2*((a+b+1)*total+(a+b-a*a-b*b)*count)
            else:
                charge=2*sum((len(s)-a+1)*a+(len(s)-b+1)*b+len(s)
                             for s in seqs if fragment_count(s,a,b,cfg))
            memo[key]=charge
        work+=memo[key]
        if work>budget:
            return len(seqs),work,True
    return len(seqs),work,False


def refusal(cfg,budget,pairs,components,charge):
    return {"schema":scalar.SCHEMA,"config":asdict(cfg),"pairs":pairs,
            "components":components,"cell_budget":budget,"charged_cells":charge,
            "exact_status":"budget_exceeded","seeded_status":"not_requested",
            "exact_mean_pair_nll":None,"seeded_mean_pair_nll_upper_bound":None,
            "mean_seed_truncation_gap":None,"max_pair_seed_truncation_gap":None,
            "qualification_claim":False}


def evaluate_many(assemblies,pairs,cfg,*,budgets,shared=False):
    """Run exact science only for complete samples that fit their budget.

    Check the charge of every completed evaluator result against the
    preflight arithmetic. Do not use a lower sample size or a numeric
    approximation when a budget is exceeded.
    """
    assemblies=list(islice(assemblies,grouped.MAX_ASSEMBLIES+1))
    budgets=list(islice(budgets,grouped.MAX_ASSEMBLIES+1))
    if len(assemblies)>grouped.MAX_ASSEMBLIES or len(assemblies)!=len(budgets):
        raise ValueError("invalid exact budget group")
    pairs,lengths=pair_lengths(pairs,cfg)
    results=[None]*len(assemblies)
    pending=[]
    expected={}
    for i,(assembly,budget) in enumerate(zip(assemblies,budgets,strict=True)):
        components,charge,refused=plan(assembly,lengths,cfg,budget,histogram=shared)
        if refused:
            results[i]=refusal(cfg,budget,len(pairs),components,charge)
        else:
            pending.append(i)
            expected[i]=(components,charge)
    if shared and len(pending)>1:
        measured=grouped.evaluate_many((assemblies[i] for i in pending),pairs,cfg,
                                       budgets=(budgets[i] for i in pending),emission_reuse=True)
    else:
        measured=[scalar.evaluate(assemblies[i],pairs,cfg,cell_budget=budgets[i],
                                  compare_seeded=False) for i in pending]
    for i,r in zip(pending,measured,strict=True):
        if ((r["components"],r["charged_cells"])!=expected[i]
                or r["exact_status"]!=("measured" if pairs else "no_reads")):
            raise ValueError("exact evaluator disagrees with work preflight")
        results[i]=r
    return results
