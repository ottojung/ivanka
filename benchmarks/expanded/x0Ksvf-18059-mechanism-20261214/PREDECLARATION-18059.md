# Predeclaration: mechanism isolation of the dense-jackpot cap-64 CONTENT case seed 18059

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `WLrFRYSLzHYhHNvR05X0eA-suffering` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, my own isolated clone
`/workspace/WLrFRYSLzHYhHNvR05X0eA-suffering-x0Ksvf-18059-20261214/ivanka`;
no shared checkout is edited. `origin/main` `b0acd35e` fetched; AGENTS.md and
`docs/intents/021-alignment-ram-qualification.md` read at it.

## Status of this predeclaration

Written and hashed **before any declared case was generated or any declared
arm ran**. The only work done before it: source reading, fetching, cloning,
building the declared binaries, and reading already-sealed public evidence.
The board POST of this text is attempted first; the Skrynia board has returned
HTTP 507 to board writes throughout 2026-12-11..14, so if it fails the
committed and pushed copy of this file (with its sha256) is the durable
pre-arm record, exactly as in the disclosed prior board outage. Board reads
work.

## What is already settled (read, verified, not repeated)

- The 2026-12-12 v4 cap-boundary handoff was NO-GO: B2 failed on
  `jackpot-dense` mean -112.40 (15/16 exactly 0.00, seed 1082 -1798.47), B5
  failed on a saturated width panel.
- Seed **1082 is resolved and consumed**: the copy cap is non-binding there
  (max per-placement copies 56, label bound 57), caps 64/96/128/256 are
  byte-identical, molecule-weighted support alone is inert, the strand
  admissibility rule is causal, and the -1798.47 linear delta is a
  contig-linearization representation effect (identical canonical truth
  31-mer content; doubled-contig delta -30.97; +1688.00 on the corrected
  index). It is **not** rerun here.
- The dense-jackpot representation discriminator on 64 fresh seeds named
  **seed 18059** as the one fresh CONTENT case: `d_lin` -2794.97,
  `d_circ` -337.25, truth31 0.946638 -> 0.948088, ON contig 432 nt longer,
  OFF[0:2830] dropped and 3262 nt appended after OFF[2830:9166]. Its stated
  next action is to trace this case; that is this study.
- v5 gate attribution on a separate fresh dense panel found the extension
  coordinate gate alone reproduces every ON64 truth loss (15/15) and the
  seed gate alone is truth-neutral (16/16). 18059 was not in that panel.
- No prior case, output or run record is reused. The 18059 case reads were
  retired after their manifest digests were recorded; this study regenerates
  them deterministically from the recorded manifest parameters and verifies
  every digest against the recorded manifest before any arm (G0).

## Fixed source

`work/x0Ksvf-gate-attribution-v5-20261214` @
`360fa1e0fef36cadf5f4c895a8b37429220cbd90` (the v5 tip). No source is
changed by this study. It carries the independently selectable
`umi-seed-coordinate-gate` and `umi-extension-coordinate-gate` features, the
cap variants, and `umi-decision-trace`. Release binaries are built with
`--locked`, `CARGO_TARGET_DIR` outside the repository, `CARGO_INCREMENTAL=0`:

| arm | features | sha256 |
| --- | --- | --- |
| off | none | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on64 | `umi-multimolecule-strand-experiment` | `07b6ffe9205ff6a6be014e4d3f8a397576bad955967306f996c587b022a2fcdd` |
| us | `umi-seed-coordinate-gate` | `86ee7468eaed05af18cd07671a195f22323332c9b7fb1a098929f5c8bee133b9` |
| ue | `umi-extension-coordinate-gate` | `5d8dad01aa1523c680a478fe51acff5c7c83554714389f7133d9114787538d64` |
| on128 | `umi-copy-cap-128` | `91f91959f2da00a338f2cddfd0cc0675194179bb49a593aab7a5d3603fd89525` |
| on16 | `umi-copy-cap-16` | `fa92f2ce8e7b56b5675632e97e8cd394cbf1e0e04e095790ee64b954d4bff9c2` |
| trace | `umi-decision-trace` | `e313646669c9f3d30464ed156b10ce76100f2ae15990a5f48337b280a894fda4` |

`off` and `us` reproduce the sealed v5 binary hashes exactly. The
extension-enabled hashes differ from v5's because v5's extension binaries
predate its own `c8b48215` seam fix while these are built from the fixed tip;
v5 verified that fix behaviorally inert when the extension feature is enabled.
The binary identities are recorded, not assumed.

## Fixed panel (manifest digests pin the cases)

Dense-jackpot cases are `pcr_jackpot`, `pcr_jackpot_umi_v1`, pool
`jackpot`, 520 molecules, 20000 pairs, 150-base reads. Their recorded
manifest read/truth sha256 (from the sealed prior `case-manifests.json`) are:

- target `pcr_jackpot-jackpot-m520-s18059`:
  R1 `29fe15c0503aaa89eeeea4d1fc9e3f201a4510ba3f24d2951b87279a5e7876a0`,
  R2 `6eafe7b5a6472a18d27b5749c10da7614a2894bfd3fffa491d38f14a8ae9c855`,
  truth `dad339daeac6b9240af9328d566080ab46b5012fbb1a5af6cadb04da2f999bda`,
  labels `ac8fd68e9e52b270bb09a1b3278d34c6a1c027675157df4145b9938b0b53fe39`.
