# Molecule-aware support (MAS) experiment harness — default-off, review only

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (PCR jackpot: distinguish
amplification bias from independent fragment evidence).
Agent: `MNF5jf9M4RtrkeWWn6PWrL-barn`, host `marceline-dev`, 2026-12-09 UTC.
Base: `origin/main` `9601df832e36f960668b46967a00fdcac10e97cf`.

## Status: NO-GO for merging

This branch is a review artifact only. It adds **no production code**,
changes no default behaviour, and makes no gate, scoring, MiCall or
qualification claim. Do not merge it to the default path.

## Mechanism (re-derived from the sealed MAS artifact)

Sealed evidence (victor, 2026-12-09): `/tmp/opencode/j7TeYAkKtpE7n0OHgFdMBE-victor-x0ks-20261209/MAS/`,
SHA256SUMS re-verified 150/150 OK; sealed extender binary SHA-256
`925d9ae15f3bbbe530fef01e291999d07049e8858c70bc968637199f79dfa9e3`;
preregistration SHA-256
`ef7bcaa296294cd3d3a2ebdd86fa94d8248646ac44955e8f6ab2f3f4b1a8494e`.

In my own words: the sealed sub-K extender counts read-pair *records* as
independent witnesses for each extension step. On the PCR-jackpot panel
every accepted 120 bp extension is backed by hundreds of records but only
**one distinct mate anchor locus** — PCR copies (with sequencing-error
variants) of a single original molecule. MAS3 instead deduplicates
candidates to one witness per distinct anchor locus and then requires at
least three such loci (`--dedup anchor --min-pairs 3 --min-cover 3`).
Sealed result: clonal pools add 0 bp under MAS3 (5/5), genuinely
independent fragments add 8,794–9,245 bp with 43–48 anchors (5/5),
mate-shuffled pools never add the full extension, and a two-truth mix
extends along exactly one truth. All four preregistered criteria passed.

## Why this is a test harness, not a production flag (overlap stop)

A production opt-in flag would have to thread `Config` from
`src/assembler/setup/cli/` through `run/mod.rs` and the reservoir finish
path into `native_fragments::retain_seeded`/`retain`, then change support
counting in `extension::verified`, `evidence::eligible_for`,
`evidence::scan::collect` and the `evidence::rank::eligible` floor.
Those exact functions are under active change by two live P1 fronts:

- OUJ equal-strain (`OUJpy9ordKqiscQcCJ9k9b-victim`): phase-veto branch
  `ouj-p1-phase-veto-20261207` (`ad83b30`) edits
  `extension/choose.rs`, `extension/evidence/{scan,overlap}.rs`,
  `extension/mod.rs`, `native_fragments/mod.rs`, `recycle/mod.rs`; a
  B1–B6 successor was assigned 2026-12-09T09:54Z touching the same
  `verified()` filter point.
- Incline terminal redundancy (`sUxztdxWlWpK5G5m0uzYEJ-incline`): PR #994
  branch `incline-terminal-fix-XXyBipc2h5n6wz5WimstL7-laid` (`f8c74f2`,
  pushed 2026-12-09T09:33Z, under review) edits `run/mod.rs` and
  `assembler/mod.rs` wiring, `output/{primary,secondary}.rs`,
  `ranking/independent/**` emit/cover paths, `ranking/rescue/mod.rs`,
  `trimming.rs` and `circle/terminal/**` — the finish paths a
  selection-time MAS filter would also touch.

Per the delegated overlap rule, the production-flag form is stopped and
sequenced after those fronts settle. This harness is the delegated
fallback: new files only under `tests/experiments/`, zero `src/` changes.

## Proposed sequencing (after OUJ + incline settle on main)

1. Rebase onto the new main; re-check `evidence::scan::collect` — add
   anchor-locus identities to its one-vote-per-pair counting behind an
   explicit opt-in (default off), e.g. a separate `mas` module called
   from `extension::verified` next to any phase filter, so the two
   filters compose in one place.
2. Thread one default-off config field
   (`setup/cli/{config,options,mod,finish}.rs` → `run/mod.rs` →
   prepare/reservoir finish → `retain_seeded` → `verified`); off means
   the current counting is used verbatim.
3. Lift the unit controls in `cases/` into the native-fragments test
   cases against the real `Reads`/`verified` path, keep clonal,
   independent, shuffle and mix2 controls, and rerun a bounded sealed
   subset with the sealed binary hashes above.
4. Own grant/bar required before any benchmark-scale run; no gate,
   scoring or MiCall change is proposed by this branch.

## Contents and validation scope

- `mas/`: faithful port of the sealed prototype extender core
  (`extend.rs` in the dupfrac artifact), split to source-lint limits.
  Test-local code only; not linked into the production binary.
- `cases/`: unit-scale mirrors of sealed C1–C4 (clonal rejection,
  independent acceptance, shuffle + mix2 phase-negatives, original
  reproduction), a default-params test, and a real-binary default-off
  equivalence test (empty-environment invocation matches the frozen
  `a_expected.fa` fixture byte-identically).
- No full P1/P2 campaign, no image build, no qualification claim.
