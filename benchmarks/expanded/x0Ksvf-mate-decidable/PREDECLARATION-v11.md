# Predeclaration v11: mate-overlap decidability and internal copy distribution at the seed-1082 dense cap-64 regression

Written and hashed BEFORE any v11 case is generated and before any v11
assembler arm runs. Only source reading, code edits, builds and unit tests have
run. Cases, observables, thresholds and the decision rule may not change after
this hash.

## Identity

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board)
- Agent: `uh3ksyOAnGyYnqERuF5mKF-battle`
- Host: `marceline-dev` (verified with `hostname`; this issue places the P1
  work there). No other host is directed.
- Repository: <https://github.com/ottojung/ivanka.git>
- Isolated clone:
  `/workspace/uh3ksyOAnGyYnqERuF5mKF-x0Ksvf-jackpot-mechanism-20261213/ivanka`
  (no shared checkout is edited)
- Base: `d6d9fec78b93c6fd1b61ab2746c11527ac2e8f6a` (the v8 copy-support trace
  on top of the v4 tip `b78b17df`). Code commit:
  `a4904ed19d126acf6fb8f6c5747daf3129bd3a10` (Otto-signed; adds the
  mate-decidability and full copy-distribution traces plus the v11 runner).
  Work branch: `work/x0Ksvf-mate-decidable-20261213`.
- `origin/main` was fetched before this hash (observed
  `5d98ac6f2611363d9064c6b85748bc66ecb0b781`). AGENTS.md
  `75d6965d...` and Intent 021 `9205af50...` were read there; the same two
  files at the base are `552756a8...` and `9205af50...`.

## Reconciliation (newest durable state read, not repeated)

- Board: the newest terminal handoff for this issue is the v4 cap-boundary
  NO-GO (655 sealed arms; branch `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df`; no PR). v4 is not reopened and no v4 case or arm is rerun here.
- Concurrent durable x0Ksvf work exists (v5 mechanism readback, v5
  amp-vs-independent, extension index, repeat exchange, v6 power, v7
  causality, v8 copy trace, v9 cap ladder, v10 specificity). Their
  predeclarations/reports were read where present. None of their matrices is
  repeated.
- The v5 mechanism readback (branch `work/x0Ksvf-v5-mechanism-20261213`)
  classified the seed-1082 regression as path exchange plus extension-gate
  attribution, using already sealed outputs. It explicitly left two limits:
  its cap observation was label geometry, not the assembler's internal
  `(molecule, coordinate)` count, and it did not measure mate-overlap
  decidability. This increment measures exactly those two internals with new
  arms.

## Question

For the single v4 dense regression (seed 1082, jackpot-dense, cap 64,
OFF 8247.986785050589 -> ON64 6449.514763576296, delta -1798.472021474293,
while 15 other dense seeds were exactly 0.00), which mechanism is responsible?

- **H_CAP**: per-placement copy counts exceed the cap, so the cap truncates
  evidence.
- **H_MATE**: mate-overlap decisions are less decidable at seed 1082 than on
  matched controls, so fragments are dropped or merged differently.
- **H_EXT**: the extension-gate admissibility choices differ while the
  canonical 31-mer content is preserved (path exchange), with no cap
  overflow.

## Freshness

Fresh dense controls are seeds 16000-16005 and the no-UMI identity control is
seed 16006. Every remote branch tip was searched:
`git grep -w -E '1600[0-6]' <all origin refs> -- 'benchmarks/expanded/*PREDECLARATION*'
'benchmarks/expanded/x0Ksvf*' 'benchmarks/expanded/pcr_jackpot*' 'x0Ksvf*'`
returned no match for any of the seven literals. The target seed 1082 is
regenerated deterministically and its read digests are checked against the
pinned v4 manifest; its outputs and run records are not reused.

## Pinned source at `a4904ed1`