- zero control `pcr_jackpot-jackpot-m520-s1083`:
  R1 `b0e3fc36b9f21fb49610c0ba9059b57a15139666a3f30545eca6124f4b236a9c`,
  R2 `8b4359b5d99506edd71f9bd80155e657c55111142b5a39441bc2b850868e5c1a`,
  truth `bc1ad8bcb4312bf6dcf4173295ad59bff7ef73fef57e9436ff568d203315447d`.
- representation control `pcr_jackpot-jackpot-m520-s18032`:
  R1 `f07016fa358cfa72f5811072417a290d38647e889085d23abe3e9ad54c07a2f8`,
  R2 `929bfd9282f758076b4dcb6127646f551caa46c5587044ff34693d68d10c6451`,
  truth `af40cf13df8c40411d5890c3258ea7a3aa3e51495fdc22d36ab8dd21e3f5eccf`.
- no-UMI identity case, fresh seed 24100 (standard `pcr_jackpot`, no UMI
  mode), generated once and pinned by its own manifest digest.

If any pinned digest mismatches, the study stops before any arm (G0) and
reports the exact mismatch rather than substituting a case.

## Declared arms (17, bounded)

- 18059: `off`, `on64`, `us`, `ue`, `on128`, `on16`, `trace` (7).
- 1083: `off`, `on64`, `us`, `ue` (4).
- 18032: `off`, `on64`, `us`, `ue` (4).
- 24100 (no UMI): `off`, `on64` (2).

Every invocation is `--reads1 R1 --reads2 R2 --output OUT`, empty
environment, reads only, 900 s wall, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400. All
outputs are sha256-sealed (`SEAL.sha256`, `sha256sum -c` rc 0) **before**
hidden truth is opened.

## Metrics

- Canonical single-truth `score_panel` (+1/-1/-2/-1 local alignment).
  `d_lin = S(ON) - S(OFF)`; origin-invariant `d_circ = S(ON+ON) - S(OFF+OFF)`.
- `truth31`: fraction of canonical truth 31-mers covered by the contigs.
- Structural descriptor of the target ON64 contig: rotation `r` = longest
  prefix match of ON against a rotation of OFF; tail `T`; duplication length
  `D` = longest suffix of ON that occurs exactly in the ON prefix. `D >= 100`
  is REPEAT-structured, otherwise EXCHANGE-structured. Whether the duplicated
  interval corresponds to a genuinely repeated truth region is reported
  descriptively after truth is opened.
- Trace: `SEEDDEC`/`EXTDEC` record counts by reason and maximum copies.

## Binding GO/NO-GO rule (evaluated exactly)

- **G0 panel**: every pinned dense manifest digest matches. Otherwise
  NO-GO `panel-mismatch`.
- **G1 integrity**: all 17 declared arms exit 0 with non-empty output, 17
  unique records, `SEAL.sha256` 17/17 verified before truth is opened, and the
  no-UMI `off` and `on64` outputs are byte-identical. Otherwise NO-GO
  `integrity`.
- **G2 power / reproduction**: on the target, `|d_circ(on64)| >= 100` and
  `|d_lin(on64)| >= 50`. Otherwise NO-GO `target-not-reproduced` (the
  fixed source no longer shows the case; reported with exact values).
- **G3 metric controls** (on the sealed target OFF contig, offline): a pure
  rotation gives `|d_circ| <= 1e-6`, and deleting 1000 nt gives
  `d_circ <= -900`. Otherwise NO-GO `metric-controls`.
- **G4 controls**: on the zero control 1083, `|d_circ(on64)| <= 50`.
  Otherwise NO-GO `zero-control`.
- **G5 attribution** on the target, with
  `neutral(arm)` iff `|d_circ(arm)| <= 50` and
  `|truth31(arm) - truth31(off)| <= 0.001`, and
  `reproduces(arm)` iff `|d_circ(arm) - d_circ(on64)| <= 50` and
  `|truth31(arm) - truth31(on64)| <= 0.001`:
  - `EXT` iff `reproduces(ue)` and `neutral(us)`;
  - `SEED` iff `reproduces(us)` and `neutral(ue)`;
  - `BOTH` iff `reproduces(us)` and `reproduces(ue)`;
  - `INTERACTION` iff neither gate alone reproduces and neither alone is
    neutral;
  - otherwise `UNDETERMINED`, and the verdict is NO-GO `attribution`.
- **G6 cap check** (descriptive qualification): whether `on128` equals
  `on64` on the target, and the trace maximum copies, are reported; a
  difference is named explicitly and does not silently change the cap.

Verdict: `GO-M-<X>` for `X` in {EXT, SEED, BOTH, INTERACTION} iff G0-G5 all
pass with that attribution; otherwise `NO-GO` with the named failing gate(s).
The structure descriptor is reported and qualifies interpretation but does not
gate the mechanism verdict.

## Predictions (falsifiable, not the rule)

- P1: G0-G4 pass and the target reproduces the sealed jHSO deltas.
- P2: attribution is `EXT`, consistent with v5.
- P3: the cap is non-binding (`on128` == `on64`), consistent with the dense
  evidence.
- P4: the target ON64 is REPEAT-structured at the contig end (sealed
  analysis: ON64 = OFF[2830:] + OFF[16:3278] exactly, with a 448 nt terminal
  overlap `ON[-448:] == ON[:448]`), and the duplicated interval is checked
  against truth as a descriptive question.

## Limits

Native-only synthetic evidence on one HXB2-derived truth family. This is a
single-case mechanism isolation: it names the causal gate for one case and
does not estimate a rate. Exact UMI equality is the declared molecule
identity. No MiCall, container, physical data, integrated frozen panel, RAM,
timing, qualification, Psi, admission, promotion or default-enablement claim
is made. The feature stays default-off and is not proposed for integration.
