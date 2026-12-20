# Ivanka qualification algebra

This document defines what Ivanka should achieve, not when work is scheduled.
See [benchmark specification](benchmark-specification.md) for metric identities,
domains and evidence, and [work plan](bench/ordered-work-20261121.md) for
priorities. These are private Ivanka objectives, never public Assembler Bench
eligibility criteria. Revision 2 (December 8, 2026). The executable specification is
[benchmarks/qualifications.py](../benchmarks/qualifications.py), using the
[Python DSL](../benchmarks/qualification_dsl.py). Evidence authentication and
migration to the integrated benchmark controller are separate from arithmetic.

## Operators

Let I be the exact Ivanka candidate, S a sample, A an original rival, and B
a member of the specified comparison roster (including I). Every metric X
declares a preference direction d_X (+1 for larger, -1 for smaller).
Operators act pointwise unless an aggregation domain is explicit.

- `Advantage[X](S,A) = d_X * (X(S,I) - X(S,A))`. Positive is better.
- `Normalize[X](S,B)`: let L=min_B X(S,B), H=max_B X(S,B).
  If H>L, return (X-L)/(H-L) for larger-is-better, (H-X)/(H-L)
  otherwise. The result is a larger-is-better metric in [0,1].
  If H=L, return 1 for every B; all advantages are zero. Normalize the
  original metric, not its signed advantage. Use the same roster and
  denominator over available comparable observations of B, including I
  and at least one rival. Missing values remain missing.
- `Efficiency[X] = 1/X` for positive resource consumption; larger is better.
- `PSI(r)[V] = sum(sign(v)*abs(v)^r for v in V)/len(V)` for a finite
  nonempty vector V and finite real r>=0. Ties contribute zero even at r=0.
  PSI(0) is the mean direction; PSI(1) is the arithmetic mean.
- `Weighted[X](S,A) = W(S)*X(S,A)` (also valid for sample/tool metrics).
- `Floor(b,w)[X]` for a nonnegative larger-is-better metric: for each
  sample S, X(S,I) >= max(b*max_A X(S,A), w*min_A X(S,A)).
  Best and worst are taken over rivals, not including I. Apply Floor to
  Efficiency for lower-is-better positive resources.
- `ShareOfBest[X](S,B)`: B's share of the best value on S over the
  successful arms of the roster, including I, in (0,1]. Larger-is-better:
  max(X, least)/max(minimum, max_B X); lower-is-better: min_B X / X. It is
  unavailable on a sample whose best is not positive.
- `Unclipped[C] = 1000 - C` for a soft-clip density C per 1000 mapped bases.
- `Product(X, F1, ...)`: X times each factor Fi that every successful arm of
  the sample has. A factor missing for any arm is left out for all arms of
  that sample, so a missing factor never removes the sample.
- `PerShare[X, Q] = X/Q`: a lower-is-better cost divided by a share in (0,1].
- `ByScope(physical=X, synthetic=Y)` is X on physical samples and Y on
  synthetic samples.
- `Dominate[D]`: for each rival A independently, require
  PSI(r)[(D(S,A)) over S] > 0 for every finite real r>=1, including r=1.
  D is an already signed advantage or composite, not a raw metric.
  A rigorous all-real proof is required on each nonempty paired vector;
  finite grids alone are insufficient. An empty vector imposes no condition.
- `Maximize[D]`: maximize PSI(1) over S of PSI(1) over A of D(S,A).
  Use available complete six-metric pairs, then average the nonempty
  per-sample rival means. This is a continuous objective, not a Boolean
  condition; no measured pairs means no objective value.
- `Q[...]` declares a qualification (conjunction of predicates), or a
  continuous objective when its argument is Maximize.
- `over Physical` and `over Synthetic` restrict the sample domain of
  an expression. Otherwise the domain is all admitted samples collectively.
  Inner PSI aggregates the explicitly supplied vector, not its sample or
  rival dimensions. No pooling of rivals inside Dominate.
