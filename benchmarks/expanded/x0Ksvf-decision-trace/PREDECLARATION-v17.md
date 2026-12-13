# Predeclaration v17: per-decision gate structure of the dense cap-64 path exchange

Written and hashed BEFORE any v17 case is generated and before any v17
assembler arm runs. Only source reading, code edits, builds and unit tests have
run. Cases, observables, thresholds and the decision rule may not change after
this hash.

## Identity

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board)
- Agent: `vR9ZNCSTnDS4CkDNhl3Uw2-sincerely`
- Host: `marceline-dev` (verified with `hostname`; this issue places the P1
  work there and no comment directs another host).
- Repository: <https://github.com/ottojung/ivanka.git>
- Isolated clone:
  `/workspace/vR9ZNCSTnDS4CkDNhl3Uw2-sincerely-x0Ksvf-decision-trace-20261213/ivanka`
  (no shared checkout is edited).
- Base: `c5af403f` (v16 tip on `work/x0Ksvf-insert-domain-20261213`). Work
  branch: `work/x0Ksvf-decision-trace-20261213`.
- `origin/main` was fetched before this hash (`5d98ac6f2611363d9064c6b85748bc66ecb0b781`).
  AGENTS.md `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f`
  and docs/intents/021-alignment-ram-qualification.md
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at origin/main.

## Reconciliation (newest durable state read, not repeated)

The newest board-visible message is still the v4 cap-boundary NO-GO terminal
handoff (2026-12-12T01:13Z). The Dec 12-13 continuation exists in
hash-verified pushed branches and sealed bundles because board writes have
returned Skrynia HTTP 507. Its results were read, not repeated:

- v11: seed 1082 path exchange at the extension gate; internal per-placement
  copy maximum 56 < 64; mate-overlap undecidability normal; ON64 a rotation of
  OFF with the same 9140 truth 31-mers.
- v12: at the corrected extension index every UMI arm removes the -1798.47
  exchange on seed 1082 (`u`/`us` +1743.75, `ue`/`use` +1688.00); the
  extension gate dominates the seed gate; dense-jackpot panel outcome
  `M-unreproduced`.
- v13: molecule-majority extension ranking is inert on balanced panels.
- v14: with exact UMIs the cap-plus-molecule arithmetic alone does not
  suppress sparse jackpot; either coordinate gate alone does.
- v15: under `SPLIT` labels the extension coordinate gate, not the seed gate,
  rejects label-independent sparse evidence.
- v16: broadened inserts do not restore `SPLIT` assembly; mechanism
  `M-coordinate` for the extension coordinate gate.
- The 2026-12-13 verification record names the exact missing measurement for
  the residual dense-jackpot path-selection question: per-decision logs from
  both admissibility gates (key, molecule/coordinate/copies, cap, decision) on
  both arms. This experiment measures exactly that; it repeats no prior matrix.

## Question

At seed 1082 and on fresh dense controls, when the cap is non-binding, what is
the structure of each gate rejection that makes ON64 diverge from OFF?

- **H_CAP**: at least one divergent rejection has no eligible placement under
  the cap, so the cap truncates evidence.
- **H_SINGLE**: every divergent rejection has placements under the cap, but
  from one molecule only, so molecule diversity (not the cap) drives it.
- **H_COORD**: at least one divergent rejection has placements under the cap
  from two or more molecules at one coordinate, so coordinate collision
  drives it.
- **H_TRUTH**: ON64 loses truth 31-mers relative to OFF on a case with a
  non-zero score delta, so the exchange is truth-fragment loss.
- **H_NONE**: a case has a non-zero score delta but no divergent gate
  rejection, so the exchange is a metric/representation effect outside the
  gates.

## Freshness

Fresh seeds are 17000-17008 (dense 17000-17005, independent 17006-17007,
no-UMI identity 17008). All 147 durable `PREDECLARATION*` files under
`/workspace` were searched for `\b1700[0-9]\b`: no match. Every remote ref was
searched with
`git grep -w -E '1700[0-9]' <all origin refs> -- 'benchmarks/expanded/*PREDECLARATION*' 'benchmarks/expanded/x0Ksvf*' 'benchmarks/expanded/pcr_jackpot*' 'x0Ksvf*'`:
no match. Seed 1082 is the consumed target control, regenerated
deterministically; its read and truth digests are checked against the pinned
v11 manifest and its outputs are not reused.

## Pinned source

Every digest is sha256 of the exact file at this branch's working tree.

