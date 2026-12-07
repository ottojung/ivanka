"""Lossless read-emission table reuse for complete placement marginals.

Each read's quality-dependent lookup is built once, and oriented contigs
are encoded once. Bounded matrix accumulation preserves the scalar
evaluator's per-start sequence of binary64 additions. The fragment
range sum and final mixture reduction are unchanged.
"""
import math
import numpy as np

from benchmarks import read_metrics_exact_factorized as scalar
from benchmarks.read_metrics_oracle import rc, logadd

MAX_MATRIX_CELLS=1_048_576


def encode(seq):
    return np.frombuffer(seq.encode("ascii").translate(scalar.ENCODING),dtype=np.uint8)


def lookup(read,quality):
    table=np.zeros((len(read),5),dtype=float)
    for i,(base,q) in enumerate(zip(read,quality,strict=True)):
        if base=="N":
            continue
        e=10**(-max(2,min(60,ord(q)-33))/10)
        table[i,:]=math.log(e/3)
        table[i,"ACGT".index(base)]=math.log1p(-e)
        table[i,4]=-math.log(4)
    return table


def windows(encoded,table,*,max_cells=MAX_MATRIX_CELLS):
    """Identical log emission at every start, bounded temporary storage.

    Matrix row = one placement. Addition along the read preserves the
    exact same sequence of additions used by the scalar evaluator.
    """
    length=len(table)
    n=len(encoded)-length+1
    if n<=0:
        return np.empty(0,dtype=float)
    if length==0:
        return np.zeros(n,dtype=float)
    if type(max_cells) is not int or max_cells<1:
        raise ValueError("invalid emission matrix budget")
    # A very long individual read or a large window count is handled by
    # the same original ordered additions using the precomputed table.
    if length>max_cells or n>=4096:
        values=np.zeros(n,dtype=float)
        for i,row in enumerate(table):
            values+=row[encoded[i:i+n]]
        return values
    out=np.empty(n,dtype=float)
    starts=max(1,max_cells//length)
    columns=np.arange(length)
    view=np.lib.stride_tricks.sliding_window_view(encoded,length)
    for i in range(0,n,starts):
        matrix=table[columns,view[i:i+starts]]
        np.add.accumulate(matrix,axis=1,out=matrix)
        out[i:i+len(matrix)]=matrix[:,-1]
    return out


def oriented_log_sum(encoded,left,right,cfg,*,kernel=windows):
    lo=max(len(left),len(right),cfg.insert_min)
    hi=min(len(encoded),cfg.insert_max)
    if hi<lo:
        return -math.inf
    starts=kernel(encoded,left)
    ends=kernel(encoded,right)
    ranges=scalar.forward_log_windows(ends,hi-lo+1)
    n=len(encoded)-lo+1
    offset=lo-len(right)
    return float(np.logaddexp.reduce(starts[:n]+ranges[offset:offset+n]))


class Pair:
    """Independent evaluator for one pair and a shared encoded contig set."""
    def __init__(self,left,right,cfg,*,kernel=windows):
        self.left=lookup(*left)
        self.right=lookup(rc(right[0]),right[1][::-1])
        self.cfg=cfg
        self.kernel=kernel

    def component(self,encoded_orientations):
        forward,reverse=encoded_orientations
        return logadd(oriented_log_sum(forward,self.left,self.right,self.cfg,kernel=self.kernel),
                      oriented_log_sum(reverse,self.left,self.right,self.cfg,kernel=self.kernel))
