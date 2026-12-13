# PREDECLARATION v14: which coordinate gate suppresses PCR-jackpot amplification?

Agent: `GXxluSRKjnF3xeE6A1Z4cR-harvard` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1 work
there and no comment gives a contrary host direction).
Repository: <https://github.com/ottojung/ivanka.git>.
Base: `work/x0Ksvf-gate-attribution-20261213` tip `e4868e7e`, which is the v12
gate-factorization commit on `work/x0Ksvf-extension-index-20261213` `460afca9`,
itself on the v4 tip `b78b17df`.
Work branch: `work/x0Ksvf-sparse-gate-20261213`.
`origin/main` was fetched; `AGENTS.md`, Intent 021,
`docs/qualifications.md` and `docs/benchmark-specification.md` were read.

This is a native-only, reference-blind, default-off experiment. It is not an
integration, enablement, qualification or MiCall-panel proposal.

## Recovery: what is already answered

The live board still shows the v4 NO-GO because board writes have returned
Skrynia HTTP 507 since 2026-12-11. The newer durable continuation was read
from hash-verified bundles, not repeated:

- v5 cap boundary: the lower dense boundary at 20000 pairs is `(24, 28]`.
- v5 mechanism: seed 1082 is a path exchange with identical truth 31-mer
  content; caps 64/96/128 are byte-identical; per-molecule maximum 57 < 64.
- v6 depth/width: at 80000 pairs cap 64 empties the dense assembly while cap
  96 is inert; pure-independent width headroom lies between 520 and 780
  molecules.
- v9 cap ladder: NO-GO, sole failure G3 dense-cap-32 at 40000 pairs.
- v10 molecule-identity specificity: the cap responds to copies per molecule,
  but the coordinate half can reject label-independent evidence; sparse
  `SPLIT` seed 13020 assembled empty because every multi-molecule k-mer had one
  coordinate.
- v12 gate attribution at 20000 dense pairs: the extension gate dominates; the
  v4 dense regression does not reproduce; seed 1082 is path selection, not cap
  truncation.
- v13 molecule majority: inert on balanced panels (129/129 byte-identical).

The delegated dense-regression and width probes are therefore already
answered by v5-v13. Repeating them would duplicate sealed work. The smallest
remaining discriminating question is on the amplification side, which v12 did
not measure: **which gate actually suppresses PCR-jackpot amplification, and is
the coordinate-difference requirement necessary for that suppression?**

## Question

At the primary cap 64, on sparse PCR-jackpot amplification, is suppression due
to (a) molecule/read arithmetic plus the copy cap alone (`u`), (b) the seed
coordinate gate (`us`), (c) the extension coordinate gate (`ue`), (d) both
coordinate gates (`us` and `ue`), or (e) only their interaction (`use`)? Does
the same arm set stay constructive on an independent-dense positive control?

`D_arm` is the mean canonical `score_panel` delta of `arm` against `off` over
the 8 sparse seeds. A negative delta means amplification was suppressed.

## Named mechanisms

- **M-arithmetic**: `D_u <= -100` and at least 7/8 sparse deltas negative. The
  molecule/read arithmetic and cap alone suppress; neither coordinate gate is
  necessary.
- **M-seed**: `D_us <= -100` and at least 7/8 negative, while `D_ue > -50`.
- **M-ext**: `D_ue <= -100` and at least 7/8 negative, while `D_us > -50`.
- **M-both**: `D_us <= -100` and `D_ue <= -100`, each at least 7/8 negative,
  while `D_u > -50`.
- **M-interaction**: none of `D_u`, `D_us`, `D_ue` is `<= -50`, while `D_use <=
  -100` and at least 7/8 negative.
- **M-unreproduced**: `D_use > -50` or fewer than 7/8 negative.

Attribution hierarchy (exactly one class is reported): if `u` suppresses, the
class is M-arithmetic (the coordinate gates are not necessary); otherwise if
both `us` and `ue` suppress, M-both; otherwise if only `us` suppresses,
M-seed; otherwise if only `ue` suppresses, M-ext; otherwise if `use`
suppresses, M-interaction; otherwise M-unreproduced. "Suppresses" means
`D <= -100` and at least 7/8 negative; "not suppressed" means `D > -50`. A mean
in `(-100, -50]` is undecided and is never called attributed.

