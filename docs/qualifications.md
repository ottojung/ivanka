# Ivanka qualification algebra

This document defines what Ivanka should achieve, not when work is scheduled.
See [benchmark specification](benchmark-specification.md) for metric identities,
domains and evidence, and [work plan](bench/ordered-work-20261121.md) for
priorities. These are private Ivanka objectives, never public Assembler Bench
eligibility criteria. Revision 1 (December 8, 2026); implementation and evidence
migration are separate from adoption of this specification.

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
  denominator for all B; missingness is defined in the benchmark specification.
- `Efficiency[X] = 1/X` for positive resource consumption; larger is better.
- `PSI(r)[V] = sum(sign(v)*abs(v)^r for v in V)/len(V)` for a finite
  nonempty vector V and finite real r>=0. Ties contribute zero even at r=0.
  PSI(0) is the mean direction; PSI(1) is the arithmetic mean.
- `Weighted[X](S,A) = W(S)*X(S,A)` (also valid for sample/tool metrics).
- `Floor(b,w)[X]` for a nonnegative larger-is-better metric: for each
  sample S, X(S,I) >= max(b*max_A X(S,A), w*min_A X(S,A)).
  Best and worst are taken over rivals, not including I. Apply Floor to
  Efficiency for lower-is-better positive resources.
- `Dominate[D]`: for each rival A independently, require
  PSI(r)[(D(S,A)) over S] > 0 for every finite real r>=1, including r=1.
  D is an already signed advantage or composite, not a raw metric.
  A rigorous all-real proof is required; finite grids alone are insufficient.
- `Maximize[D]`: maximize PSI(1) over S of PSI(1) over A of D(S,A).
  This is a continuous objective, not a Boolean condition.
- `Q[...]` declares a qualification (conjunction of predicates), or a
  continuous objective when its argument is Maximize.
- `over Physical` and `over Synthetic` restrict the sample domain of
  an expression. Otherwise the domain is all admitted samples collectively.
  Inner PSI aggregates the explicitly supplied vector, not its sample or
  rival dimensions. No pooling of rivals inside Dominate.
- `Pass[Q]` refers to a demonstrated numerical predicate on available,
  admissible evidence; `Complete[Q]` is the separate evidence-completeness
  predicate. Neither implies the other. An unresolved proof is not a pass.

## Quantities

```text
Alignment       = HybridAlignment
PhysicalAlign   = Weighted[CoveredAlignment / M]
RAM             = PeakRAM
Time            = RetiredInstructions

VAR = [
    Advantage[Normalize[ExactCoverage]],
    Advantage[Normalize[Likelihood]],
    Advantage[Normalize[Continuity]],
    Advantage[Normalize[KmerPrecision]],
    Advantage[Normalize[KmerRecall]],
    Advantage[Normalize[SoftClipCount]]
]

MET = Weighted[PSI(0)[VAR]]
MAG = Weighted[PSI(1)[VAR]]
```

PhysicalAlign retains the existing common M(S) normalization in addition
to W(S); it is not per-sample min-max normalization. Alignment is the
unweighted hybrid score for synthetic inputs. VAR is a six-element vector
for each (S,A). MET counts directions; MAG averages normalized signed
differences. Both lie in [-1,1]. MET does not average across competitors.

## Qualification catalogue

```text
QA0   = Q[Floor(0.90, 0.95)[Alignment] over Synthetic]
QA+   = Q[Dominate[Advantage[PhysicalAlign]] over Physical,
          Dominate[Advantage[Alignment]] over Synthetic]

QR0   = Q[Floor(0.70, 1/1.05)[Efficiency[RAM]]]
QR+   = Q[Dominate[Advantage[RAM]]]

QT0   = Q[Floor(0.70, 1/1.05)[Efficiency[Time]]]
QT+   = Q[Dominate[Advantage[Time]]]

QMET+ = Q[Dominate[MET]]
QMET! = Q[Maximize[MAG]]
```

Thus the resource floors mean I consumes no more than 105% of the worst
rival and no more than best/0.70 on each comparable sample. Resource
dominance uses absolute savings in the respective units, pooled across
physical and synthetic samples; scoped checks may additionally be used
by the work plan. QA+ deliberately keeps the two cohorts separate.
No physical alignment floor is introduced. QA0 uses the combined
hybrid score, not an individual-truth floor.

QMET+ rewards breadth of wins across diagnostic metrics and magnitude of
that breadth across samples. QMET! rewards mean normalized magnitude:
for each sample first average VAR, then average over rivals, multiply by
W(S), and finally average over samples. Do not conflate these objectives.
Per-sample min-max scaling is unit-invariant but magnifies tiny ranges and
can saturate when Ivanka is already best; retain raw metrics and do not
claim absolute biological significance from normalized scores alone.

## Certificates

A certificate identifies the exact coherent source and integrated image,
cohort and comparator versions, metric/normalization definitions,
qualification revision, proof algorithm and signed evidence snapshot.
For each Boolean block and applicable scope report numerical pass, fail,
unresolved or unmeasured, and separately complete/incomplete evidence with
paired/expected counts and missing reasons. For QMET! report the objective
value, roster, panel, and coverage, not pass/fail; compare candidates on a
fixed common panel. Preserve all prior certificates and their semantics.
Do not convert old P0/P1 tags into claims under this revision without
independent evaluation.
