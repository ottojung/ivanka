# Predeclaration: extension same-coordinate singleton admissibility

Written and hashed BEFORE any declared case is generated and before any
declared assembler arm runs. Only source reading, code edits, builds and
in-memory unit tests have run. Cases, arms, observables, thresholds and the
decision rule may not change after this hash.

## Identity

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board)
- Agent: `L43e9vxkRTRDuxqnSxN33k-nominally`
- Host: `marceline-dev` (verified with `hostname`; the issue places this
  Ivanka P1 work there).
- Repository: <https://github.com/ottojung/ivanka.git>
- Isolated clone:
  `/workspace/L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214/ivanka`
  (no shared checkout is edited).
- Base: `729ba110` (the latest pushed x0Ksvf experiment tip; source under
  `src/`, `Cargo.toml` and the scoring modules is identical to the v17 tip
  `e26bb679`). Work branch: `work/x0Ksvf-extension-singleton-20261214`.
- `origin/main` was fetched before this hash (`f564e77c`). AGENTS.md
  `75d6965d` and `docs/intents/021-alignment-ram-qualification.md`
  `9205af50` were read at `origin/main`; the branch base carries the older
  AGENTS.md `552756a8`.

## Reconciliation (newest durable state read, not repeated)

The newest board-visible message is the v4 cap-boundary NO-GO terminal
handoff (2026-12-12T01:13Z). The Dec 12-14 continuation is durable only in
pushed branches and sealed evidence because board writes have returned
Skrynia HTTP 507. Its results were read, not repeated:

- Seed 1082 (consumed): v11 found an extension-gate path exchange with copy
  maximum 56. v12 found the extension gate dominates at the corrected index.
  v17 traced every rejection: no cap-class rejection at 1082; the classes are
  single-molecule and single-coordinate; ON128 equals ON64; at the corrected
  index the case is +1688.00 with truth recovery 0.9478 -> 0.9949. The
  original v4 -1798.47 was a contig-origin/duplication representation effect
  with identical canonical 31-mer content.
- v15: with `SPLIT` labels (every pair its own molecule, so the cap cannot
  bind), the extension coordinate gate is the only single gate that still
  suppresses; the seed gate is inert. Its requirement is two placements from
  different molecules at different coordinates.
- v16: broadened inserts do not restore `SPLIT`; mechanism `M-coordinate`.
- v17: per-decision structure; recommended a target-scoped cap-binding test.
- cap-binding (hin9x1n8): at a binding dense target ON128 is byte-identical
  to ON64; on deep panels cap truncation is real but not general (1 of 6
  recovered, 5 not), and cap 128 is not monotonically better.
- B2 dense-jackpot follow-up (`0602ced1`): fresh dense ON64 losses are small,
  unrecovered at ON128 on non-binding cases; NO-GO G3/G5/G7.
- Width ladder (`486f40ee`) and v5 mixture (`729ba110`) measured independent
  width headroom and a mixture NO-GO; neither reopens this question.

This experiment is the unimplemented follow-up of v15/v17: it changes the
extension admissibility rule itself, which no prior branch did.

## Question and hypothesis

Under `SPLIT` labels the extension coordinate gate rejects evidence even
though every supporting pair is a distinct molecule with one copy, because
it also requires two distinct coordinates. Hypothesis **H-SINGLETON**: that
coordinate-distinctness clause misclassifies unamplified independent evidence
as amplification; admitting two distinct molecules at one coordinate when
each has exactly one copy, with the copy cap and the distinct-molecule
requirement unchanged, recovers `SPLIT` assembly while amplified (`EXACT`)
jackpot evidence stays inadmissible.

The competing outcome **H-NOT-SPECIFIC**: the relaxation also admits
amplified evidence, so the coordinate clause is what carries amplification
specificity and must stay.

## Mechanism (default-off cargo feature)

`umi-extension-singleton-coordinate` implies the existing
`umi-multimolecule-strand-experiment`. In
`extension_helpers/choose/molecule/admissible/gate.rs` the pair test becomes

    molecule != other && count <= COPY_CAP
        && (at != there || (copies == 1 && count == 1))

only when the feature is enabled; otherwise the existing `at != there`
condition is unchanged. No other gate, cap, ranking, output format, default or
production path changes. Reads are never duplicated or synthesized.

## Pinned source at this branch tip

- AGENTS.md (origin/main) `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f`
- docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
- Cargo.toml `047910e88370887377189634192b793b012b89cd1b3fe79c790bc1d87097e761`
- benchmarks/expanded/synthetic.py `0bc7fb4de7f7f813537f5eac57ff1bfd61bd34fde236c07838e2d196868b2242`
- benchmarks/expanded/score.py `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- benchmarks/raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`
- benchmarks/expanded/pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
- src/assembler/extension_helpers/choose/molecule/admissible.rs `8e9cbaa51d2eab074754a253b0483f1ccfdf59d2c4be46b494fc76b11e84f150`
- src/assembler/extension_helpers/choose/molecule/admissible/gate.rs `30f24215d9aeca7dc17ee013a7d27577af32fdf86d42e7ab1b401259b23f4009`

## Binaries and arms

Release binaries built from this working tree with `CARGO_TARGET_DIR` outside
the repository, `CARGO_INCREMENTAL=0`, `cargo build --release --locked`:

| arm | cargo features | sha256 |
|---|---|---|
| off | none | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| current | `umi-multimolecule-strand-experiment` | `6be6a9dce757a73fbe5d9fbb72a144bba3a1312724afcf57c7e8fbeb563a862a` |
| relaxed | `umi-extension-singleton-coordinate` | `cff0a0fea4f6d720f7d7bd7344566d00884814e6adddd2b97b3ebcdf7255acd7` |

