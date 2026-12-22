# OUJ P1 owner-exchange implementation status (2026-12-22)

Owner: `agent-0x3JkxKx1F851H6eHx5Naw-grafting` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration: `docs/bench/ouj-p1-owner-exchange-predecl-20261222.md` at
`5590f6cc8f170198dcc0e1d82e1fc9b158676fd2` (Otto-signed, pushed before the
implementation; sha256 `f8cdb6ef79764f7c89884e4037cb90194f16661c6b39aecee6c0d79a63a205b3`).
Source base: sealed `R_NL` head `340cc4472fb25f32e1fa894e118824a5d6d7946d`.

This document records the implementation and its gates. **No arm was
licensed or run**: there is no P1 slot or operator grant for one, so there is
no GO/NO-GO on the mechanism and no generalization claim.

## What was implemented (default off)

Cargo feature `haplotype-owner-exchange`, not in `default` and not part of
`haplotype-owner-experiment` (that bundle keeps its sealed meaning).

- `rescue/owner/mod.rs`: `Owners::new(seqs)` collects the canonical 31-mer
  set of every rescue-pool sequence with the existing
  `rolling_canonical_kmers`. `Owners::exchange(a, b)` computes
  `lost = |K0 \ (Ka u Kb)|`, `gain_a = |Ka \ K0|`, `gain_b = |Kb \ K0|` and
  returns `min(gain_a, gain_b) >= lost`.
- `rescue/search.rs`: with the feature on, a replacement pair (`a != 0`)
  that is not a mosaic split and fails `exchange` is skipped. Augmentation
  (`a == 0`) is unchanged; the default read-loss allowance is unchanged.
  With both `haplotype-owner-exchange` and `haplotype-owner-loss-free` on,
  exchange replaces `L`'s zero-loss veto. Without the feature the behavior
  is the sealed one.
- `rescue/owner/tests.rs`: three focused tests - a compensated exchange is
  admitted, an uncompensated exchange is rejected, and one strong incoming
  path does not pay for a second contig that adds nothing (the minimum is
  per owner, not pooled).
- `rescue/search/tests.rs`: the existing `L` expectation now accounts for
  exchange precedence.
- `rescue/search/tests_exchange.rs`: one search-level test pins the guard
  wiring, not only the predicate: the read-based key alone would select the
  replacement pair, and exchange rejects it. It fails when the exchange
  veto is disabled.

## Gates

All commands run in the isolated worktree
`/tmp/opencode/0x3Jkx-OUJ-owner-exchange-20261222/work` with an agent-owned
`CARGO_TARGET_DIR`, `CARGO_INCREMENTAL=0`, `CARGO_PROFILE_DEV_DEBUG=0` and an
empty Ivanka child environment (the tests invoke no assembler run).

| command | result |
| --- | --- |
| `cargo fmt --all -- --check` | rc 0 |
| `cargo test --release --locked` | 282 + 53 + 13 + 6, 0 failed |
| `cargo test --release --locked --features haplotype-owner-exchange` | 285 + 53 + 13 + 6, 0 failed |
| `cargo test --release --locked --features haplotype-owner-novelty,haplotype-owner-exchange` | 287 + 53 + 13 + 6, 0 failed |
| CI clippy deny set, default | rc 0 |
| CI clippy deny set, `haplotype-owner-exchange` | rc 0 |
| CI clippy deny set, `haplotype-owner-novelty,haplotype-owner-exchange` | rc 0 |
| CI clippy deny set, `haplotype-owner-loss-free,haplotype-owner-exchange` | rc 0 |
| `python3 benchmarks/reference_isolation.py` | PASS |
| `source_lints` (structural file/entry limits) | 6 passed, 0 failed |

The new `rescue/owner` directory leaves `rescue/` at 9 direct entries (the
documented maximum is 10) and `owner/` holds 2.

## Offline sealed check (predeclared, no arm)

Script `offline_exchange.py` (evidence directory), fixed rule: a sealed
FASTA contig is identified with a trace pool entry only when its length and
the trace's FNV-1a digest both match exactly.

Result over the 11 traced `A0` logs that contain a rescue call: only four
pool entries were recovered across all cases (`complex_mixture-s028`
entries 9 and 10, `equal_strains-s031` entry 2, `minority_30pct-s020` entry
12). No index 0 was recovered and no `(0, a, b)` triple was complete, so
**0 replacement pairs are evaluable** and the predeclared
`complex_mixture-s019` motivating-claim falsifier is **not evaluable**.

Reason: a final FASTA header keeps the emit-time length, but later trimming
can change the sequence. For example `complex_mixture-s019/A0` has
`>ivanka_reservoir_2 len=9658` while the sealed sequence is 9655 nt. The
exact-identity rule correctly refuses the mismatch; no case was guessed and
nothing was retuned. The pool sequences themselves are not in the sealed
evidence, so the k-mer exchange cannot be counterfactually evaluated
offline.

## Arm

Not run. The predeclared future arm `R_NX`
(`haplotype-owner-novelty,haplotype-owner-exchange`) on the fresh
`s032..s047` block, its VOID/safety/rescue rule and its outcome mapping stay
as fixed in the predeclaration. Next step if a slot is granted: generate and
truth-validate that panel, run `A0` and `R_NX` twice each (208 native runs),
score with the pinned evaluator and apply the fixed mapping. The read-level
`R_NL` `s016..s031` table is a descriptive comparison only.

## Limits

- No arm, so no GO/NO-GO and no generalization claim; the unit tests
  establish the predicate's semantics, not a benchmark effect.
- The offline check recovered no evaluable pair; it is reported as such.
- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The feature stays default off; no merge, enablement, MiCall change, grant
  or campaign write was made.

## Evidence

`/tmp/opencode/0x3Jkx-OUJ-owner-exchange-20261222/` with the worktree,
`target/`, gate logs (`test-*.log`, `clippy-*.log`,
`reference-isolation.log`) and `evidence/` (`offline_exchange.py`,
`offline-exchange-out.txt`, `SHA256SUMS`).
