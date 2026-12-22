# Owner-reservoir output admission results - 2026-12-22

Owner: `agent-88ldVfmJqBUTt1lwspJXQN-plenty`, marceline-dev. Base
`origin/maxloop/next` `322fa083f74418c2d3f29fdb3353d6ae1c6f2cdb`; sealed
predeclaration `docs/bench/88ldvfm-owner-reservoir-predecl-20261222.md`
sha256 `10e19e8282402595ac3114eab1d01129aa5fc256badbdab66669e3099456cf5a`,
committed in `11f45428` before every sealed arm.

## Decision

**GO** under the predeclared rule. The 13-case panel passes G1, G2, G3 and
G5; the full 464 passes G4 with the summed raw truth score up by
**+6,092.6441** and no case worse than **-0.0038** in `M`. The feature stays
default off; this is not a P1 pass or a QMET! claim.

## Experiment

`A0` is the default build; `A1` is the same commit with
`haplotype-owner-experiment`. Same source, ordinary invocation, empty child
environment. `M = min_t fraction` from the repository evaluator
(`score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`).

Panel (13 cases, each arm twice; both repetitions byte-identical for both
arms):

| case | role | A0 M | A1 M | delta |
| --- | --- | ---: | ---: | ---: |
| equal_strains-s014 | primary | 0.6489 | 0.9349 | +0.2860 |
| minority_30pct-s014 | secondary | 0.5063 | 0.9943 | +0.4880 |
| complex_mixture-s010 | control | 0.8989 | 0.8989 | +0.0000 |
| complex_mixture-s013 | control | 0.9310 | 0.9310 | +0.0000 |
| adapter_tails-s011 | control | 0.6448 | 0.6448 | +0.0000 |
| complex_mixture-s008 | control | 0.9344 | 0.9344 | +0.0000 |
| equal_strains-s000 | control | 0.9952 | 0.9952 | +0.0000 |
| clonal-s000 | control | 0.9998 | 0.9998 | +0.0000 |
| equal_strains-s007 | held out | 0.9966 | 0.9966 | +0.0000 |
| complex_mixture-s005 | held out | 0.9953 | 0.9953 | +0.0000 |
| pcr_jackpot-s000 | held out | 0.0412 | 0.0412 | +0.0000 |
| hcv_v3_15pct-s008 | held out | 0.9982 | 0.9982 | +0.0000 |
| complex_mixture-s000 | held out | 0.6717 | 0.9866 | +0.3149 |

Gates on the panel: G1 PASS, G2 PASS, G3 PASS (every control and held-out
case within 0.01 of A0), G5 PASS.

## Full 464

| quantity | value |
| --- | --- |
| A0 raw truth sum | 4,050,579.1073 |
| A1 raw truth sum | 4,056,671.7514 |
| delta | **+6,092.6441** |
| cases worse / better / tied on M | 2 / 7 / 455 |
| worst M change | -0.0038 (`complex_mixture-s003`) |
| best M changes | +0.4880 `minority_30pct-s014`, +0.3149 `complex_mixture-s000`, +0.2860 `equal_strains-s014`, +0.0554 `minority_30pct-s004`, +0.0156 `complex_mixture-s015` |

Second worse change: -0.0004 (`complex_mixture-s007`). G4 PASS (no M drop
above 0.05; sum not down).

## Notes

- The predeclaration prose says "Panel (14 cases)"; its enumerated roster has
  13. Every enumerated case was run; none was added or dropped after the
  declaration.
- A0 output is byte-identical to the reconciled base on 464/464 cases, so the
  default build is unchanged.
- `complex_mixture-s010` output is byte-identical between the arms;
  `complex_mixture-s013` differs in contig choice but not in `M`.
- The two prior large losses (`complex_mixture-s010`, `-s013`, both -0.9)
  are gone; the only remaining regressions are -0.0038 and -0.0004.

## Evidence

`/tmp/opencode/Y27Ush-jshCHOLY4-20261222/evidence-owner-reservoir`:
`COMMANDS.txt`, sealed A0/A1 ELF binaries, panel and full-464 FASTAs and
stderr logs, per-arm `scores` JSON, the predeclaration copy and
`SHA256SUMS`.