## Case cells

Sparse jackpot is the v4 amplification construction: pool `jackpot`, 13
molecules, 10000 pairs. Independent-dense is the v4 positive control: pool
`independent`, 520 molecules, 520 pairs.

| panel | seeds | arms |
|---|---|---|
| sparse jackpot (8) | 9000-9007 | off, u, us, ue, use |
| independent-dense (4) | 9008-9011 | off, u, us, ue, use |
| no-UMI identity (1) | 9012 | off, u, us, ue, use |

Total 65 arms. All seeds are fresh: every durable predeclaration reachable in
the evidence store and on the work branches was searched for 9000-9012 and
none claims them. No earlier matrix is rerun or rescored.

Cases are generated with `benchmarks.expanded.synthetic.generate_case` and
`PCR_JACKPOT_UMI_MODE`, exactly as the v4/v12 harness does, and every
`manifest.json` digest is verified before any arm.

## Arms

Compile-time features only; there is no runtime cap, gate, seed or truth
argument.

| arm | cargo features |
|---|---|
| `off` | none |
| `u` | `umi-molecule-experiment` |
| `us` | `umi-molecule-experiment,umi-seed-coordinate-gate` |
| `ue` | `umi-molecule-experiment,umi-extension-coordinate-gate` |
| `use` | `umi-multimolecule-strand-experiment` (implies both gates) |

The primary cap is 64 in every arm. The five sealed binaries are reused by
sha256 from the hash-verified v12 evidence (same host, no rebuild):

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| u | `29217796e3cd1957bea31b38f264ba114cd90924f2d294638d2f760247be6626` |
| us | `954c11fcea653914678ba7a05ca81a0b1e68813930f03981e50a5e37e4619099` |
| ue | `0a7f3694a1d2fe0a5881bc70fa6b3aa8dd3b0b168abd4fc1f3c57b974cdabe12` |
| use | `2d2a195d9f1f976e12a53ec76505189da2f6dafa952ac3225eb404211b426aa3` |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT`, with an
empty environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and
no retries.

## Metric and sealing

Outputs are sealed by sha256 before truth is opened. Scoring is the unchanged
canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`), post hoc. Delta is
the arm score minus the `off` score of the same case.

## Binding decision rule

- **G1 integrity**: 65/65 arms exit 0 with unique records and sealed outputs;
  SEAL 65/65 `sha256sum -c` passes; the five no-UMI outputs are byte-identical.
- **G2 sparse suppression reproduced**: `D_use <= -100` and at least 7/8
  sparse deltas negative.
- **G3 attribution**: the hierarchy reports M-arithmetic, M-seed or M-ext.
  M-both and M-interaction are named `G3-ambiguous`; M-unreproduced is named
  `G2-unreproduced`.
- **G4 positive control**: independent-dense `D_use >= +50` and 4/4 positive.

**GO iff G1-G4 all pass.** Otherwise **NO-GO** with the named failing gates.
All per-seed deltas, the copy scale and the labels are reported descriptively
whether or not binding.

## Predictions (non-binding)

- P1: the seed coordinate gate is the main suppressor of sparse amplification
  (M-seed or M-both), because seed support is where the cap lives under `us`.
- P2: `u` alone is not sufficient to suppress sparse amplification.
- P3: the independent-dense positive control stays positive for `use`.

## Stopping and honesty rules

Cases are generated once and verified. Arms run once; a nonzero exit is
recorded, never retried. No arm, case or output is discarded. If a script bug
is found before the first arm, only the script may be fixed; pools, seeds,
arms, caps, metric, gates and verdict rule may not change after this hash.
Truth is opened only after every output is sealed. No threshold is tuned and
no feature is enabled by default.

## Limits

Native-only synthetic evidence; exact UMI equality is the declared molecule
identity. No MiCall, container, physical data, integrated panel,
qualification, Psi, admission, promotion or enablement claim is made. The
feature remains default-off and is not proposed for integration.
