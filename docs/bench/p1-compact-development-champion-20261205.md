# Compact ordered read-index development champion — 2026-12-05

Development promotion only: not P1 qualification, adoption of the selected
cohort, a new P0 pass, or a production release. Preserve the signed alpha.8
checkpoint, frozen MiCall, and all formal observations. The exact measured
source is `d004e1ee9e819ac94260859395badc8e4ba16c91` (PR #912), derived from
the preceding measured champion `1bb4bbe58e1e537ed8b8bcde617b31612b6074c3`.
The native ELF SHA-256 is
`d3a53d22a1e05e340dd926a72ef30975fc7390634370a1ec8f2c6954c8c52e84`;
the portable ELF SHA-256 is
`c1723d97eabcb30653f6a92107119f5aaa1977feea79a0f685e556b781f5135a`.
The promotion retains the exact measured Rust source and lockfile on top
of newer benchmark infrastructure.

A contiguous hit arena replaces one allocation per k-mer bucket. A
two-pass traversal preserves the original ordered hits inside every
bucket. No reference, truth, sample name, or target length is used in
assembly, and no scoring or resource rule changes.

## Independent native equivalence

All 758 direct CLI outputs are byte-identical to the scoped champion:
464 original synthetic inputs, 96 replacement inputs, and 198 physical
inputs. No errors or changed sequences. The eleven-case matched native
RSS panel shows reductions of 7.41–18.18%, median 11.66%. Native GNU time
RSS is a diagnostic only and is not the whole-container gate measurement.

## Frozen MiCall matched diagnostic panel

All six independently replayed guarded read-only overlay arms succeeded.
For each input, covered and uncovered final consensus CSV bytes and covered
score are identical between the two implementations. RSS is sampled
whole-container process-tree RSS, in bytes, not an exact kernel peak.

| Input | Scoped RSS | Compact RSS | Covered score | Worst observed rival RSS |
| --- | ---: | ---: | ---: | ---: |
| quality_decay-s000 | 451911680 | 449482752 | 9267.433426587919 | 449875968 |
| gc_dropout-s001 | 422350848 | 417206272 | 9287.479406919276 | 444801024 |
| strand_bias-s001 | 448364544 | 444063744 | 9289.538714991762 | 444637184 |

Each compact diagnostic satisfies the existing complete-row RAM bounds
against the frozen comparable rival receipts. These observations are not
formal image arms or a proof of cohort-wide RAM Ψ dominance. The quality
decay and strand bias margins are narrow; sampling variability and
downstream memory can matter. Passive RSS attribution found Python to
be the largest contributor at the highest sampled total for all 30
observed owners; the exact allocator-to-final-peak causal effect is not
established. No frozen MiCall changes.

The current formal scoped image remains a separate immutable experiment.
Do not mix its arms with a new candidate image. A subsequent formal
candidate needs an exact guarded image and its own candidate observations,
retaining verified same-input frozen rival observations.

## Pinned evidence on Marceline-dev

- `/workspace/ivanka-development-20261205T0536Z/compact-screen-summary.json`,
  SHA-256 `29a65ecbe75630b538caa6b5792c8e95852cd759f0e0f1cb62b041a961d16b00`.
- `/workspace/ivanka-development-20261205T0619Z/compact-integrated-verified.json`,
  SHA-256 `b9ba57f0a0be02be2a6950c8e03ab8d8b5ae9df211f1308889cfbefb84001f21`.
- Exact measured source CI workflow 47485155501 succeeded; canonical
  Rust tests, Clippy, formatting and reference isolation also passed.
