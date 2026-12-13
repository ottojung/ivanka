# PREDECLARATION v13: molecule-majority extension consensus

Agent: `ZKKO06SuNgqh2v7DKNIfeU-weren` (SubQ Savant 1.4 Free). Host:
`marceline-dev` (`hostname` verified; the issue places this Ivanka P1 work
there and no comment gives a contrary host direction). Repository:
<https://github.com/ottojung/ivanka.git>. Isolated clone
`/tmp/opencode/ZKKO06-x0Ksvf-independence-20261213/ivanka`, branch
`work/x0Ksvf-molecule-majority-20261213`, base
`work/x0Ksvf-gate-attribution-20261213` tip `e4868e7e` (itself the v12 base
plus the independently selectable seed/extension gates). `origin/main` was
fetched and is `4c18b9ea`. No shared checkout was edited.

This is a native-only, reference-blind, default-off experiment. It is not an
integration, enablement, qualification or MiCall-panel proposal. AGENTS.md and
`docs/intents/021-alignment-ram-qualification.md` were read at `origin/main`.

## Recovery: the durable continuation is newer than the v4 handoff

The complete issue was read. The last board-visible delivery is the v4
cap-boundary NO-GO (`PREDECLARATION-v4` sha256 `a8b86889...`, branch
`work/x0Ksvf-cap-boundary-20261211` at `b78b17df`). The board write endpoint
has returned Skrynia HTTP 507 since 2026-12-11, so the Dec 12-13 continuation
exists only in pushed branches and sealed bundles. It is reconciled here from
the hash-verified verification record
(`docs/bench/x0Ksvf-pcr-jackpot-verification-20261213.md` on
`work/x0Ksvf-reconcile-20261213`) and the sealed v12 report, and is not
repeated:

- v4 NO-GO: B1 PASS; B2 FAIL (dense jackpot mean -112.40, seed 1082
  -1798.47); B3 PASS (core separates 32/64/96/128, NOT 16, so the lower cap
  boundary is in (16,32]); B4 PASS; B5 FAIL (width saturated). Pooled safe
  mean +1854.71.
- v5 verified the seed-1082 case as a representation event: caps 64/96/128
  are byte-identical, per-molecule pair maximum 57 < 64, and OFF/ON64 recover
  the same 9140 truth 31-mers (lost 0, gained 0, kept 100% read-supported).
- v6 found the cap boundary depth-dependent (at 80000 pairs ON64 was empty
  8/8 while ON96 equalled OFF), and the width-headroom boundary between 520
  and 780 molecules.
- v7 found ON64 == ON96 == ON1024 byte-identically on every effect seed,
  deterministic repeats, and a fresh panel 0/16: the residual effect is a
  path-selection lottery at or above cap 64, not a cap artifact.
- v8 (extension read-id/pair-index fix) was NO-GO; v9-v11 are the remaining
  cap-ladder/specificity continuation, all NO-GO.
- v12 NO-GO: G1 PASS, G2 FAIL (dense use +578.75, so v8's dense regression did
  not reproduce), G3 FAIL (only M-unreproduced: neither gate alone explains
  it), G4 PASS (independent +8096.69, 12/12 positive). The extension gate
  dominates the seed gate (`use` == `ue` on every dense and independent
  score); seed 1082 is a chaotic path-selection event removed by every UMI
  arm.

Ruled out by that record: cap truncation at 64 on the dense effect seeds,
cap-1024 artifacts/nondeterminism, the seed gate as the dominant component,
and a general dense-jackpot regression. Not settled: why extension chooses a
different allele/path at all when the cap does not bind. The read-only
fragment-signature seed experiment (`work/x0Ksvf-fragment-signature-20261212`,
seeds 1400-1407, predeclaration sha256 `65178ab2...`) is a different,
already-predeclared mechanism and is NOT repeated or reused here.

## Question and hypothesis

The extension consensus currently chooses each base by **raw read majority**
(`rank` is the base with the most reads); distinct molecules are used only for
the coverage floor and the coordinate gate. Amplified copies of one molecule
therefore still multiply their vote for the winning base and for the allele
ratio. This is a different code path from the copy cap (which limits
admissibility) and from the seed/extension gate attribution (which selects
which gate is enabled).

**H13:** on amplification-dominated panels, ranking extension alleles by
distinct molecule count first (then reads), and applying the allele ratio to
molecule counts, reduces PCR-jackpot floor loss relative to the both-gates
rule without losing independent-fragment recovery.