- `Pass[Q]` refers to a demonstrated numerical predicate on available,
  admissible evidence; `Complete[Q]` is the separate evidence-completeness
  predicate. Neither implies the other. An unresolved proof is not a pass.

## Quantities and qualifications

The canonical definitions are ordinary, parsable Python expressions. The
following is an excerpt; the complete input declarations and definitions live
in [qualifications.py](../benchmarks/qualifications.py). The string labels
in its CATALOGUE map the Python identifiers QA_PLUS, QR_PLUS, QT_PLUS,
QMET_PLUS and QMET_MAX to QA+, QR+, QT+, QMET+ and QMET!, respectively.

```python
PhysicalAlign = Weighted(ScaleByBest(CoveredAlignment, minimum=100))

VAR = (
    Advantage(Normalize(ExactCoverage)),
    Advantage(Normalize(Likelihood)),
    Advantage(Normalize(Continuity)),
    Advantage(Normalize(KmerRecall)),
    Advantage(Normalize(SoftClipCount)),
    Advantage(Normalize(MaybeNormalizedAlignment)),
)
MAG = Weighted(PSI(1, VAR))
VAR_EXTRA = (*VAR, Advantage(Normalize(Time)), Advantage(Normalize(RAM)))
MAG_EXTRA = Weighted(PSI(1, VAR_EXTRA))

QA0 = Q(Floor("0.90", "0.95", Alignment, over=Synthetic))
QA_PHYSICAL = Dominate(Advantage(PhysicalAlign), over=Physical)
QA_SYNTHETIC = Dominate(Advantage(Alignment), over=Synthetic)
QA_PLUS = Q(QA_PHYSICAL, QA_SYNTHETIC)
Share = ByScope(
    physical=Product(ShareOfBest(CoveredAlignment, minimum=100, least=1),
                     ShareOfBest(Likelihood), ShareOfBest(Unclipped(SoftClipCount))),
    synthetic=ShareOfBest(Alignment, minimum=1, least=1))
AdjustedRAM = PerShare(RAM, Share)
AdjustedTime = PerShare(Time, Share)
QR0 = Q(Floor("0.70", "20/21", Efficiency(AdjustedRAM)))
QR_PLUS = Q(Dominate(Advantage(AdjustedRAM)))
QT0 = Q(Floor("0.70", "20/21", Efficiency(AdjustedTime)))
QT_PLUS = Q(Dominate(Advantage(AdjustedTime)))
QMET_PLUS = Q(Dominate(MAG))
QMET_MAX = Q(Maximize(MAG_EXTRA))
```

The string coefficients represent exact rational numbers (20/21 = 1/1.05).
PhysicalAlign retains the existing common M(S) normalization in addition
to W(S); it is not per-sample min-max normalization. Alignment is the
unweighted hybrid score for synthetic inputs. VAR is a six-element vector
for each (S,A). K-mer precision is measured and reported but is not scored
(founder decision, December 18, 2026 UTC: against known truth it ordered
assemblies worse than chance). MAG averages six normalized signed differences; MAG_EXTRA averages eight,
including retired instructions and peak RAM. Both lie in [-1,1].

`maybe_normalized_alignment_score` (MaybeNormalizedAlignment; founder
decision December 18, 2026 UTC, scored in VAR) is defined for every
successful arm: on synthetic rows, where
the truth is known, the unweighted hybrid score divided by 10,000 (so 0..1);
on physical rows, which have no known truth, exactly 0. That physical 0 is a
declared constant, not a measurement, and never means an assembly aligned
nothing. Failed, missing or unmeasured arms are unavailable, not 0. It is
derived from stored hybrid alignment on read and adds no stored evidence
obligation, but a synthetic pair needs both arms' hybrid alignment. Every
physical row is a tie on it, so a physical pair can win at most five of six
directions. `python -m benchmarks.maybe_normalized_alignment_score` writes it
per row and arm.

The DSL evaluates PSI's explicitly requested nonnegative integer moments
exactly; Dominate invokes the existing exact rational/outward-rounded dyadic
all-real-r>=1 proof solver, not an exponent grid. It reports unresolved if
the solver cannot establish a proof or counterexample. Python calls implement
the operators; no evaluation of untrusted expression strings is necessary.

