# PREDECLARATION v10: molecule-identity specificity of the per-placement copy cap

Owner: agent `YhUFbXtLZSSZuXb3B2iE3p-attempted`.
Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Host: `marceline-dev` (verified with `hostname`; this Ivanka P1 front is
authorized there).
Repository: <https://github.com/ottojung/ivanka.git>.
Base: `work/x0Ksvf-amp-vs-independent-20261213` tip
`2f5bc4d55b09c12025de2456c372454675b3c134` (two Python-only commits on the v4
tip `b78b17df4952137f083ee7e81e422a1f4582ceee`; no Rust diff from
`b78b17df`). New branch: `work/x0Ksvf-amp-specificity-20261213`.

Hashed and recorded BEFORE any declared v10 case was generated or any v10
arm ran. Only in-memory/unit checks, builds and one deleted non-matrix
generator+arm smoke on an undeclared seed ran before this hash.

## Reconciliation (newest durable state read, not repeated)

- Board: the newest terminal handoff for this issue is the v4 cap-boundary
  NO-GO (655 sealed arms, evidence `1348/1348` verified; branch
  `work/x0Ksvf-cap-boundary-20261211` at `b78b17df`; no PR). v4 is not
  reopened and no v4 case or arm is rerun here.
- v3 GO at `b2374b84`: separating set `[32,128,256,512]` over the core pools
  (NOT 16, NOT 1024). Caps 32 and 128 are exercised here; 256/512 are not,
  because no sealed binary for them is retained in any current bundle and the
  dense copy scale (max ~57 copies per molecule) cannot bind them.
- T2y9 (`T2y9Fb0AoUMQ7m9Xep89s0-emergency`, newest 2026-12-12T01:28Z): the
  merged default-off late-fork-append feature measured GO for spot-panel
  review on the canonical 112-case native panel; no lawful integrated
  frozen-MiCall grant exists here, so nothing in that line is duplicated.
- jshCHOLY (`jshCHOLY4i9mLYkjfdFyPv-cervical`, newest 2026-12-11T18:22Z): a
  default-off residual-fragment-emission feature is pushed at `378acf9b`
  with native-only validation; its `pcr_jackpot-s013` analysis and the
  `coverage_hole` line are not duplicated here.
- Concurrent durable-but-unposted x0Ksvf work exists (v5 boundary, v5
  mechanism, v5 amp-vs-independent, v6 depth/width, v8 extension index, v9
  cap ladder, repeat exchange, reconciliations). Their reports were read and
  none of their matrices is repeated. The board write endpoint has been
  returning Skrynia HTTP 507; if it still does, the pushed predeclaration
  commit is the durable pre-arm record (same disclosed precedent).

## Question

The cap rule admits a seed/base only with two entries of different molecule,
each at most `COPY_CAP` copies per `(molecule, placement)`. Does that rule
actually distinguish **PCR amplification bias** (many copies of one molecule)
from **independent fragment evidence** (many distinct molecules), or is it an
aggregate-depth limit that discards both alike?

Holding the reads byte-identical and changing only the `UB:Z` UMI header
token answers this causally: the assembler's sequence input is unchanged, so
any score difference is attributable to molecule identity alone.

## Truth-blind case set

All cases are regenerated deterministically from the pinned pool parameters;
the transforms read only FASTQ headers, never truth.

- Dense jackpot `jackpot-dense` (M=520 molecules, 20000 pairs, fixed 270-nt
  inserts), fresh seeds `13016,13017,13018`.
- Sparse jackpot `jackpot` (13 molecules, 10000 pairs), fresh seeds
  `13019,13020`.
- Positive control `independent-dense` (M=520, one pair per molecule), seed
  `13016`.
- No-UMI identity control, ordinary `pcr_jackpot` 2000 pairs, seed `13021`.

Freshness: all 42 durable `PREDECLARATION*.md` files under `/workspace` were
searched for the seed literals 13016-13021; none contains any of them.
Known claimed ranges include 900-1103, 1104-1211, 1400-1407, 2048-2055,
3000-3017, 8192-8216 and 12000-12015.

## Transforms (UMI header only; read sequences, qualities and names unchanged)

- `EXACT`: original UMIs.
- `SPLIT`: every pair gets a unique UMI (canonical base-4 encoding of its
  index, skipping any value already present), so each molecule has one copy.