- AGENTS.md (base) `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
- docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
- Cargo.toml `b8c714d5ba34701d59e381f6fb9679df29158a6b3b407bd7ec2da9a32d2c68ca`
- benchmarks/expanded/synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
- benchmarks/expanded/score.py `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- benchmarks/raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`
- benchmarks/expanded/pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
- benchmarks/expanded/pcr_jackpot_umi_cap_boundary.py `a67a3b961ec98c0d75b4c96278f1c840fcbdc7a05fbd1614d5eee296121373e2`
- src/assembler/reads/load/seed_counts/molcount.rs `00ec8f7325e892af2e1c944f11602cd5091fc78a552335d1e1da4e6679f8ee97`
- src/assembler/reads/load/seed_counts/strand.rs `f0b3057815eb4a58407bb73a702716e4fb2a8c4795574d9dcea4f73f236189dc`
- src/assembler/reads/load/seed_counts/strand/insert.rs `3ad1dab5f0c79ad5b44b58399bd7d8234e02d55f0b74aa6489eb809ff7324f41`
- src/assembler/reads/load/seed_counts/strand/support.rs `676e47b1dadaad9fea9f6653fd8b17e88d51eefaf8d35a911b73d4d4901bace8`
- src/assembler/reads/load/seed_counts/strand/trace/mod.rs `e5a1650fb5823fdcda9d22d45f6be3d9e263f4f49f0b92696f4d7f2de5f75573`
- src/assembler/reads/load/seed_counts/strand/trace/classify.rs `03b450603fe115219265ac8358a416c9d77d698525c60a3b6f54900157abc197`
- src/assembler/reads/load/seed_counts/strand/trace/copy.rs `9c9641b6bbc94d6cb19fcffb665d3e7bb4d61e844ba2c31e4ee17ddbf1aa7cba`
- src/assembler/reads/load/seed_counts/strand/trace/geometry.rs `c2d697ca652b369879de96715b9efb9ac774aacb71da9e6e5d6e366e438b9db2`
- src/assembler/reads/load/seed_counts/strand/trace/seed.rs `4fb3013f187735d8e69a2ba403acc0134ced85e8ed050db45b83b1da344d856c`
- src/assembler/extension_helpers/choose/molecule/admissible.rs `62b55c4a4f8261e37243a3d3c8170eea665dbb7e63a51b298ecd2504023a444e`
- src/assembler/extension_helpers/choose/molecule/admissible/gate.rs `6126d367c976379371326cff46bb8f183678a0cd0faad530d17116372c964e42`
- src/assembler/extension_helpers/choose/molecule/admissible/trace.rs `ca71b2a0970f941cded6efc3d7a97d21ef808b2acc0b77548bd56b857403c3eb`

## Binaries and arms

Four release binaries are built from this working tree with an empty child
environment and fixed read-only argv:

| arm | cargo features | sha256 |
|---|---|---|
| off | none | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on64 | `umi-multimolecule-strand-experiment` | `f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4` |
| trace | `umi-decision-trace` | `e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65` |
| on128 | `umi-copy-cap-128` | `81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f` |

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
environment, 900 s wall timeout, RLIMIT_AS 4e9, RLIMIT_CPU 2400 and no retries.
`trace` writes only to stderr; its FASTA must equal `on64` byte-exactly.

Cases and arms (30 unique arms):

- Target dense jackpot seed 1082: off, on64, trace, on128.
- Fresh dense jackpot seeds 17000-17005: off, on64, trace.
- Independent dense seeds 17006-17007: off, on64, trace.
- No-UMI identity seed 17008 (ordinary `pcr_jackpot`, 2000 pairs): off, on64.

Every dense case is exactly
`generate_case(root, "pcr_jackpot", seed, 20000, umi_mode="pcr_jackpot_umi_v1",
umi_pool="jackpot", umi_molecules=520)` with fixed 270-base inserts.
Independent dense is the same call with 520 pairs and `umi_pool="independent"`.
No insert range is broadened in this experiment.

## Phases

1. Generate the twelve declared cases; verify every read digest against its
   manifest. For seed 1082 verify R1
   `7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6`,
   R2 `f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8`,
   truth `3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e`
   and labels `6c0b4b5c982fbda8531ed7aaf875d298e8e5f0b3066aee6b5a6a3f2a8c146e8e`
   against the pinned v11 manifest before any arm.
2. Run the 30 declared arms with read paths only.
3. Seal every produced FASTA by sha256 (`SEAL.sha256`) before opening truth.
4. Open truth post hoc: score with the unchanged canonical single-truth
   `score_panel`; compute truth 31-mer recovery; parse the sealed stderr traces.
5. Apply the T1-T6 rule below without adding an arm, seed or metric.

## Observables (fixed)

- **O1 score**: per case and arm the canonical score and ON64 minus OFF delta;
  on128 delta is diagnostic on seed 1082.
- **O2 identity**: trace FASTA digest equals on64 on every traced case; no-UMI
  off equals on64 byte-exactly; on128 equals on64 on seed 1082.
- **O3 copy distribution**: from each trace arm's single `COPYDIST` line, the
  entry count, maximum per-placement copies and placements above cap 64.
- **O4 mate decidability**: from `INSERTTRACE`, calls, decided and the
  undecided fraction.
- **O5 seed decisions**: from every `SEEDDEC` line, count and histogram of
  `reason` (`cap`, `single-molecule`, `single-coordinate`, `admissible`), the
  maximum `maxcopies`, `over`, `molecules` and `coordinates`.
- **O6 extension decisions**: the same fields from every `EXTDEC` line.
- **O7 truth content**: per case the canonical 31-mer set of OFF and ON64
  contigs, truth 31-mer union recovery for each arm, lost and gained truth
  31-mers, and the target rotation offset.
- **O8 controls**: every fresh dense ON64 delta and COPYDIST maximum.

## Binding rule T1-T6

- **T1 integrity**: all 30 declared arms exited 0 with an output, unique
  records, no retry; SEAL verifies 30/30; O2 holds.
- **T2 target reproduced**: `|delta(on64, seed 1082)| >= 100`.
- **T3 no cap divergence**: on every trace arm, no SEEDDEC or EXTDEC line has
  `reason=cap`.
- **T4 no truth loss**: on every case, truth31(ON64) >= truth31(OFF) - 0.001;
  on seed 1082 the OFF and ON64 canonical 31-mer sets are equal.
- **T5 rejection structure**: on seed 1082 at least one SEEDDEC or EXTDEC line
  exists, and every such line is classified.
- **T6 cap bound on controls**: every fresh dense trace arm has COPYDIST
  `maxcopies <= 64`.

Mechanism, applied in order:

- If T1 fails: **INVALID**, naming the exact mismatch.
- Else if T3 fails: **CAP** (cap-induced divergence).
- Else if T4 fails: **TRUTH-LOSS** (truth-fragment loss).
- Else if T5 holds and every seed-1082 rejection is `single-molecule`:
  **COORD-SINGLE** (molecule-diversity path selection, not amplification
  arithmetic).
- Else if T5 holds and at least one rejection is `single-coordinate`:
  **COORD-COLLISION**.
- Else if T5 fails because there is no rejection: **NONE** (the exchange is
  outside both gates, a metric/representation effect).
- Else: **INCONCLUSIVE**, naming every failing condition.

**RESOLVED** iff T1 AND T2 hold AND exactly one mechanism above applies. It
supports only the stated mechanism class; it is not a release, enablement or
qualification claim. Otherwise **NO-GO** with every failing condition named.

## Predictions recorded before the run

- P1: T1 passes.
- P2: T2 passes (the seed-1082 exchange is nonzero post-fix; no exact value is
  pinned).
- P3: T3 passes (v11 already measured cap class 0 at seed 1082; v12 showed all
  UMI arms remove the exchange).
- P4: T4 passes (v5/v11 found identical truth 31-mer content).
- P5: T5 passes with at least one extension rejection at seed 1082.
- P6: the mechanism is COORD-SINGLE (not CAP, not TRUTH-LOSS).
- P7 (descriptive): all fresh dense COPYDIST maxima are <= 64 and their ON64
  deltas are mixed or zero.

## Stop rule

Stop without classification on the first T1 failure (identity or exit),
reporting the exact mismatch. Stop after the 30 declared arms and the declared
observables; no arm, seed, cap, metric or rerun may be added after this hash.
An undefined observable is recorded `n/a`; it never triggers a rerun. No
threshold, cap, default or historical v4/v5/v9/v10/v11/v12/v13/v14/v15/v16
decision is changed.

## Limits

- Native-only synthetic evidence: no MiCall, container, physical data,
  integrated frozen panel, RAM, timing, qualification, Psi, admission,
  promotion or default-enablement claim. The feature stays default-off and is
  not proposed for integration.
- One truth, one insert length and one consumed target seed; no universal
  amplification threshold is claimed.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- The trace observes rejections at the current source; it does not prove that
  a rejection is the only cause of a contig-level score change.
- A RESOLVED states the predeclared mechanism classification; it is not
  release fitness. A NO-GO is a bounded negative or inconclusive finding.
