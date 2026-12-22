# Predeclaration v29a: corrective inventory for the truth-free pair-prefix diagnostic

Written and hashed BEFORE the v29a one-base-error test is added and BEFORE
any v29a validation run. It does not amend v27 or v28.

This predeclaration supersedes v29 ONLY in (a) the exact file inventory and
(b) the explicit test inventory. Every constant (`k = 20`, `D_hi = 10`,
`dup5 = 5`), every edge-case policy, every validity gate G0-G4, the decision
rule and the stop rule of
`PREDECLARATION-pair-prefix-production-v29-20261222.md` (sha256
`ce6e9016a06b836a85c57c34a638ca0fa9cfdbf909a1bf4824a4f30687bde22b`)
stay exactly as posted. No scientific criterion changes.

## Why a correction

An independent read-only audit of `377a699a` found two process defects, not
result changes:

1. The predeclared unit test "a one-base error splits a five-copy cluster
   into max 5 plus a distinct key" was never written. `REPORT.md` wrongly
   said it was tested.
2. The literal v29 file list did not match the implementation: the 50-code-
   line source lint forces the `pair_prefix` module into a directory, the
   tests into several files, and the `disjoint` helper had to move verbatim
   from `single/mod.rs` to `counts.rs` to keep `single/mod.rs` under the
   limit.

The sealed v28 input, the statistic, the constants and all existing results
are unchanged. The v29 evidence at `377a699a` is preserved in Git history.

## Exact v29a file inventory

Under
`src/assembler/run/read_backed/ranking/independent/single/`:

- `pair_prefix/mod.rs`, `pair_prefix/endpoint.rs`,
  `pair_prefix/summary.rs`, `pair_prefix/report.rs`
- `tests/pair_prefix_tests/mod.rs`, `component.rs`, `key.rs`,
  `reads_input.rs`, `report.rs`, `summary.rs`, `errors.rs`
- `tests/sealed_endpoint_rows.rs`, `tests/sealed_endpoint_aggregate.rs`,
  `tests/sealed_v28_endpoint_rows.tsv`
- `classify.rs` (only the two feature-gated diagnostic lines)
- `counts.rs` (verbatim `disjoint` move plus its two imports)
- `mod.rs` (module declaration; verbatim `disjoint` removal)
- `tests/mod.rs` (feature-gated test module declarations and one re-export)

Elsewhere:

- `Cargo.toml` (the single default-off feature)
- `benchmarks/expanded/pair_prefix_sealed_rows.py`
- `benchmarks/expanded/test_pair_prefix_sealed_rows.py`
- `benchmarks/expanded/PREDECLARATION-pair-prefix-production-v29-20261222.md`
- `benchmarks/expanded/PREDECLARATION-pair-prefix-production-v29a-20261222.md`
- `benchmarks/expanded/x0Ksvf-pair-prefix-production-v29-20261222/`
  (regenerated validation logs, `REPORT.md`, `sealed-readback.json`,
  `SHA256SUMS`)

No other file may change. The `disjoint` move is a layout change with an
identical body and call semantics; no existing constant, gate, cap,
threshold, boundary or default is edited.

## Test inventory

All 21 tests at `377a699a` stay, and the sealed aggregate test additionally
asserts the first-applicable decision string `ENDPOINT-SEPARATES` from the
sealed `fE = 0` and `zE = 1`. One test is added:

- `one_base_error_splits_a_cluster`: five copies of one exact prefix key plus
  one key whose first prefix byte is mutated by one bit. Expected
  `distinct = 2`, `max_multiplicity = 5`, `dup5_pairs = 5`,
  `amplified = false` (max 5 is below `D_hi = 10`), documenting that an error
  splits a true cluster and conservatively under-calls amplification.

## Validity gate and decision rule

G0-G4 are unchanged from v29, with G4 now evaluated against the v29a
inventory above. G0 sealed verdict digest
`dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`;
G1 clean fmt and unchanged default `cargo test` (224); G2
`cargo test --features independent-pair-prefix-experiment` with every test
in this inventory (expected 246) and clippy rc 0; G3 sealed-row conformance
17/17, `fE = 0`, `zE = 1`, `sepE = 1`, decision `ENDPOINT-SEPARATES`, repair
5/5, TSV byte-equal to the sealed extraction.

First applicable, exactly as v29: NO-GO/BLOCKER if G0 or G3 fails or the
statistic cannot be computed truth-free; GO if G0-G4 all hold; otherwise
PARTIAL naming the failing gate.

## Stop rule

One corrective commit on the same branch: the missing test, the decision
assertion, regenerated evidence and the report correction. No v27/v28 case
regeneration, no assembler arm, no seed, no retry, no threshold or prefix
change, no error-radius clustering, no gate consumption, no merge to main or
maxloop/next. The feature stays default-off; no qualification or P1-pass
claim.
