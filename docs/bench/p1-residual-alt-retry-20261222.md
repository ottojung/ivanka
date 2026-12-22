# Predeclaration: bounded residual-graph retry over ranked seed sources

Sealed 2026-12-22 by `agent-mgk08XW5v1MS0dUxZeFvOh-juncture` on host
marceline-dev, before any measurement of the A2 arm. This document fixes the
mechanism, arms, panel, metric, decision rule and falsifier. Nothing below may
be relabelled or retuned after seeing A2 results.

## Repository state

- Repository: https://github.com/ottojung/ivanka.git
- `origin/main` = `07734d2926b7c4809bda589282f4f8375cce13c8`
- `origin/maxloop/next` = `bd9eb6f50d411dbc270a8b6e8ae815908fe864bb` (base)
- Experiment branch: `exp/mgk08-residual-retry-20261222`, branched from
  `origin/maxloop/next`.

## Motivating observation (prior NO-GO, verified sealed record)

The 2026-12-22 NO-GO handoff on the owner-reservoir front reports that
residual-graph recovery for `complex_mixture-s010` extends all 24 sampled
seeds but crops none of them against the chosen scaffolds, and that
`select::choose` rejects every pair. Admission (`residual_graph/admission.rs`)
commits to exactly one seed source `alt`; when path generation or selection
fails for that source, the whole residual recovery is abandoned. That record is
context, not an A2 result.

## Mechanism (exactly one)

Add one off-by-default Cargo feature `residual-alt-retry-experiment`. When it is
enabled, residual-graph recovery ranks the eligible seed sources by the
existing admission key `(novel desc, union desc, index asc)` and, if the
top-ranked source yields no selected residual pair, retries path generation and
pair selection with the next ranked source, at most **3 sources in total**.
Scaffolds are computed once by the existing rule and are shared by every
attempt; the graph, length comparability, path cap, pair-selection thresholds
and output shape are unchanged. With the feature disabled the loop bound is 1,
so behavior is the current behavior (first ranked source only).

No other mechanism is included: no cap change, no ranking-key change, no span
or bin relaxation, no scaffold-homology ranking, no multi-output append.

## Hypothesis

On `complex_mixture-s010`, a lower-ranked eligible seed source can produce a
graph path that crops against the scaffolds and passes pair selection, where
the top-ranked source produces none.

## Arms

- **A1**: base tip + `--features haplotype-owner-experiment` (owner-reservoir
  context, no retry).
- **A2**: identical tree and flags + `residual-alt-retry-experiment`.

Both arms are built from the same commit tree, same toolchain, same target
directory, and run with an empty child environment over the ordinary CLI.

## Fixed panel (11 cases, exactly the prior handoff panel)

```
complex_mixture-s010
complex_mixture-s013
complex_mixture-s000
complex_mixture-s003
equal_strains-s014
equal_strains-s000
minority_30pct-s014
adapter_tails-s011
pcr_jackpot-s000
hcv_v3_15pct-s008
clonal-s000
```

Cohort: `/workspace/ivanka-synthetic-abundance15-464-20261117`. No case may be
added or removed.

## Metric

`M(case) = min` over generating truths of the per-truth fraction returned by the
repository evaluator `benchmarks.raw_multitruth_alignment.evaluate(folder,
manifest, truth, diagnostic=True)` on the native FASTA. This is the same
quantity the prior handoff reports. Secondary diagnostics: raw score, output
SHA256, wall seconds (diagnostic only, never a gate).

## A1 baseline at the base tip

Reproduced by this agent at `bd9eb6f5` before sealing; it is not an A2
measurement. The prior handoff's values were taken at the older tip
`bcc4ae8c` and are not substituted here.

| case | A1 M |
| --- | --- |
| adapter_tails-s011 | 0.6448 |
| clonal-s000 | 0.9998 |
| complex_mixture-s000 | 0.9901 |
| complex_mixture-s003 | 0.9926 |
| complex_mixture-s010 | 0.8050 |
| complex_mixture-s013 | 0.9310 |
| equal_strains-s000 | 0.9952 |
| equal_strains-s014 | 0.9349 |
| hcv_v3_15pct-s008 | 0.9982 |
| minority_30pct-s014 | 0.9936 |
| pcr_jackpot-s000 | 0.0412 |

## Decision rule

**PASS** if and only if all four hold:

1. **Primary endpoint**: `M_A2(complex_mixture-s010) >= 0.90` (the P1
   per-truth floor it misses) and `M_A2 > M_A1` on that case.
2. **Explicit no-regression**: for `complex_mixture-s000`,
   `complex_mixture-s013`, `equal_strains-s014` and `minority_30pct-s014`,
   `M_A2 >= M_A1`; for every other panel case `M_A2 >= M_A1 - 1e-4`.
3. **Bounded blast radius**: at most 2 of the 11 cases change output SHA256,
   and every changed case satisfies `M_A2 >= M_A1`.
4. **Mechanism exercised**: the `complex_mixture-s010` stderr log shows at
   least two seed sources attempted. Without that, the outcome is
   "not exercised", not a PASS.

A well-evidenced improvement with `M_A2(s010) >= M_A1` but `< 0.90` is
recorded as **informative-partial**, not PASS.

**Falsifier / NO-GO**: any condition above false. No retuning of the bound,
ranking, scaffolds or panel afterwards.

## Escalation

Only after PASS: run the full 464-case A/B with the same runner and evaluator,
report per-case M, the count of cases below 0.90, mean per-case minimum, and
every case with `M_B < M_A - 1e-4` as a disclosed regression. This experiment
never claims P1 qualification or QMET!; it requests independent review of the
exact commit.