Every resource check compares quality-adjusted cost: the raw peak RAM or
retired instructions divided by the arm's share of the best output on that
sample (founder decision, December 20, 2026 UTC). On synthetic samples the
share is the known-truth hybrid score over the best on the sample; on
physical samples it is the covered alignment share (over max(100, best), as
in M(S)) times best NLL / NLL times the unclipped-base share. Zero output
counts as one point, so the cost stays finite, and a factor missing for any
arm is left out for every arm of that sample, so the weighting excludes no
sample. This replaces the December 12 and 19 half-of-best cutoffs. Thus the
resource floors mean I's adjusted cost is no more than 105% of the worst
rival's and no more than best/0.70 on each comparable sample. Resource
dominance uses absolute adjusted savings in the respective units, pooled across
physical and synthetic samples; scoped checks may additionally be used
by the work plan. QA+ deliberately keeps the two cohorts separate.
No physical alignment floor is introduced. QA0 uses the combined
hybrid score, not an individual-truth floor.

QMET+ requires dominance of weighted normalized quality magnitude across
samples separately for each rival. QMET! rewards mean normalized magnitude
including resource efficiency: for each sample first average VAR_EXTRA,
then average over rivals, multiply by
W(S), and finally average over samples. Do not conflate these objectives.
Per-sample min-max scaling is unit-invariant but magnifies tiny ranges and
can saturate when Ivanka is already best; retain raw metrics and do not
claim absolute biological significance from normalized scores alone.

## Certificates

A certificate identifies the exact coherent source and integrated image,
cohort and comparator versions, metric/normalization definitions,
qualification revision, proof algorithm and signed evidence snapshot.
For each Boolean block and applicable scope report numerical pass
(including explicitly vacuous comparisons), fail or unresolved, and
separately complete/incomplete evidence with paired/expected counts and
missing reasons. A pass with no observations is not an empirical win. For QMET! report the objective
value, roster, panel, and coverage, not pass/fail; compare candidates on a
fixed common comparator panel, including the same per-metric available
rival observations and weights. The work graph checks candidate obligations.
Preserve all prior certificates and their semantics.
Do not convert old P0/P1 tags into claims under this revision without
independent evaluation.

## Execute the catalogue

From the repository root:

```sh
python -m benchmarks.qualification_cli --list
python -m benchmarks.qualification_cli panel.json
python -m benchmarks.qualification_cli panel.json --qualification 'QA+' --qualification 'QMET!'
```

The CLI takes a prevalidated panel as specified in
[benchmark specification: executable input](benchmark-specification.md#executable-input).
It emits all selected numerical results, per-rival proof records,
expected/observed counts, missing sample IDs, floor violations and
exact objective values. It hashes the input bytes and labels its output
as **not an authenticated qualification certificate**. It never runs
MiCall, fills absent observations or verifies receipt signatures.
The same catalogue is importable by Python callers:

```python
from benchmarks.qualification_dsl import Panel, Pass, Complete
from benchmarks.qualifications import CATALOGUE

report = CATALOGUE["QA+"].evaluate(Panel.parse(data))
numerical_pass = Pass(report)
complete_on_supplied_panel = Complete(report)
```

Completeness is relative to the explicitly supplied expected manifest,
not a claim that it is the canonical 198+464 cohort. The evidence adapter
must independently verify that manifest and provenance before making a
release claim. QMET! is a scalar on its reported common measured sample
panel, never a Boolean pass; compare it only on matched panels.


## Numerical evidence versus work

A numerical report distinguishes vacuous or partly vacuous passes,
measured empirical passes and numerical completeness. The work graph
does not require nonempty measurements merely to advance a mathematical
qualification. Its independent EvidenceCollection and P5 checks address
unmeasured data. P5 may resolve independently verified unavailable
measurements or irreducible failures without making a Q complete.
Performance tagging has separate practical thresholds for measurement
noise; no such tolerance is inserted into these Q predicates.
