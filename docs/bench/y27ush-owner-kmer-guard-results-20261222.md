# Owner k-mer-loss guard results - 2026-12-22

Owner: `agent-Y27UshYirHn7aOw6lEdjF7-lain`, marceline-dev. This is the
sealed readback of the experiment predeclared in
[y27ush-owner-kmer-guard-predecl-20261222.md](y27ush-owner-kmer-guard-predecl-20261222.md)
at experiment commit `6dbeeaa1`, on base `322fa083` (maxloop/next reconciled
with main `e549f1d3`).

## Verdict: NO-GO

| gate | result |
| --- | --- |
| G1 target `equal_strains-s014` `M >= 0.90` and `+0.03` | PASS (0.6489 -> 0.9349) |
| G2 secondary `minority_30pct-s014` not lower | PASS (0.5063 -> 0.9943) |
| G3 controls/held-out no drop > 0.01 | FAIL (`complex_mixture-s010` 0.8989 -> 0.0000) |
| G4 full 464: no `M` drop > 0.05 and sum not down | FAIL (sum -4,030.8; `complex_mixture-s013` -0.9310) |
| G5 determinism, two repetitions | PASS (A0 11/11, A1 11/11) |

A0 is the default build; A1 is `haplotype-owner-experiment` with the guard.
A0 output is byte-identical to the reconciled base on all 464 cases, so the
guard is inactive by default.

## Full 464 readback

- A0 raw truth sum `4,050,579.1073`; A1 `4,046,548.3083`; delta
  `-4,030.7990`.
- 6 cases worse, 7 better, 451 tied on `M`.
- Worse: `complex_mixture-s013` -0.9310, `complex_mixture-s010` -0.8989,
  `complex_mixture-s003` -0.0172, `complex_mixture-s007` -0.0154,
  `complex_mixture-s011` -0.0103, `minority_30pct-s010` -0.0014.
- Better: `minority_30pct-s014` +0.4880, `complex_mixture-s000` +0.3119,
  `equal_strains-s014` +0.2860, `complex_mixture-s015` +0.0156,
  `minority_30pct-s003` +0.0075, `minority_30pct-s008` +0.0073,
  `minority_30pct-s004` +0.0051.

## What the guard did and did not change

The feature without the guard regressed `adapter_tails-s011` (-0.0936) and
`equal_strains-s003` (-0.0037); with the guard both stay at their base values.
The guard did not prevent the two large losses, which come from the residual
novelty and reservoir parts of the feature, not from pair replacement:

- with only the pair-replacement part restricted (`a == 0`), s014 and
  minority-s014 keep their gains and s010 still falls to 0.0;
- with the residual reservoir extension reverted, s014's gain disappears;
- with the single-owner residual novelty rule reverted to the union rule,
  the feature becomes neutral on the panel.

## Remaining work

The feature needs an owner-aware novelty rule that admits a second haplotype
without displacing another one. The two large losses are on four-truth
mixtures (`complex_mixture-s010`, `-s013`), where several truths share a
backbone. A next experiment should pin one of those cases with both truths and
predeclare a rule that keeps the existing best representative for each
accepted haplotype. No default change, no enablement and no P1 pass is
claimed; `equal_strains-s014` was only improved in the native proxy, not
re-measured integrated.

## Evidence

`/tmp/opencode/Y27Ush-jshCHOLY4-20261222/evidence`: `REPORT.md`,
`COMMANDS.txt`, sealed A0/A1 ELFs, panel and full-464 FASTAs, stderr logs,
per-arm `scores` JSON, `scores.json` aggregate and `SHA256SUMS`.
