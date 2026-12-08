# PSI gate domain migration (2026-12-08)

Founder decision: every current PSI-based acceptance gate uses strict
positivity for every real exponent r >= 1. Keep PSI(0), the signed win/loss
balance, as a diagnostic. This changes neither metric definitions nor
admission, sample bounds, roster, completeness or resource rules.

For signed differences d_i, group equal positive magnitudes a_j and use
their net signed counts c_j. After substituting r = 1 + t, the unnormalized
PSI is sum_j (c_j a_j) a_j^t. A positive sum of weighted coefficients at
t=0, and nonnegative upper-tail coefficient sums at each magnitude,
certify positivity for all t >= 0 by summation by parts. In other cases
the exact rational/outward dyadic interval proof can certify strict
positivity on a finite closed interval and the entire remaining tail.
Unresolved certificates, zeros at r=1 or later, and a negative dominant
uncancelled coefficient are not passes. No finite sampled grid proves
the universal condition.

New private proof fields are minimum_exponent=1, positive_all_r_ge_1
and zeros_r_ge_1. The old positive_all_nonnegative field is never reused
with the new meaning. Immutable old reports, their explicit historical
readbacks, and the independent public r>=0 mathematical comparison retain
their original semantics. Current P0/P1 gate results use schema v5.

The historical alpha.8 physical numerical pass remains valid on its
measured source. It is not evidence for a different Ivanka executable.
A P0/P1 milestone requires the same exact source/image on both canonical
cohorts, 198 physical and 464 admitted synthetic inputs. No pooling
different candidates, mixing calibration inputs, or substituting native
FASTA-only controls for integrated receipts. The combined gate reports
numerical P0/P1 separately from the existing full-release completeness
flag. A numerical flag is conditional on independent source-attested
readback; it is not itself authority to tag. P3 missingness deferral and
all remaining intents remain binding.
