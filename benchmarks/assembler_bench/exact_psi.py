"""Conservative, exact all-r signs for finite decimal difference vectors.

For a normalized magnitude x in [0,1], represent lower/upper bounds as
integers divided by 2**128. Multiplication and square root are rounded
outwards with integer arithmetic. Dyadic exponent powers are bounded via
repeated square root and integer exponentiation. On [lo, hi], each positive
term is at least its value at hi, each negative term has magnitude at most
its value at lo. A positive lower bound proves every real r in the interval.
The largest uncancelled term controls the infinite tail.

These certificates require no floating logarithms or approximate root
isolation. A finite search budget may yield unresolved, never a false proof.
Input decimal semantics agree with the existing PSI solver (str(value)).
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from math import isqrt

UNIT = 1 << 128
MAX_NODES = 512
MAX_R = 1 << 20


def ceildiv(a,b):
    return -(-a//b)


def multiply(a,b):
    return (a[0]*b[0]//UNIT,ceildiv(a[1]*b[1],UNIT))


def sqrt(a):
    lo=isqrt(a[0]*UNIT)
    hi=isqrt(a[1]*UNIT)
    if hi*hi<a[1]*UNIT:hi+=1
    return lo,hi


def integer_power(a,n):
    out=(UNIT,UNIT)
    while n:
        if n&1:out=multiply(out,a)
        n>>=1
        if n:a=multiply(a,a)
    return out


def power(a,r):
    if r<0 or r.denominator&(r.denominator-1):
        raise ValueError("non-dyadic or negative exponent")
    for _ in range(r.denominator.bit_length()-1):
        a=sqrt(a)
    return integer_power(a,r.numerator)


def exact_grouped(grouped, *, minimum_exponent=0):
    """Certify strict positivity on the requested closed half-line.

    The legacy r>=0 proof keys are intentionally unchanged. The current
    qualification domain has its own fields, never a mislabeled old proof.
    """
    if type(minimum_exponent) is not int or minimum_exponent not in (0,1):
        raise ValueError("unsupported PSI exponent boundary")
    if not grouped:return None
    positive_key = "positive_all_nonnegative" if minimum_exponent == 0 else "positive_all_r_ge_1"
    zeros_key = "zeros_nonnegative" if minimum_exponent == 0 else "zeros_r_ge_1"
    values=[(Fraction(str(v)),n) for v,n in grouped]
    if any(type(n) is not int or n<=0 for _,n in values):
        raise ValueError("invalid signed-power multiplicity")
    total=sum(n for _,n in values)
    gains=sum(n for v,n in values if v>0)
    losses=sum(n for v,n in values if v<0)
    moments=[Fraction(gains-losses,total),
             sum(v*n for v,n in values)/total,
             sum(v*abs(v)*n for v,n in values)/total]
    result={**{"psi"+str(i):float(x) for i,x in enumerate(moments)},
            "gains":gains,"losses":losses,"ties":total-gains-losses,
            positive_key:False,zeros_key:None,
            "psi_at_positive_infinity":"0"}
    if minimum_exponent == 1:
        result["minimum_exponent"] = 1
    counts=Counter()
    for v,n in values:
        if v:counts[abs(v)]+=n if v>0 else -n
    counts={v:n for v,n in counts.items() if n}
    if not counts:
        result.update({zeros_key:f"R>={minimum_exponent}","certificate":"exact_cancellation"})
        return result
    scale=max(counts);top=counts[scale]
    result["psi_at_positive_infinity"]=("+inf" if top>0 else "-inf") if scale>1 else (
        float(Fraction(top,total)) if scale==1 else "0")
    for i,x in enumerate(moments):
        if i>=minimum_exponent and x<=0:
            result.update(negative_witness_r=i,certificate="exact_rational_moment")
            return result
    if top<0:
        result["certificate"]="negative_largest_uncancelled_term"
        return result
    tail=0
    for v in sorted(counts,reverse=True):
        tail+=counts[v]*(v if minimum_exponent else 1)
        if tail<0:break
    else:
        # Summation by parts, with signed coefficients c_v*v^m and
        # monotone v^(r-m) for r>=m. The highest surviving coefficient
        # is strictly positive, and the boundary moment is positive.
        result.update({positive_key:True,zeros_key:[],
                       "certificate":("exact_nonnegative_weighted_tails" if minimum_exponent
                                      else "exact_nonnegative_tail_counts")})
        return result

    terms=[]
    for v,n in counts.items():
        x=v/scale
        a=(x.numerator*UNIT//x.denominator,ceildiv(x.numerator*UNIT,x.denominator))
        terms.append((a,n))
    # Rounding direction follows the sign, including for interval endpoints.
    @lru_cache(maxsize=1024)
    def bounds(r):
        lower=upper=positive_lower=negative_upper=0
        for a,n in terms:
            lo,hi=power(a,r)
            if n>0:
                positive_lower+=n*lo
                lower+=n*lo;upper+=n*hi
            else:
                negative_upper-=n*hi
                lower+=n*hi;upper+=n*lo
        return lower,upper,positive_lower,negative_upper

    def refuted(r):
        if bounds(r)[1]<=0:
            result.update(negative_witness_r=float(r),certificate="exact_dyadic_power_bounds")
            return True
        return False

    # Top coefficient is exact; all normalized negative powers decrease.
    r=1
    while r<=MAX_R:
        if refuted(Fraction(r)):return result
        if top*UNIT>bounds(Fraction(r))[3]:break
        r*=2
    else:
        result["proof_incomplete"]=True
        return result
    stack=[(Fraction(minimum_exponent),Fraction(r))]
    visited=0
    while stack:
        lo,hi=stack.pop()
        visited+=1
        if bounds(hi)[2]>bounds(lo)[3]:
            continue
        if refuted(lo) or refuted(hi):
            return result
        if visited>=MAX_NODES or hi-lo<Fraction(1,1<<24):
            result["proof_incomplete"]=True
            return result
        mid=(lo+hi)/2
        if refuted(mid):return result
        stack.extend(((lo,mid),(mid,hi)))
    result.update({positive_key:True,zeros_key:[],
                   "certificate":"exact_outward_dyadic_interval_bounds",
                   "certificate_intervals":visited,"certificate_tail_start":r})
    return result
