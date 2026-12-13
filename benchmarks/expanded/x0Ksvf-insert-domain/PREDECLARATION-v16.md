# PREDECLARATION v16: broadened insert geometry and the extension coordinate gate

Agent: `59zL0tP2TlLK0Ygu2x0rvz-days` (SubQ Savant 1.4 Free).
Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Host: `marceline-dev` (`hostname` verified; this Ivanka P1 front is authorized
there). Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/59zL0tP2TlLK0Ygu2x0rvz-x0Ksvf-jackpot-20261213/ivanka`; no shared
checkout is edited.

Base: `work/x0Ksvf-split-gate-20261213` tip `4014d75c` (the v15 study, on the
v14 tip `8e0a91ba`, the v12 tip `e4868e7e`, the v8 extension-index tip
`460afca9` and the v4 tip `b78b17df`). Work branch:
`work/x0Ksvf-insert-domain-20261213`. `origin/main` `5d98ac6f` was fetched and
`AGENTS.md` and `docs/intents/021-alignment-ram-qualification.md` were read at
that tip.

## Recovery (read and hash-verified, not repeated)

The live board's newest visible message is still the v4 cap-boundary NO-GO
terminal handoff (2026-12-12T01:13Z). Since 2026-12-11 the board write
endpoint has returned Skrynia HTTP 507, so the Dec 12-13 continuation exists
only in pushed branches and sealed bundles. It was reconciled from those:

- v11 (verified: `SHA256SUMS` rc 0, `SEAL` 25/25, 25 unique rc-0 records,
  remote tip `def82b0c`): at dense seed 1082 cap 64 the internal
  placement maximum is 56 copies (< cap 64), mate-overlap undecidability is
  1.48% (inside the fresh-control range), and ON64 is a rotation of OFF with
  the same 9140 truth 31-mers and truth span. Mechanism class EXT.
- v5/v12: the seed-1082 canonical delta -1798.47 is -30.97 after rotation
  normalization (representation effect); at the corrected extension index the
  dense path exchange is extension-gate dominated, the v4 dense regression
  does not reproduce, and seed 1082 is chaotic path selection.
- v15 (GO, `M-ext`): with every pair relabeled as its own molecule (`SPLIT`,
  cap cannot bind) on the sparse jackpot, the seed coordinate gate is neutral
  (`us` 0.00 on 8/8), while the extension coordinate gate still suppresses
  (`ue` mean -325.14, 8/8 negative, 6/8 empty). Its named smallest
  discriminating next experiment is this one: repeat the SPLIT comparison on
  a broadened-insert sparse jackpot panel (`umi_insert_range` 180-284), arms
  `off`, `ue`, `use`.

The dense seed-1082 cap-64 regression is therefore already classified as a
representation/path-selection event with a non-binding cap, so another score
matrix on it would repeat consumed evidence. This experiment follows the
durable continuation's named open question, the issue's core question: does
the extension coordinate gate distinguish amplification bias from independent
fragment evidence, or reject the latter because fixed-insert geometry
collapses coordinates?

## Question

Hold the reads byte-identical and relabel only the `UB:Z` UMI header token so
that every pair is its own molecule (`SPLIT`). Then every `(molecule,
coordinate)` placement has at most two copies (the two mates), far below cap
64. Does the extension coordinate gate (`ue`) still suppress the assembly
when fragment inserts are drawn from 180-284 instead of a fixed 270?

## Hypothesis (falsifiable)

- **H-GEOM**: broadened inserts create coordinate diversity, so `ue(SPLIT)`
  becomes permissive while `ue(EXACT)` still suppresses the amplified
  assembly. The v15 SPLIT suppression is then coordinate degeneracy of the
  fixed-insert geometry, not a rejection of independent-fragment evidence.
- **H-COORD**: `ue(SPLIT)` still suppresses. The extension coordinate
  requirement rejects label-independent evidence regardless of insert
  geometry.

## Truth-blind case set

All cases are generated deterministically from pinned pool parameters; the
transform reads only FASTQ headers, never truth.

- Sparse PCR jackpot, `EXACT`: pool `jackpot`, 13 molecules, 10000 pairs,
  seeds `9400-9407`, via
  `benchmarks.expanded.synthetic.generate_case(..., umi_mode=PCR_JACKPOT_UMI_MODE,
  umi_pool="jackpot", umi_molecules=13, umi_insert_range=(180, 284))`.
  Each original molecule keeps one `(start, insert)` for all its amplified
  copies, as implemented by the pinned generator.
- Sparse PCR jackpot, `SPLIT`: derived from the same-seed `EXACT` case by
  relabeling only the `UB:Z` token of both mates of every pair (v10/v15
  construction): pair index `i` gets the canonical 12-nt base-4 encoding of
  `i`, skipping every original or already assigned UMI (fallback
  `encode_umi(i + 1000000)`, hard error on collision). Read names, sequences
  and qualities are unchanged; hidden truth is copied byte-identically; the
  derived manifest records `transform=SPLIT`, the source case and manifest
  digest, `pairs=10000`, `umi_molecule_count=10000` and the new read digests.
- No-UMI identity: ordinary `pcr_jackpot`, 2000 pairs, seed `9408`.

Freshness: all 164 durable `PREDECLARATION*` files under `/workspace`, every
`PREDECLARATION*` file on every `origin/*` branch, and every live board page
were searched for the literals `9400-9408`; none contains any of them as a
seed (the single `/workspace` textual hit is a hexadecimal digest line in a v5
predeclaration, not a seed literal).

Every `manifest.json` digest is verified before any arm. The SPLIT transform is
independently checked to differ from EXACT in the `UB:Z` tokens only, and the
EXACT manifest is verified to record `umi_insert_range` `[180, 284]`.

## Arms, cap and binaries

Compile-time features only; there is no runtime cap, gate, seed or truth
argument. Primary cap 64 in every arm.

| arm | cargo features |
|---|---|
| `off` | none |
| `u` | `umi-molecule-experiment` |
| `ue` | `umi-molecule-experiment,umi-extension-coordinate-gate` |
| `use` | `umi-multimolecule-strand-experiment` (implies both gates) |

The four sealed v12 binaries are reused by sha256 from the hash-verified v15
evidence (same host, no rebuild; `git diff e4868e7e 4014d75c -- src/
benchmarks/expanded/synthetic.py benchmarks/raw_multitruth_alignment.py` is
empty):

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| u | `29217796e3cd1957bea31b38f264ba114cd90924f2d294638d2f760247be6626` |
| ue | `0a7f3694a1d2fe0a5881bc70fa6b3aa8dd3b0b168abd4fc1f3c57b974cdabe12` |
| use | `2d2a195d9f1f976e12a53ec76505189da2f6dafa952ac3225eb404211b426aa3` |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT`, empty
environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no
retries. Planned arms: 8 seeds x 2 transforms x 4 arms + 4 no-UMI = 68.

## Metric and sealing

All outputs are sealed by sha256 before truth is opened. Scoring is the
unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`), post hoc.
`delta(arm, transform, seed)` is the arm score minus the `off` score of the
same case. `D(arm, transform)` is the mean delta over the 8 seeds.

`Suppresses(A,T)` means `D <= -100` and at least 7/8 per-seed deltas `< 0`.
`NotSuppresses(A,T)` means `D > -50`. A mean in `(-100, -50]` is undecided and
is never called attributed.

## Binding decision rule

- **G1 integrity**: 68/68 planned arms recorded exactly once, rc 0, output
  present, `SEAL` 68/68 `sha256sum -c` passes; the four no-UMI arms are
  byte-identical; `off(SPLIT)` is byte-identical to `off(EXACT)` on every
  seed; every SPLIT case is verified to differ from its EXACT source in
  `UB:Z` tokens only, with 10000 distinct pair UMIs none equal to a source
  UMI and byte-identical hidden truth; every EXACT manifest records
  `umi_insert_range` `[180, 284]`. Failure name: `G1-integrity`.
- **G2 amplification reproduction**: `Suppresses(use, EXACT)`. Failure name:
  `G2-unreproduced`.
- **G3 geometry class**:
  - `M-geometry` if `Suppresses(ue, EXACT)` and `NotSuppresses(ue, SPLIT)`;
  - `M-coordinate` if `Suppresses(ue, SPLIT)`;
  - `M-inert` if `NotSuppresses(ue, EXACT)` and `NotSuppresses(ue, SPLIT)`;
  - `M-undecided` otherwise. Failure name: `G3-undecided`.
- **G4 cap non-binding under SPLIT**: `NotSuppresses(u, SPLIT)`. Failure
  name: `G4-cap-binding-under-split`.

**GO iff G1 and G2 and G4 and the G3 class is not `M-undecided`.** Otherwise
**NO-GO** with every failing gate named. All per-seed deltas, contig counts,
lengths and truth-31 recovery are reported descriptively whether or not
binding.

## Predictions (non-binding)

- P1: G1 passes.
- P2: `Suppresses(use, EXACT)` (sparse amplification suppression reproduces
  on broadened inserts).
- P3: `M-geometry`: `ue(SPLIT)` is permissive with broadened inserts.
- P4: `NotSuppresses(u, SPLIT)` (the cap cannot bind under one pair per
  molecule).
- P5: `off(SPLIT)` equals `off(EXACT)` byte-for-byte on every seed.

## Stopping and honesty rules

Cases are generated once and verified. Arms run once; a nonzero exit is
recorded, never retried. No arm, case or output is discarded. If a script bug
is found before the first arm, only the script may be fixed; pools, seeds,
insert range, arms, caps, metric, gates and verdict rule may not change after
this hash. Truth is opened only after every output is sealed. No threshold is
tuned, no feature is enabled by default and no sealed v5/v11/v12/v15 work is
rerun.

The board write endpoint has been returning Skrynia HTTP 507. The board post
is attempted exactly once; if it fails, this file's pushed commit is the
durable pre-arm record (same disclosed precedent as v10/v14/v15), and the
handoff is preserved in the evidence directory.

## Limits

Native-only synthetic evidence; exact UMI equality is the declared molecule
identity. The broadened insert range is a declared synthetic geometry, not a
claim about real library insert distributions. No MiCall, container, physical
data, integrated panel, qualification, Psi, admission, promotion or
enablement claim is made. The feature remains default-off and is not proposed
for integration.
