# Predeclaration width-v1: cap headroom on a wide amplification-ladder panel

Written and hashed BEFORE any case of this matrix is generated or any
assembler arm is run on it. Implementation edits, unit tests, formatting and
builds may run after this hash; if they reveal an implementation bug, the bug
may be fixed before the first case run, but the mechanism, pools, seeds, caps,
metric and GO/NO-GO rules below may not change. Any such change requires a new
predeclaration.

## Relation to the sealed experiments

- v1: `9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53`,
  seeds 1008-1023, NO-GO (jackpot-not-suppressed).
- v2: `d355a95ae379b5569653f62936cef85beced33ca79c7f7675543ddd4681efaf9`,
  seeds 1024-1039, GO for the per-placement copy rule.
- v3: `8ed0bb3fda72b1cf1707fe3cd8eef4ef03bbfabfb08fa5e5bbbc17a5f64b4152`,
  seeds 1040-1071, GO; core separated at {32,128,256,512}, not 1024.
- v4: `a8b868891c871342a0be3ce02fc267f9b72308cd17216d437716a14ce1bdccc9`,
  seeds 1072-1103, NO-GO. The only width failure was
  `independent-not-improved` (+5.95): at 1040 independent molecules OFF
  already recovers 0.9906 of truth 31-mers, so the pure-independent width
  panel measured saturation, not headroom. The dense-jackpot seed-1082
  question is a separate line owned by other branches and is not repeated
  here.

No earlier matrix is rerun or rescored. Seeds used by earlier panels
(900-915, 920-935, 940-955, 960-975, 976-991, 992-1007, 1008-1023, 1024-1039,
1040-1055, 1056-1071, 1072-1103, 1104-1211, 1212-1227, 1400-1407) are excluded.
This experiment starts from the sealed v4 branch tip and reuses the sealed v4
harness (runner helpers, arm execution, sealing and canonical scoring), not
any earlier case, output or run record.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: 4l5Jc2IrQFTu1q1lXthD6f-prelude
- Host: marceline-dev (verified by `hostname`; the issue places this work on
  marceline-dev)
