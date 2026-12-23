# Predeclaration v31a: corrective inventory for pair-prefix consumption

Written and hashed BEFORE the v31 cohort arm runs. v31
(`b705313170c8d392b685e1027e204315f5599153a3e524916b49a15ef6b07a5b`)
remains binding except for the exact file inventory below. The predicate,
thresholds, feature name, cohort and its digests, arms, model panel,
endpoints, validity gates and decision rule are unchanged.

## Why

The structural lint (50 code lines per Rust file, 10 direct directory
entries) put the consumption tests under `pair_prefix/consume/tests/`
instead of the single planned file, so the v31 inventory no longer matches
the tree. `single/tests/mod.rs` is unchanged. No semantic edit was made.

## Corrected exact inventory

- `Cargo.toml`: the feature
  `independent-pair-prefix-consumption-experiment = ["independent-pair-prefix-tolerant-experiment"]`.
- `src/assembler/run/read_backed/ranking/independent/single/pair_prefix/mod.rs`:
  cfg the consumption module.
- `.../pair_prefix/consume/mod.rs`: predicate, decision, report line and the
  `selected` entry point.
- `.../pair_prefix/consume/tests/mod.rs`: shared summary helper.
- `.../pair_prefix/consume/tests/decision.rs`: T1-T8.
- `.../pair_prefix/consume/tests/selection.rs`: T9-T12.
- `.../single/mod.rs`: two cfg-gated lines around the unchanged threshold call.
- `benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v31-20261222.md`.
- `benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v31a-20261222.md`.
- `benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v31-20261222/`:
  `REPORT.md`, `decision.tsv`, `COMMANDS.txt`, `ON-T.log`, `ON-T.fasta`,
  `ON-C.log`, `ON-C.fasta`, `ON-I.log`, `ON-I.fasta`, `SHA256SUMS`.

No other file changes. `single/tests/mod.rs` is not part of this increment.
The twelve tests and the expected 274-test feature total are unchanged and
were verified before this hash. No gate, cap, threshold, boundary, default,
MiCall, main or maxloop/next change; no qualification or P1-pass claim; the
feature stays default-off.