`off` reproduces the sealed v17 OFF binary exactly. `current` differs from
the sealed v17 ON64 binary only because the added source lines shift code
metadata; its behavior is compared by output, never by binary hash.

## Cases (fresh seeds 21000-21051)

Generator `benchmarks/expanded/synthetic.py` `generate_case` at the branch
tip; fixed 270-base inserts unless stated.

- Sparse paired panel, seeds 21000-21005: `pcr_jackpot`, 10000 pairs,
  `umi_mode=pcr_jackpot_umi_v1`, `umi_pool=jackpot`, `umi_molecules=13`.
  Each seed yields an `EXACT` case and a `SPLIT` case (UB:Z-only relabel:
  every pair gets a fresh unique 12-nt UMI, skipping every original UMI;
  read names, sequences and qualities are unchanged and hidden truth is
  copied byte-identically).
- Independent dense, seeds 21010-21012: `umi_pool=independent`,
  `umi_molecules=520`, 520 pairs.
- Clonal, seeds 21020-21022: `umi_pool=clonal`, `umi_molecules=13`,
  10000 pairs (the pool carries one molecule).
- Dense jackpot, seeds 21030-21032: `umi_pool=jackpot`,
  `umi_molecules=520`, 20000 pairs.
- UMI collision, seeds 21040-21041: `umi_pool=umi-collision`,
  `umi_molecules=13`, 2000 pairs.
- UMI error, seeds 21042-21043: `umi_pool=umi-error`, `umi_molecules=13`,
  2000 pairs.
- Consumed target control, seed 1082: dense jackpot as above; read, truth and
  label digests must match the pinned v11 manifest. It is a control only and
  selects nothing.
- No-UMI identity, seeds 21050-21051: ordinary `pcr_jackpot`, 2000 pairs.

28 cases: 26 UMI + 2 identity. 84 arms: all three arms on every case.

Freshness: every seed literal 21000-21051 was searched in every remote ref
(`git grep` over all `refs/remotes/origin` for `benchmarks/expanded/*PREDECLARATION*`,
`benchmarks/expanded/x0Ksvf*`, `benchmarks/expanded/pcr_jackpot*` and `x0Ksvf*`)
and in the live board text; no match.

## Execution

Every arm is exactly

    --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT

with an empty environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU`
2400, no retries. Truth and labels are never passed to the binary. Case
generation writes hidden truth; the run phase does not open it. All outputs
are sealed by sha256 before truth is opened; scoring is the unchanged
canonical single-truth `score_panel` with truth 31-mer recovery as a
diagnostic.

## Observables (fixed)

- O1 score per case and arm; delta = arm score minus `off` score on the same
  case.
- O2 truth31 union recovery, contig count and maximum contig length per case
  and arm.
- O3 `SPLIT` validity: every derived case differs from its source only in
  UB:Z tokens, has unique per-pair UMIs disjoint from the originals, and
  copied hidden truth byte-identically.
- O4 identity: no-UMI outputs byte-identical across the three arms.

## Binding rule R1-R7

- **R1 integrity**: all 84 declared arms exited 0 with an output, unique
  records, no retry; `SEAL.sha256` verifies 84/84; O3 and O4 hold.
- **R2 SPLIT recovery**: over the six `SPLIT` cases,
  mean(relaxed - current) >= +100, relaxed >= current on at least 5 of 6,
  and mean(relaxed - off) >= -50.
- **R3 EXACT suppression preserved**: over the six `EXACT` cases,
  mean(relaxed - off) <= -100 and mean(relaxed - current) <= +50.
- **R4 independent non-regression**: over the three independent-dense cases,
  mean(relaxed - current) >= -10 and mean(relaxed - off) >= +50.
- **R5 clonal suppression**: over the three clonal cases,
  mean(relaxed - off) <= 0.
- **R6 dense non-regression**: over the three dense-jackpot cases,
  mean(relaxed - current) >= -50.
- **R7 collision/error no material worsening**: for each of the
  UMI-collision and UMI-error pairs, mean(relaxed - current) >= -50.

**GO** iff R1-R7 all pass: the singleton relaxation is specific enough to
warrant a separately predeclared integration review. Otherwise **NO-GO**,
naming every failing condition. H-NOT-SPECIFIC is supported if R3 fails; a
NO-GO is a bounded negative finding, not a rerun trigger.

## Predictions recorded before the run

- P1: R1 passes.
- P2: R2 passes (v15 measured `SPLIT` extension suppression near -325).
- P3: R3 is the uncertain condition; if the relaxation admits amplified
  evidence, the EXACT mean will move materially toward zero.
- P4: R4 passes (independent fragments are singletons).
- P5: R5 passes (one molecule never satisfies distinct molecules).
- P6: R6 passes (the cap is non-binding on most dense seeds).
- P7: R7 passes (collision/error pools are small).
- P8 (descriptive): on the seed-1082 control the relaxed arm does not restore
  the original v4 -1798.47; all three arms are recorded for comparison.

## Stop rule

Stop without classification on the first R1 failure, reporting the exact
mismatch. Stop after the 84 declared arms and the declared observables; no
arm, seed, transform, cap, metric or rerun may be added after this hash. An
undefined observable is recorded `n/a`; it never triggers a rerun. No
threshold, cap, default or historical decision is changed.

## Limits

- Native-only synthetic evidence: no MiCall, container, physical data,
  integrated frozen panel, RAM, timing, qualification, Psi, admission,
  promotion or default-enablement claim. The feature stays default-off and is
  not proposed for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- One truth family, one fixed insert length and one consumed target seed; the
  `SPLIT` construction tests coordinate ties, not every possible independent
  geometry.
- A GO would support only the stated synthetic seam; it is not release
  fitness. A NO-GO is a bounded negative or inconclusive finding.
