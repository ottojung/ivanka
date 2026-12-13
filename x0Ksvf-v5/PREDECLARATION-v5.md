# Predeclaration v5: independent readback of the seed-1082 dense cap-64 regression mechanism

Written and hashed BEFORE any v5 case is regenerated and before any v5
analysis runs. This increment executes **zero new assembler arms**. It
regenerates declared cases deterministically and rescores already sealed
outputs. Cases, observables, decision rule and stop rule may not change after
this hash.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: ZKG3XGPjF2SJZYgOQekf7u-calamity
- Host: marceline-dev (verified by `hostname`; the issue places this P1 work
  there)
- Repository: https://github.com/ottojung/ivanka.git
- Isolated clone:
  `/workspace/ZKG3XGPjF2SJZYgOQekf7u-calamity-x0Ksvf-v5-20261213/ivanka`
  (no shared checkout is edited)
- Base: `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df4952137f083ee7e81e422a1f4582ceee` (the v4 tip). Work branch:
  `work/x0Ksvf-v5-mechanism-20261213`.
- `origin/main` was fetched before this hash (observed `fa6db03c`); AGENTS.md
  (`75d6965d...`), Intent 021 (`9205af50...`), `docs/qualifications.md`
  (`37622e0f...`) and `docs/benchmark-specification.md` (`7f0df0f1...`) were
  read at it. The source pins below are at `b78b17df`, where all v5/v8 work
  is stacked.

## Question

The v4 matrix was NO-GO with `primary-panel-no-go` caused only by
`jackpot-dense-regression`: 15 of 16 dense seeds were exactly 0.00 and seed
1082 was -1798.47 (OFF 8247.986785050589 -> ON64 6449.514763576296). This
predeclaration distinguishes, for that single case, three candidate classes
at the mechanism level using sealed outputs only:

- **M1 cap-count truncation**: a `(molecule, coordinate)` placement is
  rejected because its copy count exceeds the cap.
- **M2 evidence loss**: the lower score is missing truth sequence or
  read-supported evidence (a truth/panel or seeded-pool artifact).
- **M3 path exchange**: the two contigs carry the same canonical 31-mer
  content but traverse it in a different order (a metric/path artifact), and
  the extension-molecule gate's inertness is what changes the path.

The negative control is a second dense case at the same cap. Because the
retired v4 bundle no longer exists on disk, the independently verifiable
48-seed dense control panel of the later repeat-exchange experiment is used,
plus the 12 fresh dense controls of the extension-index experiment. This is
not a rerun of any v4 arm.

## Pinned source (base `b78b17df`)

- AGENTS.md `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
- docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
- benchmarks/raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`
- benchmarks/expanded/synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
- benchmarks/expanded/score.py `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- benchmarks/reference_panel.py `b8307caf141eb92eabcee92da22bac994904a8220194a91839387a555aef5c5e`
- benchmarks/expanded/pcr_jackpot_umi_cap.py `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`

The scoring code hash is re-verified unchanged at the end.

## Pinned sealed evidence sources

Each source is pinned by the sha256 of its own checksum file; every reused
file is then verified through that checksum file before use.

- **A: seed-1082 cap curve** (preserved single-case diagnostics):
  `/workspace/6pLRGyQ1OslnekTNKrfiYi-x0Ksvf-cunning-20261213/verify`,
  `SHA256SUMS` sha256
  `b9df925d86357b0af0139cf717493c88ee2e0cc99832961d35adf5623a565fc0`.
  Reused outputs `diag-1082/{off,on32,on64,on96,on128}.fasta` with sha256
  `d904e609...` (off), `ab546b63...` (on32) and `cf8754ac...` (on64, on96,
  on128); these are the recorded sealed v4 digests.
- **B: extension-index experiment**:
  `/workspace/jcDc7kAV8fgD7RCNVUkZ7M-x0Ksvf-seed-gate-20261213/evidence`,
  `SHA256SUMS` sha256
  `a78b0b8ad9fa3137155d2f68e5b84ef447859fba89c481e0d6681b452c92bf93`;
  `out-v8/SEAL.sha256` sha256
  `97e674e69afed117ceb2609c8c35fd8e07260a43b248b652917f464b6cda4450`;
  `out-v8/summary.json` sha256
  `3a5103d5bcf77082ea9912fded1b132487c5e05ce5b563ba3d12b615acc4f75d`;
  `analysis-v8.txt` sha256
  `1f33bd76c2847b975f1ae0746226de0ffa522355a895fc07430591c50dc23d81`.
- **C: repeat-exchange control**:
  `/workspace/k091G7t08bIbeRZOQEU0Tb-hinges-x0Ksvf-repeat-20261213/evidence`,
  `SHA256SUMS` sha256
  `88a47dca3a35af647a1cffc940989c1dd1ea857656a5500960110f5a479f7be5`;
  `out-v5/SEAL.sha256` sha256
  `9f3add39f160b5d2779c644ea5e74b1538ea3019b082485993ef32f4ba99cd2e`;
  `out-v5/summary.json` sha256
  `88a6c28b4624dd6ed6ef4798b08ad09fe6320c5b329a5337c23c6e244918715d`.

Provenance of the sealed binaries that produced these outputs: off
`3013ed38...`, on32 `a2c211b9...`, on64 `bcc07bd5...`, on96 `5b6ce657...`,
on128 `f1a7a41b...`, fix `b71f9729...` (as recorded in the source bundles).
No binary is executed by this increment.

## Exact case set (62 cases, one shape)

Every case is generated with exactly

```
generate_case(root, "pcr_jackpot", seed, 20000,
              umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot",
              umi_molecules=520)
