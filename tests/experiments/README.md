# Molecule-aware support (MAS) experiment — default-off, review only

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (PCR jackpot: distinguish
amplification bias from independent fragment evidence).
Base: `experiment/mas-anchor-wiring-x0ks-straining-20261209`
`c2bcbd092da31a13328bcb6b6f1f683628f15075` (proper `bc052d4f` rebased from
`8237bcb` onto `1d83e00c`); this increment stacks the recycle/refill gate.
Host `marceline-dev`. Owner `agent-S0K2q3m0Vno8tPLgfcKGkS-fast`.

## Status: NO-GO for merging, default enable, gate, MiCall, qualification

This branch is a review artifact only. It adds a default-off
`--mas-anchor` experiment (`Config.mas_anchor`, `Mas { min_anchors: 3 }`)
wired `Config` -> `Prepared` -> reservoir finish -> `retain_seeded` ->
`retain` -> `extension::verified` -> `evidence::eligible`, plus the
recycle/refill gate in this increment (see below). Default-off
(`None`) keeps the established record-counting path byte-identically
(`eligible == eligible_for` on the same inputs). No gate, scoring,
MiCall or qualification claim. Do not merge or enable by default.
Issue stays OPEN.

## Mechanism (sealed MAS, proper wiring, this gate)

Sealed evidence (victor): genuinely independent fragments extend
(+8.7–9.2 kb, 43–72 anchors), clonal one-locus pools add 0 bp under
MAS3, shuffled pools are the load-bearing limitation (see below).

Proper wiring (`bc052d4f`/`c2bcbd0`): `--mas-anchor` parsed in
`setup/cli`, stored in `Config.mas_anchor`, threaded through
`Prepared.mas` and reservoir finish into `retain_seeded`/`retain` and
`extension::verified`. Flag on: a pair votes only when its joined
fragment is an accepted candidate and the extending mate has a unique
maximal match at the contig right end (>=25 bp, <=1000 bp window,
either orientation); one vote per distinct extending-mate locus; floor
3 on extension-only k-mers. Flag off: verbatim `eligible_for` record
counting with 15/1% rank floor.

This increment closes the poles recycle bypass: `recycle::verified`
and `recycle::refill::verified` previously called record-counting
`eligible_for` while `recycle::apply` called `extension::extend`
directly, so a one-locus candidate refused by MAS was still recycled.
Now both take `mas: bool`; when set they use the same
`evidence::eligible_mas` (distinct-locus + complete-join witness,
floor 3) via `eligible_recycle`; `apply` extends/refills only from
that gated list. `refill` fail-closes under MAS: a novel refill
candidate contains no contig end to anchor against, so `eligible_mas`
is empty and nothing is refilled (explicit disposition, distinct log
`IVANKA_NATIVE_SEED_OMISSION_REFILL_MAS`). Default-off paths are
untouched and byte-identical.

## Pairing authenticity: explicitly NOT proven

The complete-join witness refuses shuffled partners whose joined
fragment is not the accepted candidate (C3 `shuffle` passes). However a
same-truth shuffle is sequence-coherent: shuffled R2 partners can still
reconstruct the same candidate sequence and, as the horseman panel
showed, create 6–8 spurious anchor loci that extend identically. Anchor
counting therefore separates amplification (1 locus) from independent
fragments (≥3 loci) under true pairing, but does **not** prove original
molecule/pairing authenticity — there are no UMIs and no additional
pair-metadata check in this tree. This remains a blocker for any
stronger claim; the option stays default-off.

## Overlap and sequencing (OUJ, incline, PR1113)

Production MAS touches `finish.rs`, `reservoir/finish.rs`,
`native_fragments/mod.rs`, `select.rs`, `extension/mod.rs` — the same
five files as OUJ phase-split successor `0610cde`. The mechanism is
kept composable: MAS is a separate `evidence::mas`/`eligible_mas`
filter called next to any phase filter in `extension::verified` and in
`eligible_recycle`, not a rewrite of OUJ logic. No OUJ code is
integrated here. Incline `f8c74f2` (merged `e02ae8b`) and PR1113
(`ff3409e` ranking/redundancy) touch finish/ranking paths; this branch
does not touch PR1113 files and does not integrate OUJ. Rebase onto
current main only for a clean stack; record old/new tips and
range-diff.

## Contents and validation scope

- `src/`: default-off `--mas-anchor` wiring + this recycle/refill gate
  (`extension/evidence/{mas,mod,scan}.rs`, `extension/mod.rs`,
  `native_fragments/{mod,select}.rs`, `recycle/{mod,refill/mod}.rs`,
  CLI config/options/finish).
- `src/.../mas_tests/`: C1 clonal, C2 indep, C3 shuffle, C4 cover,
  default-off equivalence, plus `recycle_refuse`, `recycle_admit`,
  `refill_gate` (1-locus refuse/admit-3, refill fail-close, off
  unchanged).
- `tests/experiments/`: sealed-port harness (`mas/`, `cases/`) from
  barn/horseman/proper, unchanged semantics.
- No full panel rerun, no containers, no MiCall, no grant, no campaign.