Mechanism under test: `M-rank`. Predictions:
- P1: sparse jackpot is at least as suppressed as `use` (molecule rank is not
  dominated by one amplified molecule).
- P2: independent-dense recovery is preserved (each independent molecule has
  one pair, so molecule rank equals read rank there).
- P3: dense jackpot does not regress relative to `use`.
- P4: clonal output stays suppressed.
- P5: the feature is not inert: at least one output differs between `use` and
  `usemaj`.

## Exact feature semantics

New default-off feature `umi-molecule-majority`, implying
`umi-multimolecule-strand-experiment` (both coordinate gates on). Only
`choose_extension_molecules` changes:

- `rank` = argmax over A,C,G,T of `(distinct molecules, read count)`, ties to
  the lowest base index (identical to the read-majority tie rule).
- coverage floor: `max(reads[rank], 15 * molecules[rank]) >= min_cov`
  (unchanged formula, applied to the chosen base; `SOLID = 15` unchanged).
- allele ratio: `molecules[rank] >= min_ratio * max_{j != rank} molecules[j]`
  (read-majority uses the two largest read counts; `min_ratio` unchanged).
- fork detection, extension coordinates, copy cap, seed gate, read handling
  and every default path are unchanged. With all molecules distinct (no-UMI
  reads) the rule is identical to read majority.

## Cases, seeds and arms

Fresh seeds 7000-7042, unclaimed by every durable x0Ksvf predeclaration
(claimed ranges include 900-1103, 1104-1151, 1116-1211, 1400-1407,
2048-2055, 3000-3017, 6000-6030, 8192-8216, 920-935, 992-1039). Truth is
hidden inside each case and opened only after sealing.

| panel | pool | molecules | pairs | seeds |
|---|---|---|---|---|
| sparse | jackpot | 13 | 10000 | 7000-7007 |
| dense | jackpot | 520 | 20000 | 7008-7023 |
| independent | independent | 520 | 520 | 7024-7035 |
| clonal | jackpot | 1 | 10000 | 7036-7037 |
| independent-sparse | independent | 13 | 13 | 7038-7041 |
| noumi | none (identity) | - | 2000 | 7042 |

Arms (rebuilt from this branch, empty environment, reads-only argv):
`off` (no UMI feature), `use` (`umi-multimolecule-strand-experiment`),
`usemaj` (`umi-molecule-majority`). 132 declared arms.

## Metric

Canonical single-truth `score_panel` score per case (the sealed v2/v3/v4
metric), delta = arm score - `off` score on the same case. `truth31_union_recovery`
is a diagnostic, not a binding metric. GO/NO-GO is evaluated after every arm
is terminal and sealed.

## Binding GO rule (G1-G7)

- **G1 integrity:** 132/132 unique records, all rc 0, no timeout,
  `SEAL.sha256` verifies, and the no-UMI identity case is byte-identical
  across `off`/`use`/`usemaj`.
- **G2 sparse-jackpot suppression (primary):** mean delta `usemaj` <= -100,
  at least 7/8 deltas <= 0, and mean(`usemaj`) <= mean(`use`) + 50.
- **G3 independent-dense recovery:** mean delta `usemaj` >= +50, no delta
  < 0, at least 10/12 deltas > 0.
- **G4 dense-jackpot non-regression:** mean(`usemaj` - `use`) >= -50 and
  mean truth31(`usemaj`) >= mean truth31(`use`) - 0.005.
- **G5 clonal suppression:** `usemaj` delta <= -100 on both clonal seeds
  (an empty output counts by its score).
- **G6 non-inert:** at least one sealed output differs between `use` and
  `usemaj` across all panels.
- **G7 pooled safe mean:** over {independent-dense, dense, sparse,
  independent-sparse} mean delta `usemaj` >= -10.

GO iff G1-G7 all pass. Otherwise NO-GO with every failing gate named. A NO-GO
is a complete result: the mechanism is rejected or the feature is inert, and
no threshold is tuned afterwards. The feature stays default-off either way.

## Limits

Native-only synthetic evidence on one HXB2-derived truth and the fixed
270-base fragment length. No MiCall, container, physical data, integrated
panel, RAM, timing, qualification, promotion or default-enablement claim. UMI
tokens are benchmark-only read-derived labels; the assembler receives no
truth, label, seed or UMI argument. Exact UMI equality is assumed to be
molecule identity, bounded by the existing collision/error pools. The dense
panels are one depth/copy scale; v6 showed the cap boundary is
depth-dependent, so these arm means do not transfer to another depth.
