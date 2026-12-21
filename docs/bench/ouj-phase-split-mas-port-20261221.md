# OUJ phase-split + MAS composition ported onto maxloop/next

Date: 2026-12-21. Base: `origin/maxloop/next` `9180a0ef223f`. The port
commit `28d76e0d` was prepared on `257fc7085fc7`; this head merges the
current integration head `9180a0ef` (default-off near-copy experiment) so
it can land non-force. No path of the port overlaps that merge.

## Why this is a port

The board-approved composition `396f9a725fa5` (26 paths, tree
`391046c97755`) cannot be merged into `maxloop/next`: every approved path
differs or is absent there, and `git merge-tree` reports two content
conflicts. This branch applies the same composition delta to
`maxloop/next` as a new commit; `396f9a7` itself is not merged or rebased.

## Conflict resolutions

- `src/assembler/run/finish.rs`: keep `maxloop/next`'s current structure -
  `sequence::select` with the `(residual, rescue)` extra, `tandem::split`
  and the `audit_path` parameter. Add the approved pre-selection
  `audit::phase_split(&mut contigs, &mut counts, &reads, protected)` and
  build the reservoir pool from the split pieces with aligned counts.
  `sequence::select` already performs `audit::select` followed by the
  residual append and the diversity-preserving rescue append, so the
  approved inline copies of those three steps are not duplicated.
- `src/assembler/run/native_fragments/extension/mod.rs`: keep both the
  default-off `residual-fragment-emission` module and the new `phase`
  module.

All other 24 approved paths applied mechanically. The 15 new `phase`
files are byte-identical to the approved head. Four existing files differ
from the approved head only by newer `maxloop/next` code that the port
preserves (`finish/audit.rs` read-sequence argument, `reservoir/finish.rs`
phase-variant arguments, `native_fragments/mod.rs` residual re-export,
and the resolutions above).

## Validation at this commit

- `cargo fmt --all -- --check` PASS.
- `cargo test --release --locked --all-targets` PASS: 270 unit + 53
  contract + 13 experiments + 6 source lints, 0 failed.
- CI clippy deny set (correctness, suspicious, perf, complexity) PASS
  (exit 0, no denied lint; host-only `LD_LIBRARY_PATH` loader workaround,
  no source change).
- `benchmarks/reference_isolation.py` PASS.
- Native comparison: release binaries of `9180a0ef` (base) and this commit
  (port), ordinary invocation, `benchmarks/known_truth_eval.py` only after
  assembly. 464 synthetic cases: 442 byte-identical, 22 changed, all exit
  0. Summed best truth alignment 2,769,183.00 -> 2,766,379.00 (-2,804.00);
  exact truth haplotypes 32 -> 32. 12 changed cases keep the same sequence
  multiset (ordering/naming only); 10 change content. 4 improve, 5 worsen,
  13 are metric ties. Both arms are deterministic on rerun.
- Physical controls R090 R098 R107 R111 R120 R127 R131 R142 R152 R169 R184
  R198 (reads sha256-verified against the Janise staging tree): 12/12
  assembled sequences identical; R107 differs only in the contig name
  (`ivanka_3` -> `ivanka_4`), same 4101 nt sequence and byte count.

This is a native proxy, not QMET!.

| case | bytes base->port | contigs | truth base->port (delta) | exact | sequences |
|---|---|---|---|---|---|
| clonal-s009 | 9696 -> 9696 | 1 -> 1 | -982.00 -> -982.00 (+0.00) | 0 -> 0 | same multiset |
| complex_mixture-s010 | 38112 -> 35514 | 2 -> 2 | 28297.00 -> 28297.00 (+0.00) | 0 -> 0 | changed |
| complex_mixture-s011 | 28887 -> 24257 | 3 -> 3 | 37144.00 -> 34580.00 (-2564.00) | 0 -> 0 | changed |
| coverage_hole-s011 | 9137 -> 9100 | 2 -> 2 | -1268.00 -> -1221.00 (+47.00) | 0 -> 0 | changed |
| equal_strains-s001 | 19297 -> 19803 | 2 -> 2 | -1935.00 -> -1930.00 (+5.00) | 0 -> 0 | changed |
| equal_strains-s003 | 18832 -> 19339 | 2 -> 2 | 18237.00 -> 19252.00 (+1015.00) | 0 -> 0 | changed |
| gc_dropout-s011 | 9700 -> 10175 | 1 -> 1 | 9672.00 -> 9213.00 (-459.00) | 0 -> 0 | changed |
| hcv_hiv_30pct-s006 | 19351 -> 19834 | 2 -> 2 | 8954.00 -> 8511.00 (-443.00) | 0 -> 0 | changed |
| homopolymer_slippage-s000 | 9666 -> 9666 | 1 -> 1 | -907.00 -> -907.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s001 | 9729 -> 9729 | 1 -> 1 | 9705.00 -> 9705.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s003 | 9657 -> 9657 | 1 -> 1 | 9633.00 -> 9633.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s005 | 9654 -> 9654 | 1 -> 1 | 9627.00 -> 9627.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s008 | 9652 -> 9652 | 1 -> 1 | 9629.00 -> 9629.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s009 | 9698 -> 9698 | 1 -> 1 | -980.00 -> -980.00 (+0.00) | 0 -> 0 | same multiset |
| homopolymer_slippage-s010 | 9685 -> 9685 | 1 -> 1 | 9660.00 -> 9660.00 (+0.00) | 0 -> 0 | same multiset |
| long_inserts-s011 | 9697 -> 10173 | 1 -> 1 | 9666.00 -> 9209.00 (-457.00) | 0 -> 0 | changed |
| mate_quality_asymmetry-s009 | 9697 -> 9697 | 1 -> 1 | 9673.00 -> 9673.00 (+0.00) | 0 -> 0 | same multiset |
| minority_30pct-s001 | 19279 -> 19315 | 2 -> 2 | 19156.00 -> 19229.00 (+73.00) | 0 -> 0 | changed |
| minority_30pct-s014 | 19344 -> 31459 | 2 -> 2 | -1932.00 -> -1953.00 (-21.00) | 0 -> 0 | changed |
| minority_5pct-s003 | 10179 -> 10179 | 1 -> 1 | 15444.00 -> 15444.00 (+0.00) | 0 -> 0 | same multiset |
| overlapping_mates-s002 | 9709 -> 9709 | 1 -> 1 | 9682.00 -> 9682.00 (+0.00) | 0 -> 0 | same multiset |
| systematic_errors-s009 | 10162 -> 10162 | 1 -> 1 | 9189.00 -> 9189.00 (+0.00) | 0 -> 0 | same multiset |
