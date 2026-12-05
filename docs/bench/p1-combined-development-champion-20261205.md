# Combined terminal and discordant-breadth development champion — 2026-12-05

Development promotion only, not P1 qualification or a new P0 proof.
Preserve the signed alpha.8 P0 checkpoint and frozen MiCall. The combined
candidate uses one coherent assembler for all comparisons; no per-case
maximum over source versions is used.

Exact measured Rust source: `d619a7cdc60f03e2f408c922ab55a357457b2aaa`
(PR #884 stack). Native ELF SHA-256:
`b9adb3be9089338244757fa874daf0b9844539a292ffd20d39904d575cf0a7cb`.
Portable ELF SHA-256:
`d5e1597c1961e269edc1ef4edd483062c880f766f17f31dbbaf4727759073963`.
Previous champion: `4ddcdba60bc55aad6ca5af71f2db3aa0cacd855a`.
The promotion includes a source-only function-type alias for Clippy;
the rebuilt ELF has a different hash and is not represented as the
measured artifact.

Private evidence on marceline-dev: `/workspace/ivanka-development-20261205T0108Z/combined-matched-evidence.json`,
SHA-256 `e283a4fa83056ce1a410b46b939e4532f9c7b53edd598d2dfd5fc2e0f2ad43ee`. Native screens:
`/workspace/ivanka-development-20261205T0027Z/discordant-screen/results.jsonl` SHA-256
`cf4244d9d3f89f65e1094e03ec3c31d643bd26831c14c9ac4d899da03ec80763`;
`/workspace/ivanka-development-20261205T0027Z/discordant-physical/results.jsonl` SHA-256
`5ee8858f5e59b197544217145c9fa2ba3b990dc210ee272dc66236aed3da3605`.
Native comparison to the terminal predecessor: 463/464 identical,
one changed output retains both truth witnesses. All 198 physical
native outputs are identical to the P0 per-path baseline. Native
screens do not replace integrated physical qualification.

## Integrated development evidence

All 19 targeted candidate diagnostics succeeded. The 18 matched
covered-score comparisons have seven wins, eight ties, three losses,
mean delta +688.232. The three losses remain above
the 90% floor. HCV/V3 s007 had an earlier infrastructure failure and
has no matched successful incumbent observation.

| Original input | Prior champion | Combined | Delta |
| --- | ---: | ---: | ---: |
| clonal-s011 | 9848.235 | 9848.235 | +0.000 |
| complex_mixture-s000 | 7703.463 | 8949.794 | +1246.331 |
| complex_mixture-s003 | 6883.579 | 8506.469 | +1622.890 |
| complex_mixture-s005 | 6375.661 | 8939.724 | +2564.063 |
| complex_mixture-s008 | 6838.252 | 8520.888 | +1682.637 |
| equal_strains-s001 | 8418.773 | 8411.532 | -7.241 |
| equal_strains-s004 | 8734.185 | 8733.313 | -0.872 |
| equal_strains-s008 | 7897.307 | 8833.285 | +935.978 |
| equal_strains-s014 | 9063.373 | 9010.045 | -53.328 |
| hcv_hiv_15pct-s002 | 4889.028 | 4889.028 | +0.000 |
| hcv_hiv_15pct-s007 | 4904.050 | 4904.050 | +0.000 |
| hcv_v3_15pct-s007 | unavailable | 9514.033 | unpaired |
| minority_30pct-s008 | 7269.850 | 8881.030 | +1611.180 |
| minority_30pct-s010 | 5368.936 | 8155.467 | +2786.531 |
| minority_30pct-s014 | 9040.960 | 9040.960 | +0.000 |
| minority_5pct-s003 | 9788.354 | 9788.354 | +0.000 |
| minority_5pct-s004 | 9800.582 | 9800.582 | +0.000 |
| minority_5pct-s007 | 9836.083 | 9836.083 | +0.000 |
| strand_bias-s011 | 9814.165 | 9814.165 | +0.000 |

The development diagnostics used the guarded portable binary overlay;
the exact formal COPY image is not yet built. The bounded persistent
handoff pins that same measured source and plan SHA-256
`407de4a9fa5d96bdec68aa216cae2494d3d68c017d4b2f4bd75b7771cc6aa751`.
Do not count these diagnostics as formal image executions.

The compact index experiment is separate, not promoted here.
Its two HCV/HIV controls preserve scores, with mixed whole-container
RSS changes; the original inputs are selected for calibration replacement.
No RAM dominance claim is made.

## Admission and remaining work

All 464 admission witnesses have been independently acquired:
368 original inputs and 96 replacements. The selection is not adopted
and P1 is not passed. Exact selection SHA-256
`3476f575d78dc0ecd5891ea0dc1e414ec0d2bad9d2a55c9d11cb56e6fa6c9e31`; selected-input execution
inventory SHA-256 `42ec10cd541cf5148c8721fb0a944f8b5ea740ccb1db2c3007eee1da848f1b7d`.
96 replacement inputs require 576 same-input original rival arms;
two exact terminal failures are already verified and 574 are pending.
No parent rival reuse on replacements. Formal candidate and comparator
runs, all-r Psi and RAM gates remain open.