- `SPLIT-TOP`: only the most abundant molecule is split alternately between
  two unused UMIs, halving its per-placement copies.
- `MERGE`: every pair is relabeled with the most abundant molecule's UMI, so
  the whole case is one molecule.
- Sparse cases: `EXACT` and `SPLIT` only.

## Binaries and arms

Sealed v4 binaries (copied read-only, verified by sha256):

| arm | sha256 |
|---|---|
| off | `3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd` |
| on16 | `18b7da7c12cbe70b73308a9abea26873568f0fa8e65020e30bbd7d93dff661e7` |
| on32 | `a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7` |
| on64 | `bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83` |
| on128 | `f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694` |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, 900 s wall, RLIMIT_AS 4e9, RLIMIT_CPU 2400, no retries.
Outputs are sealed by digest before any truth is opened; scoring is the
canonical single-truth `score_panel` (`raw_multitruth_alignment.py` sha256
`59d4ed55...`).

Arms: dense 3 seeds x 4 transforms x {off, on16, on32, on64, on128} = 60;
sparse 2 seeds x 2 transforms x {off, on64, on128} = 12; control 5; no-UMI
identity 2. Total 79 unique arms.

## Predictions

- P1: dense `EXACT` on16 is empty (delta <= -1000), on32 >= -50, and on64/on128
  exactly 0.00 (cap non-binding at max ~57 copies).
- P2: dense `SPLIT` on16 >= -50, and `SPLIT`(on16) - `EXACT`(on16) >= +1000.
- P3: dense `SPLIT` on32/on64/on128 >= -50.
- P4: dense `SPLIT-TOP` on16 <= -100 and on32 >= -50.
- P5: dense `MERGE` on16/on32/on64/on128 <= -1000 (single molecule is
  inadmissible, so the assembly is empty).
- P6: `POS-DENSE` on16/on32/on64/on128 >= -50 (one copy per molecule).
- P7: identity: `off` is byte-identical across the four dense transforms of a
  seed (labels cannot affect the feature-off build), and no-UMI `off` == `on64`.
- P8: sparse `EXACT` on64/on128 <= -100 (cap binds at ~770 copies/molecule)
  while sparse `SPLIT` on64/on128 >= -50.

## Binding decision rule

GO iff G1-G8 all hold; otherwise NO-GO with every failing gate named.

- G1 `arm-invalid`: 79/79 unique arms rc 0 with an output file present, and
  every nonempty output sealed.
- G2 `identity-mismatch`: P7 identity checks hold.
- G3 `positive-control-suppressed`: P6 holds.
- G4 `cap-not-molecule-specific`: per dense seed,
  `SPLIT`(on16) - `EXACT`(on16) >= +1000, and the mean >= +1000.
- G5 `molecule-preservation-failed`: P3 holds on every dense seed.
- G6 `titration-mismatch`: mean `SPLIT-TOP` on16 <= -100 and mean on32 >= -50.
- G7 `cap64-or-128-regression`: dense `EXACT` on64 and on128 >= -50 on every
  seed.
- G8 `sparse-discrimination-failed`: P8 holds on every sparse seed.

G4 is the primary discrimination: a GO means the cap's suppression tracks
copies per molecule, so it separates amplification bias from independent
fragment evidence; a NO-GO on G4 means the cap suppresses both alike and is
an aggregate-depth limit instead.

## Decision meaning and limits

Native-only synthetic evidence: no MiCall integration, container, physical
data, qualification, Psi, admission, promotion or enablement claim. The
feature stays default-off and is not proposed for integration by this
experiment. Exact UMI equality is the declared molecule identity; the
`umi-collision`/`umi-error` pools bound that assumption elsewhere. The base
has the known extension-gate overhang-index defect (overhang ids are read
indices, labels are per pair), so this measures the rule as implemented at
the pinned base, not an idealized rule. One insert length and HXB2-derived
truth; no universal amplification threshold is claimed.

## Artifacts

`evidence/PREDECLARATION-v10.md` (+ `.sha256`), `evidence/bin/` sealed
binaries, `out-v10/` sealed FASTA + `SEAL.sha256` + `runs.jsonl` +
`case-manifests.json` + `molecule-labels.json` + `validity.json`, analysis
outputs, `REPORT.md`, `COMMANDS.txt`, `SHA256SUMS`.
