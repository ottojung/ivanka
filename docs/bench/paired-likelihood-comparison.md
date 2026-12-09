# Paired comparison of signed likelihood diagnostics

From the repository root, run

```sh
PYTHONPATH=.:benchmarks python3 -m benchmarks.assembler_bench.likelihood_comparison
```

to read the current independently verified signed benchmark-data snapshot.
The benchmarks directory on the module search path is required by the
existing bounded-cohort helpers. For a
historical reproducible audit, pass both `--snapshot-repository` (an
existing local repository) and `--snapshot` (the exact signed commit).
No benchmark arms, raw reads, caches, source data or signed snapshots
are written. The output is aggregate JSON; it contains no case aliases,
read digests, private source paths or sequences.

The tool validates both likelihood proof families, uses the canonical
real and synthetic cohorts once, and separates covered and uncovered
final-consensus stages. A same-case comparison between two assemblers
requires identical original mate hashes, sampled-pair count, original
pair count, sampling method and frozen configuration. Missing scores
are excluded, never converted to zero. Incompatible input pairs are
counted separately and never used in an ordering. Alignment is compared
only on physical cases with the recognized final-consensus score revision;
the synthetic raw-multitruth hybrid is not compared with final-consensus
likelihood as if both described the same assembly stage.

The output includes arm and case counts for each available metric; same-arm
seeded-minus-exact NLL, uniform-component-model-minus-fitted NLL, and
cross-fitted-minus-in-sample NLL summaries; ordering agreement/reversal
counts across same-case assembler pairs; and the signed advantage of
Ivanka relative to each original rival on shared measured cases. Positive
advantage always favors Ivanka. Ties use an absolute 1e-8 tolerance in the
respective metric's units. Tied orders are distinguished from genuine
reversals, including one-sided ties. A case with a reversal is counted once
even if many assembler pairs reverse. Pair counts are not independent
statistical observations.

The additive common-panel section restricts every ordering to the same
complete arms: seeded, exact fixed, fitted, cross-fitted, and (physical
only) alignment. It reports the shared eligible, compatible and incompatible
pair denominators and all pairwise metric orderings; this avoids comparing
reversal rates across different availability panels. It does not remove
selection bias or within-case dependence.

## Initial authenticated readback, December 8, 2026 UTC

Snapshot `b2ccc66744f1a1fcf0031466a3eca560d523da3b`:

| Cohort/stage | Exact arms/cases | Fitted arms/cases | Cross-fitted arms/cases |
| --- | ---: | ---: | ---: |
| Physical covered | 169/24 | 88/12 | 83/12 |
| Physical uncovered | 157/24 | 72/12 | 72/12 |
| Synthetic covered | 32/4 | 9/2 | 9/2 |
| Synthetic uncovered | 32/4 | 9/2 | 9/2 |

Across physical covered measurements, seeded NLL minus fixed-prior
exact NLL has median 31.1408883 nats/pair (169 arms); uncovered median
39.5479429 (157 arms). There are 52 strict seeded/exact order reversals
on 10/24 covered cases and 32 on 9/24 uncovered cases. Alignment/exact
order reversals occur on 11/24 covered and 16/24 uncovered cases. Alignment
and cross-fitted order reversals occur on 6/12 and 7/12 physical cases,
respectively. The fitted and cross-fitted orders are much closer on this
panel, with 2 and 10 strict reversals on covered and uncovered stages.
No compared assembler pair had incompatible input identity.

The fitted and fixed priors are different models. The within-model
uniform-to-fitted comparison is the relevant optimization gain, not the
difference from fixed-prior NLL. Cross-fitting estimates weights without
the scored fold, but the assembly was produced using the original reads;
it is not a genuinely held-out assembly validation. Partial, selected
measurement coverage and dependent within-case pairs prevent inference
about whole-cohort dominance. The results establish complementarity of
alignment and likelihood, not superior biological accuracy of either
metric. The audit never changes the active P0/P1 gates or creates a
composite score.

Every ordering additionally reports case-balanced fractions, averaging
within-case outcome fractions over cases with compatible pairs. This
prevents cases with many measured assemblers from dominating the
descriptive comparison. Ties have their own fractions; the separate
decisive-pair reversal fraction excludes ties and has an explicit
case denominator. Neither summary treats pairs as independent samples
or corrects nonrandom availability.
