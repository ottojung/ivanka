"""Experimental exact fixed-prior paired-read likelihood via range sums.

Same finite substitution-only model as the frozen oracle; no fitted priors,
production metric changes, or qualification implications. Bounded work and
log-space summation avoid fragment enumeration and linear-space underflow.
"""
import argparse
from dataclasses import asdict, replace
import json
import math

import numpy as np

from benchmarks.read_metrics_oracle import (
    AMBIGUOUS, DNA, CandidateBudgetExceeded, Config, bounded_fasta, canonical,
    fragment_count, logadd, original_pair_sample, rc, seeded_pair_stats, trim_adapter,
)

SCHEMA = "read-metrics-exact-factorized-experimental-v1"
DEFAULT_CELL_BUDGET = 200_000_000
ENCODING = bytes.maketrans(b"ACGTN", bytes(range(5)))


def emission_windows(oriented, read, quality):
    """Log emission of a read at every full-length start, with oracle Q rules."""
    encoded = np.frombuffer(oriented.encode("ascii").translate(ENCODING), dtype=np.uint8)
    n = len(oriented)-len(read)+1
    if n <= 0:
        return np.empty(0, dtype=float)
    values = np.zeros(n, dtype=float)
    for i,(base,q) in enumerate(zip(read,quality,strict=True)):
        if base == "N":
            continue
        e = 10**(-max(2,min(60,ord(q)-33))/10)
        lookup = np.full(5, math.log(e/3))
        lookup["ACGT".index(base)] = math.log1p(-e)
        lookup[4] = -math.log(4)
        values += lookup[encoded[i:i+n]]
    return values


def forward_log_windows(values, width):
    """log(sum(exp(values[i:i+width]))) for all i, including truncated tails.

    Blocks have width entries. A full window is either an aligned block or
    the disjoint suffix and prefix of two adjacent blocks. Padding with
    -infinity preserves the tail sum. No difference of nearly equal sums.
    """
    n = len(values)
    if type(width) is not int or not 1 <= width <= n:
        raise ValueError("invalid log-window width")
    # One extra block makes every tail window addressable.
    padded = np.full(((n+width-1)//width+1)*width, -math.inf)
    padded[:n] = values
    blocks = padded.reshape(-1,width)
    prefix = np.logaddexp.accumulate(blocks,axis=1).ravel()
    suffix = np.logaddexp.accumulate(blocks[:,::-1],axis=1)[:,::-1].ravel()
    out = suffix[:n].copy()
    indices = np.arange(n)
    split = indices[indices%width != 0]
    out[split] = np.logaddexp(out[split], prefix[split+width-1])
    return out


def oriented_log_sum(seq,left,right,cfg):
    a,aq=left
    b,bq=right
    lo=max(len(a),len(b),cfg.insert_min)
    hi=min(len(seq),cfg.insert_max)
    if hi < lo:
        return -math.inf
    # Reverse-complementing observed and expected together preserves emission;
    # quality order must reverse as well.
    starts=emission_windows(seq,a,aq)
    ends=emission_windows(seq,rc(b),bq[::-1])
    windows=forward_log_windows(ends,hi-lo+1)
    n=len(seq)-lo+1
    offset=lo-len(b)
    return float(np.logaddexp.reduce(starts[:n]+windows[offset:offset+n]))


def exact_pair_nll(contigs,left,right,cfg,counts):
    """Return the untruncated marginal in the existing uniform viable prior."""
    log_noise=-sum(c!="N" for c in left[0]+right[0])*math.log(4)
    viable=sum(n>0 for n in counts)
    if not viable:
        return -log_noise
    total=-math.inf
    for seq,n in zip(contigs,counts,strict=True):
        if not n:
            continue
        score=logadd(oriented_log_sum(seq,left,right,cfg),
                     oriented_log_sum(rc(seq),left,right,cfg))
        total=logadd(total,score-math.log(2*n*viable))
    return max(0.,-logadd(math.log1p(-cfg.noise)+total,math.log(cfg.noise)+log_noise))


def evaluate(contigs,pairs,cfg=Config(),*,cell_budget=DEFAULT_CELL_BUDGET,compare_seeded=True):
    """Compare the exact and seeded NLL on the same complete sampled pairs.

    Charge two orientations for each viable contig, including all read-window
    emission cells and range aggregation. A budget failure invalidates that
    metric for the entire sample, not merely its expensive suffix.
    """
    if type(cell_budget) is not int or cell_budget < 0:
        raise ValueError("invalid exact likelihood cell budget")
    seqs=set()
    bases=0
    for seq in contigs:
        seq=seq.upper().translate(AMBIGUOUS)
        bases+=len(seq)
        if bases>cfg.max_assembly_bases or set(seq)-(DNA|{"N"}):
            raise ValueError("invalid assembly or assembly base budget exceeded")
        if seq:
            seqs.add(canonical(seq))
    seqs=sorted(seqs)
    n=work=0
    exact=seeded=0.
    exact_available=True
    if type(compare_seeded) is not bool:
        raise ValueError("invalid seeded-comparison option")
    seeded_available=compare_seeded
    remaining=[cfg.seeded_candidate_budget]
    max_gap=0.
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
        counts=[fragment_count(s,a,b,cfg) for s in seqs]
        if exact_available:
            work+=2*sum((len(s)-a+1)*a+(len(s)-b+1)*b+len(s)
                        for s,c in zip(seqs,counts,strict=True) if c)
            if work>cell_budget:
                exact_available=False
            else:
                x=exact_pair_nll(seqs,left,right,cfg,counts)
                exact+=x
        if seeded_available:
            try:
                y,_=seeded_pair_stats(seqs,left,right,cfg,counts,remaining)
                seeded+=y
            except CandidateBudgetExceeded:
                seeded_available=False
        if exact_available and seeded_available:
            if y < x-1e-8:
                raise ValueError("seeded loss smaller than exact marginal loss")
            max_gap=max(max_gap,y-x)
    valid=n>0 and exact_available and seeded_available
    return {"schema":SCHEMA,"config":asdict(cfg),"pairs":n,"components":len(seqs),
            "cell_budget":cell_budget,"charged_cells":work,
            "exact_status":"budget_exceeded" if not exact_available else "measured" if n else "no_reads",
            "seeded_status":("not_requested" if not compare_seeded else
                             "budget_exceeded" if not seeded_available else "measured" if n else "no_reads"),
            "exact_mean_pair_nll":exact/n if n and exact_available else None,
            "seeded_mean_pair_nll_upper_bound":seeded/n if n and seeded_available else None,
            "mean_seed_truncation_gap":max(0.,(seeded-exact)/n) if valid else None,
            "max_pair_seed_truncation_gap":max_gap if valid else None,
            "qualification_claim":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("assembly","reads1","reads2"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--max-pairs",type=int,default=30)
    p.add_argument("--cell-budget",type=int,default=DEFAULT_CELL_BUDGET)
    a=p.parse_args()
    cfg=replace(Config(),max_pairs=a.max_pairs)
    pairs,total=original_pair_sample(a.reads1,a.reads2,cfg.max_pairs)
    result=evaluate(bounded_fasta(a.assembly,cfg.max_assembly_bases),pairs,cfg,
                    cell_budget=a.cell_budget)
    print(json.dumps({**result,"original_pairs":total},sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