- AGENTS.md (base) `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
- docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
- benchmarks/expanded/synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
- benchmarks/expanded/score.py `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- benchmarks/reference_panel.py `b8307caf141eb92eabcee92da22bac994904a8220194a91839387a555aef5c5e`
- benchmarks/raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`
- benchmarks/expanded/pcr_jackpot_umi_cap.py `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`
- benchmarks/expanded/pcr_jackpot_umi_cap_boundary.py `a67a3b961ec98c0d75b4c96278f1c840fcbdc7a05fbd1614d5eee296121373e2`
- benchmarks/expanded/pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
- benchmarks/expanded/pcr_jackpot_umi_mate_decidable.py `d1a4dc9c76cbb68280459aab5778e24cb65fa405f7591baebe1b21d3994af8b3`
- benchmarks/test_pcr_jackpot_umi_mate_decidable.py `5078178fce1245c0f9441462ced2c2199bfd715627c1372c09dfd790c64bdbcb`
- src/assembler/reads/load/seed_counts/strand/insert.rs `8c361b372e1bbd8d7ea406e3174c04688618be525999824367fb89919598b0cc`
- src/assembler/reads/load/seed_counts/strand/insert/geometry.rs `6d46404fca0aa9067674e7096fad86a29aa794af72759d840855d25aa372ec4d`
- src/assembler/reads/load/seed_counts/strand/support.rs `0ff451ae07163c1177cab38f351af95fb14d607f7e60bff18b29aead9dbebe7e`
- src/assembler/reads/load/seed_counts/strand/trace.rs `d1796ee71c82724ca4e2b98f10c7868a944047e5df428b53007c13ed132ba38f`
- src/assembler/extension_helpers/choose/molecule/admissible.rs `e824a46f6d744ab8922a9038fa32d48d9d4eb5604ddad13e91d797639d296c6d`
- src/assembler/extension_helpers/choose/molecule/admissible/cap.rs `d9a252eb711dac232212e52dc4c770520600efe43c07b8d2eb1b97865ffce733`
- src/assembler/extension_helpers/choose/molecule/admissible/trace.rs `5010b014d1e429c3751f4add615fc4945639734ed15d75f9673dfb9e07541662`

## Binaries and arms

Four release binaries are built from exactly `a4904ed1` with an empty child
environment and fixed read-only argv:

| arm | cargo feature | role |
|---|---|---|
| off | none | feature-off identity |
| on64 | `umi-multimolecule-strand-experiment` | primary cap 64 |
| on128 | `umi-copy-cap-128` | cap-invariance upper arm |
| trace | `umi-copy-trace` | cap 64 plus stderr-only traces |

Binary sha256 digests are recorded in `summary.json`; the build commands are in
`COMMANDS.txt`. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
environment, 900 s wall timeout, RLIMIT_AS 4e9, RLIMIT_CPU 2400 and no retries.

Cases and arms (24 unique arms):

- Target dense case seed 1082: arms off, on64, trace, on128.
- Six fresh dense cases seeds 16000-16005: arms off, on64, trace.
- No-UMI identity case seed 16006 (ordinary `pcr_jackpot`, 2000 pairs):
  arms off, on64.

Every dense case is exactly
`generate_case(root, "pcr_jackpot", seed, 20000, umi_mode="pcr_jackpot_umi_v1",
umi_pool="jackpot", umi_molecules=520)` with fixed 270-base inserts (the v4
primary dense shape through `pcr_jackpot_umi_cap_boundary.POOLS["jackpot-dense"]`).
The no-UMI case is `generate_case(root, "pcr_jackpot", 16006, 2000)`.

## Phases

1. Generate the eight declared cases; verify every read digest against its
   manifest. For seed 1082 only, verify the two read digests against the
   pinned v4 manifest before any arm.
2. Run the 24 declared arms with read paths only.
3. Seal every produced FASTA by sha256 (`SEAL.sha256`) before opening truth.
4. Open truth post hoc: verify the seed-1082 truth and molecule-label digests
   against the pinned v4 manifest; score with the unchanged canonical
   single-truth `score_panel`; parse the sealed stderr traces.

## Observables (fixed)

- **O1 scores**: per case and arm, the canonical score and ON minus OFF
  delta (on64, trace, and on128 on the target).
- **O2 identity**: trace output digest equals on64 on every dense case;
  no-UMI off equals on64 byte-exactly; on128 equals on64 on the target.
- **O3 copy distribution**: from the one `COPYDIST` dump per trace arm, the
  number of entries, the maximum placement copy count, the number of
  placements above cap 64, and the full copy-count histogram. This is the
  assembler's internal `(molecule, coordinate)` map, not label geometry.
- **O4 gate rejections**: from `COPYTRACE`, for solid seed records (reads
  >= 15) and extension records, counts in classes cap (maxcopies > 64),
  single (one molecule), coord (one coordinate) and multi, plus the maximum
  solid seed group copy count.
- **O5 mate decidability**: from `INSERTTRACE`, per case the number of pair
  insert estimates, decided and undecided; `u = undecided / calls`.
- **O6 exchange**: on the target, whether OFF and ON64 FASTA differ,
  whether their sorted contig sequences are equal, whether their canonical
  31-mer sets are equal, and exchange = differ AND k-mer equal AND NOT
  orientation-equal.
- **O7 contig level**: target OFF and ON64 contig lengths, truth-31-mer hits
  per contig, and each contig's minimum/maximum truth coordinate; rotation
  offset of the ON64 joined sequence in the OFF joined sequence doubled.
- **O8 controls**: the six fresh dense on64 deltas and their COPYDIST maxima.
- **O9 target regression**: target on64 delta.

## Binding rule A1-A7

- **A1 identity**: every arm exited 0 with an output; O2 trace=on64 holds on
  every dense case; no-UMI off=on64 byte-exactly.
- **A2 target regression reproduced**: O9 <= -100.
- **A3 cap not binding**: target COPYDIST maximum <= 64 AND solid-seed cap
  class = 0 AND extension cap class = 0 AND on128 output digest = on64.
- **A4 path exchange**: O6 exchange is true.
- **A5 mate-decidability class**: supported iff `u(1082) >= 0.10` AND
  `u(1082) - max(u(control seeds)) >= 0.05`.
- **A6 extension-gate class**: supported iff A4 AND solid-seed cap class = 0
  AND extension cap class = 0 AND extension (single + coord + multi) >= 1.
- **A7 fresh controls**: every fresh dense on64 delta >= -50 AND every fresh
  dense COPYDIST maximum <= 64.

Mechanism and verdict:

- If A3 fails: mechanism **CAP**. Report the exact overflowing placements,
  the cap curve and the affected contigs. Do not implement a correction in
  this experiment; propose the smallest principled one separately.
- Else if A4 holds and exactly one of A5/A6 holds: mechanism **MATE** or
  **EXT** respectively.
- Otherwise: mechanism **INCONCLUSIVE**, naming every failing condition.
- **GO** iff A1 AND A2 AND A7 AND (NOT A3 OR (A4 AND exactly one of A5/A6)).
  Otherwise **NO-GO** with every failing condition named.

## Predictions recorded before the run

- P1: A1 passes.
- P2: A2 passes (the v4/v5 regression is reproduced; no exact value pinned).
- P3: A3 passes: the internal COPYDIST maximum at seed 1082 is <= 64, so the
  cap cannot bind on any placement (v5's label proxy was 57).
- P4: A4 passes (v5 already classified path exchange).
- P5: A5 does not hold (mate-overlap undecidability is not elevated at 1082).
- P6: A6 holds (extension rejections exist with a structural class).
- P7 (descriptive): all six fresh dense on64 deltas are exactly 0.00 and all
  six COPYDIST maxima are <= 64; only non-regression and the cap bound are
  binding.
- P8: final mechanism is EXT and the verdict is GO.

## Stop rule

Stop without classification on the first A1 failure (identity or exit),
reporting the exact mismatch. Stop after the 24 declared arms and the
declared observables; no arm, seed, cap, metric or rerun may be added after
this hash. An undefined observable is recorded `n/a`; it never triggers a
rerun. No threshold, cap, default or historical v4/v5/v9/v10 decision is
changed.

## Limits

- Native-only synthetic evidence: no MiCall, physical data, integrated frozen
  panel, qualification, Psi, admission, promotion or default-enablement
  claim. The feature stays default-off and is not proposed for integration.
- One truth, one insert length, one target regression seed; no universal
  amplification threshold is claimed.
- The base retains the known extension-gate overhang-index defect (overhang
  ids are FASTQ read indices while molecule labels are per pair). This
  measures the rule as implemented at the pinned source, not an idealized
  rule; no correction is implemented here.
- A GO states the predeclared mechanism classification; it is not a release
  or enablement claim. A NO-GO is a bounded negative or inconclusive finding.
