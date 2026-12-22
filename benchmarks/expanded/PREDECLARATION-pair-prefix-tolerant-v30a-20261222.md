# Predeclaration v30a: corrective file inventory for the tolerant pair-prefix increment

Written and hashed BEFORE the v30a validation run. This supersedes v30
(`PREDECLARATION-pair-prefix-tolerant-v30-20261222.md`) ONLY in the exact
file inventory and the access path of the tolerant module. Constants,
neighbour rule, A/B panel, acceptance predicates A1-A12, gates G0-G4 and the
decision rule are unchanged.

## Why

The structural lint (50 code lines per Rust file, at most 10 direct entries
per directory) forced the focused tests into nine files instead of the five
listed in v30, and the tolerant module is reached as
`pair_prefix::tolerant` instead of through re-exports in `pair_prefix`.
These are layout/process facts, not result changes. The test names T1-T16
and their asserted values are exactly the v30 list.

## Exact inventory (replaces the v30 implementation scope list)

- `Cargo.toml`: one new feature
  `independent-pair-prefix-tolerant-experiment = ["independent-pair-prefix-experiment"]`.
- `src/assembler/run/read_backed/ranking/independent/single/pair_prefix/endpoint.rs`:
  extracted `canonical`; key unchanged.
- `.../pair_prefix/mod.rs`: exposes the supporting-key iterator; declares
  `pub(super) mod tolerant` under the new feature.
- `.../pair_prefix/summary.rs`: extracted `counts` and `summarize_counts`;
  exact results unchanged.
- `.../pair_prefix/tolerant/mod.rs`: support entry and crate-visible
  re-exports of the tolerant line, summary and clustering function.
- `.../pair_prefix/tolerant/neighbours.rs`: bounded radius-1 generation.
- `.../pair_prefix/tolerant/component.rs`: deterministic union-find.
- `.../pair_prefix/tolerant/graph.rs`: component multiplicity summary.
- `.../pair_prefix/tolerant/summary.rs`: tolerant summary and predicates.
- `.../pair_prefix/tolerant/report.rs`: fixed stderr line.
- `.../single/classify.rs`: one cfg-gated stderr line.
- `.../single/tests/mod.rs`: cfg module declaration.
- `.../single/tests/pair_prefix_tolerant_tests/mod.rs`: shared fixtures and
  the `ab_row` evidence printer.
- `.../single/tests/pair_prefix_tolerant_tests/edges.rs`: T1-T3.
- `.../single/tests/pair_prefix_tolerant_tests/neighbours.rs`: T4-T6.
- `.../single/tests/pair_prefix_tolerant_tests/summary_edges.rs`: T7-T8.
- `.../single/tests/pair_prefix_tolerant_tests/jackpot.rs`: T9, panel A.
- `.../single/tests/pair_prefix_tolerant_tests/controls.rs`: T10-T11,
  panels B and C.
- `.../single/tests/pair_prefix_tolerant_tests/low_depth.rs`: T12, panel D.
- `.../single/tests/pair_prefix_tolerant_tests/order.rs`: T13.
- `.../single/tests/pair_prefix_tolerant_tests/report.rs`: T14.
- `.../single/tests/pair_prefix_tolerant_tests/component.rs`: T15-T16.
- `benchmarks/expanded/x0Ksvf-pair-prefix-tolerant-v30-20261222/`:
  `REPORT.md`, `ab-panel.tsv`, the validation logs and `SHA256SUMS`.

No Python file changes, so the v30 ruff condition is vacuous.

## Unchanged gates

G0 the v29 `SHA256SUMS` digest
`b47f05879236727380778a803be838b07c3fc0ad6ca4e62e39e0b47ca8e1dfde`
verifies and the sealed v28 verdict is `dd48b5b5...`; G1 fmt clean and 224
default tests; G2 262 tolerant-feature tests, clippy deny set 0; G3 A1-A12;
G4 this inventory. GO only if all hold; NO-GO if G0/G3 fails or the statistic
needs truth/UMI/molecule labels; otherwise PARTIAL. No gate, cap, threshold,
boundary, default, MiCall, main or maxloop/next change; feature stays
default-off; no qualification or P1-pass claim.
