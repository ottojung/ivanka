# OUJ P1 owner-margin implementation status (2026-12-22)

Owner: `agent-8olj39vNyRLKdeYAqpCtWC-guide` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration: `docs/bench/ouj-p1-owner-margin-predecl-20261222.md` at
`bb513a85de7e` (Otto-signed, pushed before the implementation; sha256
`7edc14156a1f7a9824749db85933bd42febf676d49be05750ea340cdf863f95f`).
Source base: `4e939385b09f` on `ouj-p1-owner-exchange-20261222` (the
reviewed owner-exchange head after its test-coverage repair).

This document records the implementation and its gates. **No arm was
licensed or run**: there is no P1 slot or operator grant for one, so there
is no GO/NO-GO on the mechanism and no generalization claim. The exact slot
need is one P1 slot/operator grant for the predeclared 52-case
`A0`-vs-`R_NM` native arm (208 assembly runs) on the fresh `s048..s063`
block.

## What was implemented (default off)

Cargo feature `haplotype-owner-margin = ["haplotype-owner-exchange"]`, not
in `default` and not part of `haplotype-owner-experiment`.

- `rescue/owner/mod.rs`: `Owners::margin(a, b) -> i64` is
  `min(gain_a, gain_b) as i64 - lost as i64` with the reviewed
  `lost`, `gain_a`, `gain_b` definitions; `Owners::exchange` is now
  `margin(a, b) >= 0`, so its boolean behavior is unchanged.
- `rescue/search.rs`: the candidate key is
  `(margin, fit.union, fit.smaller, Reverse((x + y, a, b)))`; the margin is 0
  when the feature is off, so the tuple is order-equivalent to the reviewed
  `(fit.union, fit.smaller, Reverse((x + y, a, b)))`. No floor, novelty,
  split, exchange, augmentation or default read-loss rule changed.
- `rescue/support.rs`: the read-mask histogram moved here from `search.rs`
  unchanged (`support::histogram`), keeping every file inside the 50-code-line
  structural limit.
- `rescue/search/tests_owner.rs` (renamed from `tests_exchange.rs`): the
  exchange integration test, plus one margin test where pair `(3,4)` has the
  larger owner margin but pair `(1,2)` has the larger read union; the margin
  objective must select `(3,4)` and the legacy key `(1,2)`.

## Gates

Run in the isolated worktree
`/tmp/opencode/8olj39-OUJ-victim-20261222/work` with an agent-owned
`CARGO_TARGET_DIR`, `CARGO_INCREMENTAL=0` and `CARGO_PROFILE_DEV_DEBUG=0`.

| command | result |
| --- | --- |
| `cargo fmt --all -- --check` | rc 0 |
| `cargo test --release --locked` | 282 + 53 + 13 + 6, 0 failed |
| `cargo test --release --locked --features haplotype-owner-exchange` | 286 + 53 + 13 + 6, 0 failed |
| `cargo test --release --locked --features haplotype-owner-margin` | 287 + 53 + 13 + 6, 0 failed |
| CI clippy deny set, default | rc 0 |
| CI clippy deny set, `haplotype-owner-exchange` | rc 0 |
| CI clippy deny set, `haplotype-owner-margin` | rc 0 |
| `python3 benchmarks/reference_isolation.py` | PASS |
| `source_lints` (structural file/entry limits) | 6 passed, 0 failed in every suite above |

Default features are unchanged.

## Mutation check (non-vacuous tests)

- Key mutant: replace `margin` by `0i64` in the key. The margin test fails
  (`Some((1,2))` instead of `Some((3,4))`); it is the only failing test.
- Exchange integration mutant: replace `!owners.exchange(a, b)` by `false`
  (never veto). The exchange integration test fails (`Some((1,2))` instead
  of `None`); it is the only failing test.
- Predicate mutants (pooled gain, always admit) were already killed by the
  three `owner/tests.rs` tests on the reviewed branch.

## Arm

Not run. The predeclared `R_NM`
(`haplotype-owner-novelty,haplotype-owner-margin`) arm, its fresh
`s048..s063` block, VOID/safety/rescue rule and outcome mapping stay as
fixed in the predeclaration. The sealed `R_NL` and `R_NX` tables are
descriptive comparisons only.

## Limits

- No arm, so no GO/NO-GO and no generalization claim; the tests establish
  the ordering and its wiring, not a benchmark effect.
- Canonical 31-mer content is orientation-independent but is not a phase
  proof; the margin is a replacement heuristic.
- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The feature stays default off; no merge, enablement, MiCall change, grant
  or campaign write was made.

## Evidence

`/tmp/opencode/8olj39-OUJ-victim-20261222/evidence/` with the gate logs, the
two mutation logs and `SHA256SUMS`.
