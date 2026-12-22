# Predeclaration v30: error-tolerant pair-prefix clustering, default-off

Written and hashed BEFORE any v30 implementation is written and BEFORE any
v30 measurement runs. Source reading, branch setup, digest verification and
the baseline build/test may run before or after this hash. The hypothesis,
statistic, panel construction, acceptance predicates, file inventory, validity
gate and decision rule below may not change after this hash; any change needs
a new corrective predeclaration.

This is a NEW predeclaration. It does not amend v27, v28 or v29. The sealed
v28 result stays exactly as sealed (`ENDPOINT-SEPARATES`), and the v29
production diagnostic stays exactly as delivered (GO at `9b59a3b8`).

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this increment makes no RAM,
  timing, admission or qualification claim.
- Agent: `PkFDv8hQIZtgpVEA17gG4d-arguments` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and delegated
  task place this Ivanka P1 work here; the newest board page was read with no
  contrary host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Own isolated clone
  `/tmp/opencode/PkFDv8-x0Ksvf-pairprefix-consume-20261222`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-pair-prefix-tolerant-v30-20261222`, started at
  the v29 tip `9b59a3b8270f2d912e21bf90d8addc3cb07249c7`.
- `origin/main` fetched before this hash:
  `07734d2926b7c4809bda589282f4f8375cce13c8`. `AGENTS.md` at origin/main
  (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it.
- Coordination: the sibling P1 issues are
  `T2y9Fb0AoUMQ7m9Xep89s0-emergency` (abundant-truth floors and low-depth
  failures) and `jshCHOLY4i9mLYkjfdFyPv-cervical` (464-case abundant-truth
  checks and admission). Their newest board pages were read; both work on
  assembler decisions and qualification, not on pair-prefix multiplicity.
  This increment is a default-off diagnostic and duplicates neither.

## Recovery-first: what is read, not repeated

- The v29 evidence is verified read-only before this hash:
  `benchmarks/expanded/x0Ksvf-pair-prefix-production-v29-20261222/SHA256SUMS`
  sha256
  `b47f05879236727380778a803be838b07c3fc0ad6ca4e62e39e0b47ca8e1dfde`,
  `sha256sum -c` OK over its 11 files. v29 predeclarations
  `ce6e9016a06b836a85c57c34a638ca0fa9cfdbf909a1bf4824a4f30687bde22b`
  (v29) and
  `f25956b88f814f2ecbd6d178c065f51ba69985520c828abb81151ca1fafef1df`
  (v29a).
- The sealed v28 verdict remains the pinned input
  `dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`;
  its aggregate rows are read only, never regenerated.
- Zero v27/v28 cases are regenerated. No assembler arm runs. No sealed arm
  is rerun. No burned row is used to choose a threshold or a fixture.

## Question and hypothesis

The v29 exact-key diagnostic intentionally splits a true PCR cluster when a
sequencing error changes one 5' prefix: it is a conservative under-call
(REPORT v29 limits; predeclaration v29 error policy). Hypothesis H30: on a
fixed pair set, clustering keys within Hamming radius 1 recovers error-split
copies of one original fragment without merging genuinely distinct fragment
keys that are separated by at least 3 substitutions, and the recovered
multiplicity can cross the unchanged amplification threshold only when the
error copies really are bridge-connected to the dominant cluster. H30 is
accepted only on the deterministic panel below; it is not a claim about raw
PCR-jackpot reads.

## Definitions

- Reuse the v29 key unchanged: `k = 20`, key = unordered pair of the two 5'
  mate prefixes `(bytes, len)`, mates canonicalized, short reads keep their
  length. `D_hi = 10`, `dup5 = 5` are unchanged.
- Hamming distance between two keys: sort the two endpoints by
  `(bytes, len)`, then sum the per-endpoint Hamming distances, requiring the
  two compared endpoints to have equal lengths; a length mismatch gives an
  infinite distance. Bases compare as literal bytes (non-ACGT included).
- Tolerant clustering: connected components of the graph on distinct keys
  with an edge when the distance is exactly 1. This is the radius-1
  single-linkage closure, not a clique cover. Component multiplicity is the
  sum of its exact-key multiplicities. Components are order-independent.
- Tolerant summary, for one supporting pair set: `pairs` unchanged;
  `distinct` = number of components; `max_multiplicity` = largest component
  multiplicity; `dup5_pairs` = supporting pairs in components of
  multiplicity at least 5; `amplified = max_multiplicity >= 10`;
  `low_depth = pairs < 10`.
- Neighbour generation is exact and bounded: for each endpoint and each
  prefix position, substitute one of `A`, `C`, `G`, `T` when different, then
  canonicalize the endpoint pair. A substitution to or from any other byte
  is not generated except that a non-ACGT original can be replaced by an
  ACGT base (all four are "different"). No hash-only approximation is used.
- Supporting pairs are complete four-read records where the existing
  `Index::member_pair` is true; no truth, reference, UMI or molecule label is
  consulted. The 80,000-pair window is unchanged.

## Deterministic A/B panel (exact keys vs radius-1 clustering)

Keys are built literally in the test, not sampled at run time. `root` has
left endpoint 20 bytes of `0x11` and right endpoint 20 bytes of `0x22`.
An `error(root, pos, base)` mutates exactly one byte. `independent(i)` uses
left 20 bytes of `i` and right 20 bytes of `i + 100` (wrapping in `u8`),
which is at distance 40 from `root` and pairwise at distance 40.

- **A, PCR-jackpot model:** 800 copies of `root`, 40 one-base error keys
  (positions `0..20` twice, base `A` for the first 20 and `C` for the second,
  all unique), and 20 independent keys. Calibrated to the sealed v28 Z-row
  scale (`D20` 784-860), not raw reads.
  Exact: pairs 860, distinct 61, max 800, dup5 800.
  Tolerant: pairs 860, distinct 21, max 840, dup5 840.
- **B, true diverse haplotypes:** the 50 keys `independent(0..50)`.
  Exact and tolerant must both be pairs 50, distinct 50, max 1, dup5 0.
- **C, repeats:** 200 copies of `root`. Exact and tolerant both max 200,
  distinct 1, dup5 200.
- **D, low depth:** 8 copies of `root` and 1 error key. Exact max 8,
  distinct 2. Tolerant max 9, distinct 1. Pairs 9, so both are
  `low_depth = true` and `amplified = false`.
- **E, mate swap:** two copies of one canonical key (the endpoint `key`
  function already proves swapped mates canonicalize identically).
  Exact and tolerant both max 2, distinct 1.
- **F, one-base error:** 5 copies of `root` and 1 error key. Exact max 5,
  distinct 2. Tolerant max 6, distinct 1.
- **G, two-base error:** 5 copies of `root` and 1 key mutated at two
  positions, with no radius-1 bridge present. Exact and tolerant both
  max 5, distinct 2.
- **H, empty:** no keys. Both summaries all zero, not amplified, low depth.
- **I, chain (documented limit):** `root`, `root` mutated at position 0,
  and `root` mutated at positions 0 and 1. Pairwise distances are 1, 1, 2.
  Exact max 1, distinct 3. Tolerant merges all three: max 3, distinct 1.
  This is the declared single-linkage over-merge, not a surprise.
- **J, length control:** a key with a 2-byte left endpoint and a key with a
  4-byte left endpoint, identical otherwise. They never share a component.
- **K, non-ACGT:** a key with `N` at one left position and the same key with
  `A` there. They are one substitution apart and join.

## Acceptance predicates (fixed)

- **A1:** panel A tolerant is exactly pairs 860, distinct 21, max 840,
  dup5 840; the 20 independent keys stay in 20 separate components.
- **A2:** panel B tolerant equals exact (50, 50, 1, 0).
- **A3:** panel C tolerant equals exact (200, 1, 200, 200).
- **A4:** panel D is low-depth and not amplified in both arms; tolerant max
  is 9.
- **A5:** panel E exact equals tolerant with max 2 and distinct 1.
- **A6:** panel F exact max 5; tolerant max 6.
- **A7:** panel G exact and tolerant max 5, distinct 2.
- **A8:** panel H is all zero in both arms.
- **A9:** panel I exact max 1; tolerant max 3 (chaining is disclosed).
- **A10:** panel J never shares a component.
- **A11:** panel K tolerant max 2.
- **A12:** for every panel, reversing the key input order gives an equal
  summary in both arms.

## Implementation scope (exact inventory)

- `Cargo.toml`: one new feature
  `independent-pair-prefix-tolerant-experiment = ["independent-pair-prefix-experiment"]`.
- `src/assembler/run/read_backed/ranking/independent/single/pair_prefix/endpoint.rs`:
  extract the existing canonicalization into `canonical`, key unchanged.
- `.../pair_prefix/mod.rs`: expose the supporting-key iterator; cfg the new
  module and its line re-export.
- `.../pair_prefix/summary.rs`: extract the existing counting into `counts`
  and `summarize_counts`; exact results unchanged.
- `.../pair_prefix/tolerant/mod.rs`: radius constant and support entry.
- `.../pair_prefix/tolerant/neighbours.rs`: bounded radius-1 generation.
- `.../pair_prefix/tolerant/component.rs`: deterministic union-find.
- `.../pair_prefix/tolerant/graph.rs`: component multiplicity summary.
- `.../pair_prefix/tolerant/summary.rs`: tolerant summary and predicates.
- `.../pair_prefix/tolerant/report.rs`: fixed stderr line.
- `.../single/classify.rs`: one cfg-gated stderr line.
- `.../single/tests/mod.rs`: cfg module and re-export.
- `.../single/tests/pair_prefix_tolerant_tests/{mod.rs,panel.rs,edges.rs,report.rs,component.rs}`:
  the tests named below.
- `benchmarks/expanded/x0Ksvf-pair-prefix-tolerant-v30-20261222/`:
  `REPORT.md`, `ab-panel.tsv`, the validation logs and `SHA256SUMS`.
  `ab-panel.tsv` is evidence, not an input: it is the table of the asserted
  panel values printed by the panel test, and the report repeats it.

The diagnostic line is fixed:

`IVANKA_COMPONENT_PAIR_PREFIX_TOLERANT component=<N> pairs=<P> distinct=<U> max=<M> dup5=<D> amplified=<true|false> low_depth=<true|false>`

It is written to stderr only when the tolerant feature is enabled. No
decision, score, gate, cap, threshold, boundary, default, MiCall, main or
maxloop/next state changes. The default build compiles no new decision path.

## Deterministic tests (16 new; expected feature total 246 + 16 = 262)

`edges.rs`: T1 one_base_error_joins_the_cluster; T2
two_base_error_stays_apart; T3 chain_merges_through_a_bridge; T4
mate_swap_shares_the_component; T5 short_prefix_never_joins_a_longer_one;
T6 non_acgt_substitution_joins; T7 empty_input_is_zero_and_not_amplified;
T8 dup5_counts_whole_components.
`panel.rs`: T9 jackpot_model_recovers_error_copies; T10
diverse_haplotypes_do_not_merge; T11 repeats_are_unchanged; T12
low_depth_stays_below_the_threshold; T13 result_is_independent_of_key_order.
`report.rs`: T14 report_line_is_fixed.
`component.rs`: T15 component_copies_are_amplified; T16
component_error_copy_joins.

The exact-arm v29 tests and sealed-row conformance remain in the same
feature build because the tolerant feature implies the exact feature. They
must stay green and byte-equal; no new sealed-row vector is invented.

## Validity gate and fixed decision rule

- **G0 recovery input:** the v29 `SHA256SUMS` digest above matches and
  verifies; the sealed v28 verdict digest matches.
- **G1 default unchanged:** `cargo fmt --all -- --check` is clean;
  `cargo test` (default) has exactly the 224 pre-change tests, all passing,
  and the new tests are feature-gated.
- **G2 tolerant feature build:** `cargo test --features
  independent-pair-prefix-tolerant-experiment` passes 262 tests; the CI
  clippy deny set returns 0 with no warning in the new files; `ruff check`
  passes if any Python file changes (none is planned).
- **G3 A/B acceptance:** A1-A12 all hold.
- **G4 bounded diff:** only the files listed above change; no existing
  constant, gate, cap, threshold, boundary or default is edited.

Decision, first applicable:

1. **NO-GO / BLOCKER** if G0 fails, G3 fails, or the tolerant statistic
   cannot be computed from reads without truth, UMI or a molecule label.
2. **GO** if G0-G4 all hold.
3. **PARTIAL** otherwise, naming the failing gate; no production claim.

## Interpretation rule

- **GO:** radius-1 pair-prefix clustering is a production-feasible,
  deterministic, default-off extension that recovers the modeled error-split
  copies while leaving separated diverse keys, repeats, mate swaps, short
  reads and empty input as declared, at the cost of the disclosed
  single-linkage chaining. It is a diagnostic only: it authorizes no gate,
  cap, threshold, boundary or default change and no P1-pass claim.
- **PARTIAL or NO-GO:** no production claim; the exact failing gate and the
  missing design input are recorded for the next owner.

## Stop rule

One implementation increment on this branch. No v27/v28 case regeneration,
no assembler arm, no new seed, no retry, no threshold or prefix-length
change, no radius above 1, no gate consumption, no merge to main or
maxloop/next. A failure is recorded, not rescued by retuning on burned rows.

## Limits

The A/B panel is a deterministic model calibrated to the sealed aggregate
scale, not raw PCR-jackpot reads: the sealed raw case data is gone and
regenerating it is forbidden by the recovery-first rule. Exact prefix
identity under-counts with errors and over-counts independent fragments with
identical prefixes; radius-1 clustering adds single-linkage chaining and
recovers only substitutions to A/C/G/T. Production assignment is component
membership, not the v28 truth span. Native HXB2 synthetic evidence only; no
clinical data. No claim is made about assembler output, MiCall, physical
samples, RAM, timing, qualification, Psi, admission, promotion or
enablement. The feature stays default-off.