- Repository: https://github.com/ottojung/ivanka.git
- Base: branch `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df4952137f083ee7e81e422a1f4582ceee` (the sealed v4 branch tip;
  origin/main ancestor for this stack is `d3fb50a5`). At this base:
  - AGENTS.md sha256
    `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
  - docs/intents/021-alignment-ram-qualification.md sha256
    `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  - Cargo.toml sha256
    `ab6f8251601e1c5dee6fa8c1e7e2321caf640de24b8db7b9b47ebde0ffb2d717`
  - benchmarks/expanded/pcr_jackpot_umi_cap.py sha256
    `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`
  - benchmarks/expanded/pcr_jackpot_umi_molecule.py sha256
    `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
  - src/assembler/reads/load/seed_counts/strand/support.rs sha256
    `5e4afc2843b7d6d64e4f6c75e1cea19b69583519f54b9ca58e037c301350a6b4`
  - src/assembler/extension_helpers/choose/molecule/admissible.rs sha256
    `4c138eb2409652a8947977e66abd0905c98c30eb08adde646ee565d24c3aedaa`
- origin/main `dfe0ba0e662f69742eebb809ad5ff3afad2ea74b` was fetched; its
  AGENTS.md (`35bd054a`) differs only in the December 12 P0 counted-attempt
  section, unrelated to this native synthetic work. Intent 021 is unchanged
  (`9205af50`).
- New branch: `work/x0Ksvf-width-headroom-20261212`, started from the base
  above. Nothing is merged to main.

Implementation under this predeclaration (hashes recorded before the hash of
this document; the v2/v3 cap mechanism itself is unchanged):
- benchmarks/expanded/synthetic.py
  `0bc7fb4de7f7f813537f5eac57ff1bfd61bd34fde236c07838e2d196868b2242`
- benchmarks/expanded/pcr_jackpot_umi_cap_width.py
  `c34d96f4b4afcdc6cbbb27e656ad5ff56337587113cc29b8fd3a06b997712b22`
- benchmarks/test_pcr_jackpot_umi.py
  `28b6da9aca19aad97d2bbbb8d99043a3df59ed94bc01595cb01f408cfdbdb591`
- benchmarks/test_pcr_jackpot_umi_cap_width.py
  `e7283b374431bbf13ed151f58b4283e164e8ae1321ea3518a785995af850731c`

## Question and hypotheses

Q: v4 showed that a pure-independent width panel cannot improve because OFF
is already saturated there. Does the copy-cap rule produce a genuine
improvement on a wide panel that also carries amplification bias, and at what
width does that headroom disappear?

H1 (headroom survives): on the predeclared hard width 780, the mixture panel
shows ON64 improvement over OFF, and the improvement shrinks toward zero at
width 1040 as OFF saturates.
H0 (no headroom): the amplification ladder adds no OFF deficit at width 780;
ON64 does not improve.

The ladder makes the cap sweep meaningful: the lightest stratum has exactly 40
copies, so cap 16 rejects it while cap 64 admits it; the middle stratum has 80
copies, so cap 64 rejects it while cap 96/128 admit it; the heavy stratum has
800 copies and is rejected by every tested cap.

## Mechanism and implementation (default-off)

The v3 mechanism is unchanged: strand-invariant fragment coordinate
`q = min(o, insert - K - o)` from the mate overlap; one `(molecule, q)` entry
per distinct pair placement; placement-level copy counts; extension placement =
matched suffix length; a base or seed is admissible only with two entries of
different molecule, different coordinate, and at most `COPY_CAP` copies each.
No reads or UMIs are duplicated, synthesized or reassigned; truth and labels
are never assembler inputs. `COPY_CAP` remains a compile-time experiment
constant (primary 64, sweep 16/96/128 via the existing mutually exclusive
`umi-copy-cap-*` features). There is no runtime environment or CLI cap; every
invocation stays reads-only.

The one generator addition is a benchmark-only mixture pool
(`umi_pool="mixture"`): the first 39 molecules form the amplification ladder
(13 molecules at 800 pairs, 13 at 80, 13 at 40; each molecule keeps one
fragment and one UMI, so its per-placement copy count is exactly its stratum
value), and the remaining molecules are independent with exactly one pair
each. The pair schedule is shuffled deterministically from the case seed. The
pool exists only under this explicit UMI mode; every existing pool takes the
same code path as before, and the canonical generator digests for existing
pools are covered by the existing tests.

## Pools

All seeds are fresh: 2048-2055 (8 seeds per pool), disjoint from every earlier
panel. Fixed 270-base inserts; HXB2-derived truth from the active generator.

| pool | generator pool | independent molecules | ladder pairs | pairs | molecules |
|---|---|---:|---:|---:|---:|
| mixture-520 | mixture | 520 | 11960 | 12480 | 559 |
| mixture-780 | mixture | 780 | 11960 | 12740 | 819 |
| mixture-1040 | mixture | 1040 | 11960 | 13000 | 1079 |
| amplified-only | mixture | 0 | 11960 | 11960 | 39 |
| independent-780 | independent | 780 | 0 | 780 | 780 |
| independent-1040 | independent | 1040 | 0 | 1040 | 1040 |

## Arms and execution

- BASE: binary from pristine `d3fb50a5`, no features.
- OFF: binary from this branch tip, no features.
- ONc: this branch tip, `--features umi-copy-cap-c` for c in
  {16,64,96,128}; ON64 is the primary.
- Primary pool mixture-780: OFF and ON16/ON64/ON96/ON128 on all 8 seeds
  (40 arms). Every other pool: OFF and ON64 on all 8 seeds (80 arms).
- Identity subset: I1 = BASE vs OFF on one case of each of
  {mixture-780, independent-1040, amplified-only} at seed 2048 (3 arms);
  I2 = BASE vs OFF vs ON64 on ordinary no-UMI
  `generate_case("pcr_jackpot", seed, 2000)` for seeds 2048 and 2049 (6 arms).
  Total 129 arms.
- Invocation (all arms, all cases): empty environment, argv exactly
  `--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
  --output <arm-output>.fasta`. No seeds, audit, mas, cap, insert or
  environment arguments. Native-only: no MiCall, no container, no integrated
  panel.
- Truth stays sealed inside each case during generation and running; the run
  phase never opens it. Exit code, stderr and output digest are recorded per
  case. No retries. A failed/empty/missing output scores 0.

## Primary metric (truth opened only after sealing)

After every run, all FASTA outputs are hashed into a SEAL file. Only then is
hidden truth opened, post hoc, by the scorer. Per case: the canonical
single-truth `score_panel` from benchmarks/raw_multitruth_alignment.py applied
to the case's single haplotype and the arm's contigs: S = 10000 * (best
distinct contig local-alignment points) / (truth length), symmetric in
orientation, no stitching. Delta at cap c = S_ONc - S_OFF on the same case.
Runtime, contig counts and 31-mer recovery are diagnostics only.

## Helper definitions (fixed above)

For deltas d over n cases:
- suppressed: mean(d) <= -100 AND #{d <= 0} >= ceil(0.875 n).
- independent-improved: mean(d) >= +50 AND no d < 0 AND
  #{d > 0} >= ceil(0.875 n).

These are the v2/v3/v4 margins verbatim (50 points is 0.5% of the truth, 100
points is 1%).

## GO / NO-GO rule (binding, fixed above)

B1. I1 and I2 byte identity holds exactly on every identity case, and every
    sealed arm exited rc 0.

B2. The named v4 width failure is retested with headroom: ON64 on
    mixture-780 is independent-improved.

B3. The wide saturation bound does not regress: mean delta of ON64 on
    mixture-1040 is >= -50.

B4. Negative control: ON64 on amplified-only is suppressed (there is no
    independent evidence to rescue it).

B5. The pure wide control does not regress: mean delta of ON64 on
    independent-1040 is >= -50.

Final GO iff B1 AND B2 AND B3 AND B4 AND B5. Otherwise NO-GO with each failing
condition named:
`identity-byte-identity-failed`, `nonzero-arm-exit`,
`mixture-width-not-improved`, `mixture-1040-regression`,
`amplified-only-not-suppressed`, `independent-1040-regression`.

The cap curve on mixture-780, the mixture-520 and independent-780 deltas, and
the truth-31-mer/OFF-fraction diagnostics are reported descriptively in full,
whether or not they are binding. No threshold is tuned after the run and no
arm is rerun under this predeclaration.

## Falsifiable predictions recorded before the run

- P1: B2 holds: mixture-780 ON64 mean delta >= +50 with no negative seed.
- P2: mixture-520 improves at least as much as mixture-780 (more OFF
  headroom at lower width).
- P3: mixture-1040 does not improve (mean < +50) but does not regress
  (mean >= -50), i.e. the headroom is saturated by width 1040.
- P4: amplified-only is suppressed by ON64.
- P5: the mixture-780 cap curve is flat within +/-50 across caps
  {16,64,96,128}: independent evidence dominates and the admitted 40/80-copy
  strata are too small to change the score materially.
- P6: independent-1040 stays non-negative and independent-780 improves or
  stays flat.

## Explicit limits

- Native-only: no integrated frozen-MiCall panel, no physical data, no
  qualification, promotion or default-enablement claim. The feature stays
  default-off and is not integrated here.
- Exact UMI equality is assumed to be original-molecule identity; the
  umi-collision and umi-error pools bound that assumption in v1-v4 and are not
  claimed as successes.
- The amplification ladder is a designed mixture, not a biological
  amplification rate. The HXB2 truth is one haplotype and the fragment set is
  one fixed 270-base insert model.
- Widths 520/780/1040 scale the independent component only; the ladder is held
  fixed, so width comparisons isolate independent-evidence abundance.
- Per-k-mer and per-base molecule counts come from the loaded pair set;
  residual in-memory subsets without headers fall back to read counts.
- The score is an isolated raw contig-to-truth alignment, not the end-to-end
  MiCall objective (Intent 004).

## Disclosed implementation activity before this hash

Source reading, hash verification and clone/branch setup; the generator
mixture-pool addition and its unit tests; the width runner and its unit tests;
`cargo fmt`/focused Python test runs. One non-matrix generator smoke at seed
9999 (2 independent molecules, real ladder) was generated under /tmp and
deleted; no assembler arm ran on it and it is not part of this matrix. No
declared case of this matrix has been generated and no assembler arm has run
on one.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

cargo build/test for BASE/OFF/ONc; generation and the sealed matrix via the new
runner `benchmarks/expanded/pcr_jackpot_umi_cap_width.py` (phases generate ->
run -> seal -> score) importing the sealed v4 harness; canonical Python/Rust
suites; reference isolation; SHA256SUMS over the evidence bundle; Otto-signed
commit on branch `work/x0Ksvf-width-headroom-20261212`.
