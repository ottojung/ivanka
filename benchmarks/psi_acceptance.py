"""Strict PSI qualification, reusing the standalone PSI solver."""
from decimal import Decimal, InvalidOperation, localcontext

from psi import grouped_terms, roots_of_sum, value_sign


def _positive_interval_certificate(data):
    """Sufficient all-r certificate using monotonic power bounds.

    Normalize by the largest uncancelled magnitude. On [lo, hi],
    each positive term is bounded below at hi and each negative term
    above in magnitude at lo. Past R the largest positive coefficient
    exceeds the sum of all negative terms. Use a conservative numerical
    margin; never certify borderline cases or replace root isolation.
    """
    from collections import Counter
    counts = Counter()
    for value in data:
        if value:
            counts[abs(value)] += 1 if value > 0 else -1
    counts = {v: n for v, n in counts.items() if n}
    scale = max(counts)
    top = counts[scale]
    if top <= 0:
        return False
    pos = [(v / scale, n) for v, n in counts.items() if n > 0]
    neg = [(v / scale, -n) for v, n in counts.items() if n < 0]
    if not neg:
        return True
    margin = Decimal("1e-35")
    largest_negative = max(v for v, _ in neg)
    negative_count = sum(n for _, n in neg)
    r = 1
    while top - negative_count * largest_negative**r <= margin:
        r *= 2
        if r > 4096:
            return False
    stack = [(Decimal(0), Decimal(r))]
    visited = 0
    while stack:
        lo, hi = stack.pop()
        visited += 1
        if visited > 256:
            return False
        bound = (sum(n * v**hi for v, n in pos)
                 - sum(n * v**lo for v, n in neg))
        if bound > margin:
            continue
        if hi - lo < Decimal("1e-10"):
            return False
        mid = (hi + lo) / 2
        stack.extend(((lo, mid), (mid, hi)))
    return True


def summarize(values, *, search_roots=True, interval_certificate=False):
    """Check Psi(r)>0 for all r>=0, including r=0; fail closed on uncertainty."""
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            data = [Decimal(str(value)) for value in values]
            if not data or any(not value.is_finite() for value in data):
                raise ValueError("Nonfinite or empty PSI cohort")
            n = Decimal(len(data))
            gains = sum(value > 0 for value in data)
            losses = sum(value < 0 for value in data)
            moments = {
                "psi0": Decimal(gains - losses) / n,
                "psi1": sum((Decimal(1 if p > 0 else -1) * (abs(p))
                              for p in data if p), Decimal(0)) / n,
                "psi2": sum((Decimal(1 if p > 0 else -1) * (abs(p)) ** 2
                              for p in data if p), Decimal(0)) / n,
            }
            formatted = {key: float(value) for key, value in moments.items()}
            if any(Decimal(str(formatted[k])).is_infinite() or
                   (not formatted[k] and moments[k])
                   for k in moments):
                raise ValueError("PSI moment cannot be represented as a float")
            result = dict(formatted, gains=gains, losses=losses,
                          ties=len(data)-gains-losses,
                          positive_all_nonnegative=False,
                          zeros_nonnegative=None,
                          psi_at_positive_infinity="0")
            terms = grouped_terms(data)
            if not terms:
                result["zeros_nonnegative"] = "R>=0"
                return result
            result["psi_at_positive_infinity"] = (
                "0" if terms[-1][0] < 0
                else float(terms[-1][1] / n) if terms[-1][0] == 0
                else "+inf" if terms[-1][1] > 0 else "-inf")
            # If the majority already fails, or the largest uncancelled
            # magnitude is a regression, all-axis positivity is impossible.
            if moments["psi0"] <= 0 or terms[-1][1] < 0:
                return result

            # Tail-dominance certificate: every signed count above every
            # magnitude threshold is nonnegative. O(n log n), no roots needed.
            tail = Decimal(0)
            dominates = True
            for _, count in reversed(terms):
                tail += count
                if tail < 0:
                    dominates = False
                    break
            if dominates:
                result["positive_all_nonnegative"] = True
                result["zeros_nonnegative"] = []
                return result

            # Any negative value is a conclusive counterexample. Find cheap
            # witnesses before attempting the much costlier full root search.
            trial = [Decimal("0.5"), Decimal("1.5"), Decimal("2.5")]
            trial += [Decimal(i) for i in (1, 2, 3, 4, 5, 6, 8, 12,
                                           16, 24, 32, 48, 64, 96,
                                           128, 192, 256, 384, 512, 768,
                                           1024, 2048, 4096)]
            for r in trial:
                if value_sign(terms, r) <= 0:
                    result["negative_witness_r"] = float(r)
                    return result

            if interval_certificate and _positive_interval_certificate(data):
                result["positive_all_nonnegative"] = True
                result["zeros_nonnegative"] = []
                result["certificate"] = "normalized_monotone_interval_bounds"
                return result

            # In an incomplete UI preview, a hard case can remain explicitly
            # unresolved instead of blocking publication for minutes.
            # Qualification always uses the exhaustive default root search.
            if not search_roots:
                result["proof_incomplete"] = True
                return result

            # Otherwise isolate ALL finite real zeros (including tangencies).
            # A nearly-zero negative root is treated as a failure, not a pass.
            roots = roots_of_sum(terms, Decimal("1e-35"))
            boundary_guard = Decimal("1e-15")
            nonnegative = [float(r) for r in roots if r >= -boundary_guard]
            result["zeros_nonnegative"] = nonnegative
            result["positive_all_nonnegative"] = not nonnegative
            return result
    except (InvalidOperation, OverflowError, ArithmeticError) as exc:
        raise ValueError("Unresolved PSI") from exc


# Current founder-approved domain. The older summarize() function remains
# the explicitly historical r>=0 evaluator for immutable reports and audits.
MINIMUM_EXPONENT = 1
DOMAIN = "real_r_ge_1"


def summarize_gate(values):
    """Exact conservative certificate on every finite real r>=1.

    Decimal spellings are converted to rational numbers, not rounded
    logarithms or sampled exponents. Unresolved bounded interval searches
    remain non-passes. The r=0 moment is diagnostic only.
    """
    from collections import Counter
    from fractions import Fraction
    from benchmarks.assembler_bench.exact_psi import exact_grouped
    try:
        data = [Fraction(str(v)) for v in values]
        if not data:
            raise ValueError("empty PSI cohort")
        return exact_grouped(tuple(sorted(Counter(data).items())),
                             minimum_exponent=MINIMUM_EXPONENT)
    except (ValueError, ArithmeticError, OverflowError) as exc:
        raise ValueError("Unresolved PSI") from exc


def certified_gate(proof):
    """A new gate never interprets a legacy certificate as its own domain."""
    return (isinstance(proof, dict)
            and type(proof.get("minimum_exponent")) is int
            and proof["minimum_exponent"] == MINIMUM_EXPONENT
            and proof.get("positive_all_r_ge_1") is True
            and proof.get("zeros_r_ge_1") == []
            and not proof.get("proof_incomplete")
            and "negative_witness_r" not in proof
            and type(proof.get("psi1")) in (int, float)
            and 0 < proof["psi1"] < float("inf"))
