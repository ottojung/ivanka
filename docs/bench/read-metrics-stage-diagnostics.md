# Experimental raw versus final read diagnostics

`benchmarks.read_metrics_stage_diagnostics.evaluate` is a pure experimental
evaluator. It accepts a nonempty mapping with any of the four named stages
`native`, `raw_proxy`, `covered`, `uncovered` and one already sampled
original-pair iterator. It accepts no paths, reads no archive, creates no
cache or public proof, and has no production consumer. The caller must
authenticate the actual execution evidence and original input separately.
Its output explicitly has `source_authenticated=false`,
`publication_eligible=false`, and `qualification_claim=false`.
`raw_proxy` is caller-declared historical pre-stitch CSV provenance,
not a claim of pure native FASTA. Do not silently label CSV as native.
No source path, contig sequence, read sequence, read ID or component
weight appears in the returned report.

The evaluator materializes the validated bounded pair sample once, retaining
the original mate/quality strings. All evaluators apply the same candidate-
independent adapter handling and use the same sample and configuration.
The caller is responsible for upstream deterministic original-read sampling
(e.g. bottom-k); a caller-supplied iterator is not itself an authenticated
bottom-k sample. An absent artifact is `None`, with no numeric fields;
an empty valid assembly is `[]`, with the applicable pure-noise and
support values. No sampled pairs means unavailable values, not measured
zero. Nonempty contigs are validated and counted against the existing
assembly-base cap before exact/RC duplicates collapse.

The independent per-stage metrics are:
- Fixed viable-uniform prior negative log likelihood, all placements and
  both orientations, in nats/pair (lower). Full scalar and shared
  exact marginal calculations must agree exactly. If the exhaustive
  small oracle is also available, its answer must agree within 1e-8.
- Existing seeded NLL upper bound on the *same fixed-prior* model, nats/pair.
  A measured exact value must not exceed this bound beyond 1e-8.
- Exact-component abundance mixture fitted and five-fold held-out NLL,
  using the separate length-conditioned normalized noise-fallback model.
  The fit uses the production numerical gate of 1e-6 total nats
  simplex-gradient gap and the production iteration bound. Both scalar
  and grouped complete marginal computations must agree. The uniform
  comparison is within this fitted model, not the frozen viable-uniform
  prior. A fit is not a certified optimum unless the numerical gate
  passes; held-out is absent for a single pair or uncertified training
  folds. This is conditional mixture-weight optimization, not unrestricted
  genome maximum likelihood or a rigorous interval-arithmetic certificate.
- The existing v2 molecule k-mer support (recall, precision), read-supported
  continuity, and joint/unique/ambiguous paired placement reports, retaining
  each family's own counts, denominator, and status. The paired report
  additionally agrees with the indexed evaluator.

The experimental default exact-cell budget is 200 million per stage per
evaluation route, with explicit lower or higher bounds up to the existing
production 20-billion cap; the dense matrix bound is at most one million
entries per stage. These are separate calculation bounds, not a total
campaign time limit. The fixed and fitted work refusals have no numeric
fallback, and a matrix refusal affects only the fit. Other invalid inputs
or support evaluator limit errors fail the entire experimental call closed.
No score combines the stage or metric families.

## Synthetic-only fixture

The deterministic fixture in `test_read_metrics_stage_diagnostics.py`
uses two independent random 160 nt sequences and 16 paired 20 nt reads
(10 from one component and 6 from the other), k=9, insert interval
40..70. These small parameters are explicitly experimental, not the
production cohort sample. The comparison uses the exact same pairs for
all four controls; truth is used only by the fixture generator.

| Caller-declared control | Exact fixed NLL | Fitted NLL | Held-out NLL | Molecule k-mer recall | Joint placement fraction |
|---|---:|---:|---:|---:|---:|
| Both full components (native) | 9.49777 | 9.46619 | 9.47427 | 1.00000 | 1.00000 |
| One fragmented component plus full other (proxy) | 25.13710 | 24.85550 | 24.86145 | 1.00000 | 0.68750 |
| Only one full component (covered) | 28.02424 | 28.02424 | 28.02424 | 0.61702 | 0.62500 |
| Both full components plus RC duplicate (uncovered) | 9.49777 | 9.46619 | 9.47427 | 1.00000 | 1.00000 |

This is an illustration of complementarity, not evidence about real
assembler performance or actual MiCall stages. Fragmentation can preserve
the read word set but lose proper fragments and therefore likelihood and
joint placement. Exact duplicate components earn no likelihood advantage.
A separate low-quality substitution fixture interrupts every true seed
block and verifies a strict seeded-versus-exact gap. Tests also cover
one-shot input iterators, missing and empty stages, zero/one pair,
work and matrix refusal, invalid input, nonfinite/negative fit gaps,
uncertified fits and training folds, and absence of sequence content
from the aggregate report.

Run `PYTHONPATH=.:benchmarks python -m unittest benchmarks.test_read_metrics_stage_diagnostics`.
No retained physical or synthetic archive was accessed for this pilot.