```

(fixed 270-base inserts; no insert range), which is the v4 dense shape.

- **S1 (1 case)**: seed 1082. Outputs: off, on32, on64, on96, on128 (5).
- **S2 (13 cases)**: seed 1082 (control) and seeds 8192-8203 (fresh dense).
  Outputs: on the control off, on32, on64, fix (4); on each fresh seed off,
  on64, fix (36).
- **S3 (48 cases)**: seeds 1104-1151 (fresh dense). Outputs: off, on64 (96).

Total reused outputs: 141. New assembler executions: 0.

Each case is regenerated in this agent's own data root. Regenerated
`reads/R1.fastq.gz` and `reads/R2.fastq.gz` must match the sealed manifest
sha256 for that case before any output is scored; the regenerated truth and
molecule-label sha256 are checked only after all outputs are scored (they are
never assembler inputs). The sealed manifests are `case-manifests.json` in
source B and `out-v5/case-manifests.json` in source C, plus the recorded v4
seed-1082 read digests
`7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6` /
`f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8`
(which match source B's control manifest).

## Observables (fixed)

`S(X)` is the canonical single-truth `score_panel` score of FASTA X on the
case's single qualifying truth; `K(X)` its set of canonical 31-mers.

- **O1 cap curve (S1)**: rescore the five outputs and compare with the
  recorded scores (off 8247.986785050589, on32 8454.470369605617,
  on64 = on96 = on128 6449.514763576296).
- **O2 evidence content (S1)**: `kept = truth & off & on`,
  `lost = (truth & off) - on`, `gained = (truth & on) - off`,
  `off_only = off - on`, `on_only = on - off`; read support of kept and lost
  truth 31-mers; unsupported truth fraction `|truth - reads| / |truth|`.
- **O3 exchange (S1)**: differing = raw contig sequence lists differ;
  orientation-equal = sorted canonical contig sequences equal;
  k-mer-equal = `K(off) == K(on)`; exchange = differing AND k-mer-equal AND
  NOT orientation-equal.
- **O4 control attribution (S2, seed 1082)**: rescore off/on32/on64/fix and
  compare with source B's recorded scores; report `delta(on64)` and
  `delta(fix)`.
- **O5 fresh dense safety (S2, seeds 8192-8203)**: rescore off/on64/fix;
  compare every score with source B; report `mean(delta(fix))`,
  `min(delta(fix))`, and `delta(on64)` for every seed.
- **O6 repeat control (S3, 48 seeds)**: rescore off/on64; compare every score
  with source C; report all 48 deltas, the differing-output seeds and the
  exchange seeds.
- **O7 label cap proxy (S1)**: from the regenerated `molecule-labels.json`,
  the per-molecule pair count maximum. A placement's copy count cannot exceed
  the pair count of its molecule, so this upper-bounds any `(molecule,
  coordinate)` group.

## Preconditions (checked first)

- **P1 sources verify**: each of A, B, C matches its pinned checksum-file hash,
  `sha256sum -c` passes, and each reused output matches its SEAL/checksum
  entry (B: 79/79, C: 148/148, A: diag-1082 entries).
- **P2 input identity**: for every one of the 62 cases, regenerated R1/R2
  digests equal the sealed manifest digests; after scoring, truth and
  molecule-label digests also equal the sealed manifest digests.
- **P3 score reproduction**: every rescored value equals the recorded value
  in the pinned summary/analysis files within `1e-6` (absolute).
- **P4 S1 output identity**: the five S1 outputs have exactly the recorded
  digests `d904e609...`, `ab546b63...`, `cf8754ac...` (x3).

If any precondition fails, STOP: report the exact mismatch and NO-GO. No
substitution, no rerun, no rescoring under another rule.

## Mechanism classification (evaluated only after P1-P4)

- **M1 cap-count** is *supported* iff NOT (on64 = on96 = on128 byte-identical
  on S1) OR O7 maximum > 64.
- **M2 evidence-loss** is *supported* iff O2 lost > 0, or ON64 recovers fewer
  truth 31-mers than OFF, or O2 unsupported truth fraction > 0.2.
- **M3 path-exchange** is *supported* iff M1 is not supported, M2 is not
  supported, `K(off) == K(on)` on S1, and O3 exchange is true.
- **M4 extension-attribution** is *supported* iff O4 `delta(on64) <= -100`
  and O4 `delta(fix) >= -50` and the fix output digest differs from the on64
  output digest.

## GO / NO-GO rule (binding)

GO iff P1 AND P2 AND P3 AND P4 AND (not M1) AND (not M2) AND M3 AND M4 AND
every one of the 48 O6 deltas satisfies `|delta| <= 1e-9`.

Otherwise NO-GO, naming every failing condition. The rule is applied
literally; no threshold is tuned on this panel and no case is rerun under
this predeclaration.

## Predictions recorded before the run

- Q1: P1-P4 pass.
- Q2: M1 is not supported (on64/on96/on128 are one digest; the dense
  per-molecule maximum is at most 64, so the cap is not binding).
- Q3: M2 is not supported (v4/v5 evidence says lost = 0 and all truth
  31-mers are read-supported).
- Q4: M3 is supported (same k-mer set, different path).
- Q5: M4 is supported (fix removes the 1082 regression).
- Q6: all 48 O6 deltas are exactly zero.
- Q7 (descriptive, not a GO condition): O5 `mean(delta(fix)) < -50` because
  the corrected hard veto fragments dense jackpot contigs.

## Stop rule

- Stop immediately, without classification, on the first P1-P4 failure; the
  precise mismatch is reported.
- Stop after O1-O7 have been evaluated on exactly the 62 declared cases and
  the declared reused outputs. No additional arm, seed, case, metric or
  rerun may be added after this hash.
- An undefined observable is recorded `n/a`; it never triggers a rerun.
- No threshold, cap, default or v4 decision is changed.

## Limits

- Native-only synthetic readback: no MiCall, physical data, integrated frozen
  panel, qualification, promotion or default-enablement claim. The feature
  stays default-off and is not proposed for integration.
- The v4 evidence bundle was retired, so the S1 outputs are verified through
  source A's preserved checksums and the recorded sealed digests rather than
  a live v4 SEAL. Source B and C are other agents' sealed bundles; I verify
  their checksums and independently rescore their outputs but do not claim
  their work as mine.
- O7 is label geometry (an upper bound), not the assembler's internal
  `(molecule, coordinate)` count.
- One truth, one insert length, one seed per regression observation; no
  universal amplification threshold is claimed.
- A NO-GO is a bounded negative or inconclusive finding, not a failure of the
  assembler.

## Disclosed activity before this hash

Read the complete issue and the durable Dec 12-13 continuations on
marceline-dev; fetched `origin/main` and read the four required documents;
verified the preserved seed-1082 diagnostic digests; read the sealed source
bundles' summaries and predeclarations. No v5 case has been regenerated and
no v5 analysis has run; no assembler has been executed.
