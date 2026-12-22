# Molecule-support diagnostic: focused tests and bounded revalidation

Issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1). Branch
`work/x0Ksvf-molecule-support-tests-20261222`, based on the reviewed
`work/x0Ksvf-amp-discriminate-v22-20261222` tip `10f311c1`. No shared
checkout was edited.

## Change

- `single/classify.rs`: the feature-gated `IVANKA_COMPONENT_MOLECULE_SUPPORT`
  line is produced by `molecule_support(component, other, reads)`; the
  emitted text and the returned `counts` are unchanged.
- `single/select.rs`: `Selected` moved here from `single/mod.rs` (pure move;
  same visibility) to keep `mod.rs` inside the 50-code-line source lint.
- `single/tests/`: focused tests for the feature-on classifier line, the
  molecule-support counting (one molecule counted once, global identity
  deduplication, unlabeled pairs skipped, non-member pairs ignored, empty
  input), and the no-op property that the diagnostic never changes the
  classification counts (this is the feature-off check in the default build).

No gate, threshold, roster, cap, MiCall, frozen data or live-pool change.
The feature stays default-off.

## Validation (marceline-dev, this branch)

- `cargo fmt --all -- --check`: rc 0.
- `cargo test --locked --bin ivanka`: 224 passed, 0 failed (default);
  233 passed, 0 failed (`--features umi-independent-assigned-denominator-experiment`).
- `cargo test --release --locked --all-targets`: 224+51+13+6 passed
  (default); 233+51+13+6 passed (feature).
- CI clippy deny set (`correctness,suspicious,perf,complexity`): rc 0 in
  both configurations.
- `python3 benchmarks/reference_isolation.py`: PASS.

## Sealed-baseline arm identity

Case `pcr_jackpot-jackpot-m520-s25146` recovered from the sealed v18 case
manifest recipe (no v1-v21 arm rerun): R1 `b7b77170`, R2 `2d950c54`,
truth `ccb0524c`, labels `4520e842`, manifest `0190208d`.

| arm | binary | FASTA sha256 | sealed baseline |
|---|---|---|---|
| default (feature off) | `0026520d` | `3d5cf781` | v18 `off` `3d5cf781` |
| `umi-copy-clamp` + assigned-denominator | `40320ae9` | `89a1aa72` | v18 `clamp` `89a1aa72` |

The v23-combination log additionally contains
`IVANKA_COMPONENT_MOLECULE_SUPPORT component=1 molecules=51 identities=975 max_identities=29`,
matching the sealed v23 native line. The local binary hashes differ from the
sealed v18/v23 hashes because this branch carries a later source lineage and
a different build environment; behavior on the case is byte-identical.

## Integration

Not merged into `maxloop/next`: that branch does not contain the unmerged
UMI/molecule experiment stack or the
`umi-independent-assigned-denominator-experiment` feature (verified by tree
search at `origin/maxloop/next` `9fec15c1`). This increment stays on the
experimental branch line; enabling the feature or merging the stack is not
requested.
