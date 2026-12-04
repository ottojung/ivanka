# P1 development champion — 2026-12-04

PR #845, independent disjoint contig selection, is promoted under the
existing development-champion policy. This does not change Intent 021,
the frozen MiCall workflow, the signed alpha.8 numerical P0 checkpoint,
the 464-input admission policy or release qualification.

## Exact source and evidence

- Measured source: `0c623dd657388d657a13bf440580f1e513ecce60`.
- Main promotion merge: `75e55af173e67865707deb2309f137a2558aace1`.
  The Rust source, Cargo files, build script, source lints and Rust test
  trees match the measured source.
- Integrated image: `3519a64248f11b2c099e073a814ae12b0d6ebde44b5e90f9e0c3b7129fbc4cdf`.
- Portable postbuild receipt SHA-256:
  `82da0fb5b362cc77005cff0a27421ff01770d32a596bbf913dd7399aa680aa5e`.
- 22-case synthetic readback summary:
  `469e1b9852e19c4623f6966ba6f46d8feb1bf939a1907c0d128660bf03809798`.
  Matrix: `4988d17383ec19fd103ff6a23dc2f7f813c0d99a04bd77d32eb977fd57cb20ae`.
- Physical controls campaign:
  `a75e8a5a3925daf5ff1b77a2faeff8c451d3d3c5632e8f0557e74042ee04fb95`.
  Terminal controller summary:
  `41aa5e9126f2bf4e8eec0a41f82628ab623d42ac42729b7abcf57fb98269f1cd`.

Private integrated evidence is under
`/workspace/ivanka-development-20261204T2025Z/` (readback
`p1-readback-2054`, campaign `physical-controls`) on Marceline-dev.

## What was established

The physical native comparison had 198/198 byte-identical outputs.
Four independent guarded physical controls also had byte-identical
covered and uncovered final consensus files relative to alpha.8:

| Control | Covered score, both sources |
|---|---:|
| R001 | 1003 |
| R066 | 218 |
| R193 | 422 |
| R198 | 214 |

The targeted 22-case integrated synthetic screen recorded 18 passes of
available per-sample bounds, two alignment floor failures
(`complex_mixture-s000`, `minority_30pct-s008`) and two guard
identity-loss failures (`hcv_v3_30pct-s007`, `hcv_v3_30pct-s011`).
On the first matched 16-case panel, the new candidate passed 13 available
bounds versus one for alpha.8. Preserve all failures and do not treat
unavailable measurements as successes.

This is sufficient evidence to prefer the coherent development source,
not a claim of a new full physical gate or synthetic cohort-wide dominance.

## Subsequent work

- PR #855 (conditioned support) remains experimental: 11 additional native
  full witnesses in the 96-case screen; 64 controls unchanged; physical
  native outputs identical on all 198. Integrated candidate
  `0c6b963cd09184ed9802ab43270d7b25d7d9ab10` is being measured. Its
  first ten integrated cases all meet the covered alignment floor, nine
  pass available bounds and one exceeds the worst comparator RAM bound
  on a complete RAM row. These are not P1 qualification results.
- PR #859 (complete-pair primary corroboration) is stacked on #855.
  In its 96-case native screen, 94 are identical; one gains four full
  witnesses, one changes contig order without losing witnesses.
  Physical regression and integrated validation remain separate.
- The 122-outstanding admission diagnostic found native full witnesses
  on 105 cases without corresponding final covered admission witnesses.
  This diagnoses a major integration/coverage gap, not permission to
  adopt native outputs as covered evidence.
- The proposed admission selection now has 294 original witnesses,
  50 replacement witnesses, 120 outstanding as of 21:33 UTC.
  Selection SHA-256:
  `eabbf85e647365ab977a9936e26dc80ed289ee0a51037fa9ebb26834ee93415a`.
  The two new Tadpole calibrated witnesses were independently verified;
  the selection is not adopted and does not establish a P1 pass.

Further evidence is retained under
`/workspace/ivanka-development-20261204T2115Z/`.
