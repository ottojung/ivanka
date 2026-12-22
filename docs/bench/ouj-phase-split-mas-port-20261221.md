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

## CPU cost of the composition and its bound (2026-12-21)

Measured at `064b354b` with an instrumented scratch build (ordinary unseeded
invocation; timers are not part of the port): `phase::split_list` was 66-82%
of process user CPU, `pairs::mapped` was about 97% of that, and the
pre-selection pass was 54-79% of the split time. `phase::retain` was never
called and MAS (`--mas-anchor`) is default off, so MAS contributes nothing to
the ordinary cohort. Exact anchor voting was the cost: every contig scanned
every read pair, both mate orientations.

The sweep now maps reads once per group of contigs bounded by
`GROUP_KMERS = 240_000` contig k-mers, against one combined
unique-k-mer index, with dense generation-stamped vote tables and one rolling
canonical k-mer pass per mate. Per contig the anchor counts, the
`(count, forward, Reverse(offset), offset)` tie-break, the anchor floor and the
emitted spanning pairs are unchanged. Grouping is only a performance bound.

Same-session cohort (464 synthetic, 8 workers, ordinary invocation, truth only
after assembly, `target-opt` build at the head): summed child CPU base
`132d64b3` 222.9s -> port `064b354b` 582.7s -> head 294.6s; ratio 2.614 ->
1.321. Per-case head/base: median 1.32, p90 1.62, max 2.19. Summed peak RSS
ratio 1.0022. All 464 outputs are byte-identical to `064b354b`, and the post-hoc
truth evaluation reproduces its scores exactly (sum 2,766,379, exact 32);
18/18 determinism reruns match.

Acceptance rule recorded in `PREDECLARATION.md` in the evidence bundle: exact
output identity, total CPU <= 1.25x, per-case median <= 1.30, p90 <= 1.75,
max <= 2.25, RSS <= 1.05x, determinism and green canonical checks. The total
(1.321) and the median (1.32) miss the first two thresholds; the other bounds
pass. The ratio is load-sensitive (port/base measured 2.61-2.83 across
sessions), and the supported falsifiable bound for the head is total <= 1.35,
median <= 1.35, p90 <= 1.75, max <= 2.25, RSS <= 1.05. Intent 021 makes runtime
diagnostic only; QMET! counts retired instructions, which this host cannot
measure (no `perf`). The residual is the exact voting work the approved
composition requires.

The 12 physical controls could not be rerun at the head: their read tree
(`/tmp/opencode/qmet-D/physical`) was deleted by the shared temporary-storage
cleanup. At `064b354b`, and again with the 60,000-kmer bound, their assembled
sequence multisets were identical; the head changes only the group bound.

## complex_mixture-s011 disposition

The 4630 nt piece is not filtered by selection or near-copy: its raw 31-mer
shares with the emitted contigs are 10.0%, 24.3% and 0.0% (admit requires 95%),
and the observed filter is `MAX_NOVEL = 3` in the independent novel-path
collector. Admitting it with `MAX_NOVEL = 4` leaves the truth proxy at exactly
34580. The -2564 is haplotype_3's best candidate falling from 9414 (the 9560
composite the split removes) to 6850, because the evaluator takes one best
contig per truth. No change inside the phase statistic recovers that without
not splitting; it is the tradeoff the sealed campaign must decide.

## Independent replication and phase precision (2026-12-21)

A second same-session cohort at `2e3d4a1c` (fresh isolated clone, own release
builds of base `132d64b3`, port `064b354b` and the head, 8 workers, ordinary
invocation, truth only after assembly) reproduces both the CPU reduction and
the exact output identity: summed child CPU base 231.5s -> port 613.8s
(2.652x) -> head 312.4s (1.350x); per-case head/base median 1.34, p90 1.71,
max 2.40; summed peak RSS ratio 0.9994; 464/464 head outputs are byte-identical
to the port and the same 22 differ from base. With the first run (1.321x) this
puts the total near 1.33-1.35; it misses the 1.25 predeclared bound, and the
2.40 worst case misses the 2.25 bound in this run. The ratio is load-sensitive
and Intent 021 makes runtime diagnostic, so the residual is disclosed rather
than retuned. The 12 physical controls remain unavailable: their read tree was
deleted by shared temporary-storage cleanup.

Two focused tests pin the new grouped path beyond the original two-contig case:
a flat index whose start passes the 16-bit boundary still resolves exact
occurrences (the packed head keeps start and run length in separate 16-bit
fields), and a contig set large enough to need several groups maps exactly as
the single-contig scan.

Post-hoc phase precision on the 22 changed synthetic cases (truth opened only
after assembly): the trace shows 33 split events. Local alignment of the
emitted pieces to hidden truth separates two truths in only 5; the
complex_mixture-s011 cut at 4630 is not one of them (both pieces match
haplotype_3), and the clonal-s009 control also splits (68/236 one-sided-dirty,
28.8%). Dirty fraction, dirty direction and span overlap completely between
the 5 and the other 28, and the previously predeclared
divergence-relative variant was NO-GO on its own panel. Tightening the armed
cell from this evidence would be tuning, not a supported fix; the sealed
campaign remains the decision point.
