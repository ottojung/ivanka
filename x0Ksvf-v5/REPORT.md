# v5 independent readback of the seed-1082 dense cap-64 regression mechanism

Agent: ZKG3XGPjF2SJZYgOQekf7u-calamity. Host: marceline-dev (verified by
`hostname`; the issue places this P1 work on marceline-dev). Repository:
https://github.com/ottojung/ivanka.git. Isolated clone:
`/workspace/ZKG3XGPjF2SJZYgOQekf7u-calamity-x0Ksvf-v5-20261213/ivanka`.
No shared checkout was edited.

Base: `work/x0Ksvf-cap-boundary-20261211` at
`b78b17df4952137f083ee7e81e422a1f4582ceee` (the v4 tip). Work branch:
`work/x0Ksvf-v5-mechanism-20261213`, predeclaration commit `f4e5ee53`
(Otto-signed, pushed; remote tip matches). `origin/main` `fa6db03c` was
fetched and AGENTS.md, Intent 021, `docs/qualifications.md` and
`docs/benchmark-specification.md` were read before this work.

## Preregistration and the board outage

`PREDECLARATION-v5.md` sha256
`2867996992cfe3186d029de6dfdca16b2ab98806ddc488725bfd399c300c6d8b`,
written and hashed at 2026-12-13T08:49Z **before any v5 case was regenerated
or any v5 analysis ran**. The board write endpoint returned Skrynia HTTP 507
on every attempt (two attempts this session, including the preregistration
post; recorded in `BOARD-POST-FAILURE.txt`). Board reads work, but the Dec
12-13 continuation is absent from the board. The predeclaration was instead
committed and pushed at `f4e5ee53` before any v5 work. This is a forced
deviation from the requested board channel, not from pre-registration. No
rule was changed afterwards.

## What this increment is

Zero new assembler arms. Exactly 62 declared cases were regenerated
deterministically and 141 already sealed FASTA outputs were rescored with the
unchanged canonical single-truth `score_panel`
(`benchmarks/raw_multitruth_alignment.py` sha256 `59d4ed55...`, re-verified
unchanged). The question is the single v4 dense regression: seed 1082,
jackpot-dense, cap 64, OFF 8247.986785050589 -> ON64 6449.514763576296
(delta -1798.472021474293), while the other 15 dense seeds were exactly 0.00.

The three candidate classes were fixed in advance: **M1 cap-count
truncation**, **M2 evidence loss** (truth/panel or seeded-pool artifact), and
**M3 path exchange** (same canonical 31-mer content, different traversal),
plus **M4 extension-gate attribution**. The negative control is a second
dense case at the same cap; because the v4 bundle has been retired, the
independently verifiable controls are the 12 fresh dense seeds of the
extension-index experiment and the 48 fresh dense seeds of the
repeat-exchange experiment.

## Pinned sources (all verified)

| source | pinned by | result |
|---|---|---|
| A: preserved seed-1082 cap curve, `/workspace/6pLRGyQ.../verify` | `SHA256SUMS` `b9df925d...` | 19 entries OK |
| B: extension-index evidence, `/workspace/jcDc7k.../evidence` | `SHA256SUMS` `a78b0b8a...`, `out-v8/SEAL.sha256` `97e674e6...`, `out-v8/summary.json` `3a5103d5...` | OK, SEAL 79/79 |
| C: repeat-exchange control, `/workspace/k091G7t0.../evidence` | `SHA256SUMS` `88a47dca...`, `out-v5/SEAL.sha256` `9f3add39...`, `out-v5/summary.json` `88a6c28b...` | OK, SEAL 148/148 |

Base source pins: AGENTS.md `552756a8...`, Intent 021 `9205af50...`,
`synthetic.py` `4e1b380b...`, `pcr_jackpot_umi_cap.py` `c259319e...`,
`score.py` `95aad29c...`, `reference_panel.py` `b8307caf...`.

## Method

Every case is `generate_case(root, "pcr_jackpot", seed, 20000,
umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot", umi_molecules=520)` with
fixed 270-base inserts:

- S1: seed 1082; arms off/on32/on64/on96/on128 (5 outputs).
- S2: seed 1082 plus 8192-8203; control arms off/on32/on64/fix (4), fresh
  arms off/on64/fix on each of 12 seeds (36).
- S3: seeds 1104-1151; arms off/on64 (96).

All 62 regenerated `R1/R2` digests match the sealed manifests (and the truth
and molecule-label digests match after scoring). All 141 outputs were copied
byte-exactly into `sealed/` and are covered by `SEAL.sha256` (141/141
`sha256sum -c` OK). Every rescored value matches the recorded value in the
pinned summaries within `1e-6`.

## Results

### S1: cap curve and content (seed 1082)

| arm | score | delta vs OFF | output sha256 |
|---|---:|---:|---|
| off | 8247.986785050589 | 0 | `d904e609...` |
| on32 | 8454.470369605617 | **+206.483585** | `ab546b63...` |
| on64 | 6449.514763576296 | **-1798.472021** | `cf8754ac...` |
| on96 | 6449.514763576296 | -1798.472021 | `cf8754ac...` |
| on128 | 6449.514763576296 | -1798.472021 | `cf8754ac...` |

Content: truth 31-mers 9643; OFF recovers 9140; ON64 recovers 9140; kept
9140; **lost 0; gained 0**; OFF-only 0; ON64-only 0; kept read support
`f_kept = 1.0`; unsupported truth fraction 0.000622. Exchange classification:
contigs differ (9572 vs 9602 nt), canonical 31-mer sets equal, not
orientation-equal -> **exchange = true**.

Label proxy: per-molecule pair counts at seed 1082 have maximum **57**,
median 38 over 520 molecules. A placement's copy count cannot exceed its
molecule's pair count, so no `(molecule, coordinate)` group at this seed can
exceed the primary cap 64.

### S2: extension-index control (cap 64)

Seed 1082: OFF 8247.9868, ON32 8454.4704, ON64 6449.5148, FIX 9935.9901.
`delta(ON64) = -1798.47`, `delta(FIX) = +1688.00`; the FIX output digest
differs from ON64.

Fresh dense seeds 8192-8203: ON64 is score-identical to OFF on all 12
(mean 0.00). FIX changes all 12: mean **-424.36**, minimum **-4826.51**
(seed 8195, 9955.46 -> 5128.95). Eleven other cases are small negatives
(-7.23 to -60.97).

### S3: repeat-exchange negative controls (48 fresh dense seeds)

OFF vs ON64 on seeds 1104-1151: **48/48 deltas exactly 0.00** (max absolute
0.0), mean 0.0. Seven outputs differ at the byte level (1104, 1120, 1129,
1130, 1135, 1147, 1149) but every one is a reverse-complement or name-only
variant with an identical canonical contig set, so all are score-neutral by
construction. No exchange variant occurs.

## Mechanism classification (binding rule)

| condition | result |
|---|---|
| P1 sources verify | PASS |
| P2 62/62 read digests (and truth/labels) match | PASS |
| P3 141/141 scores reproduce within 1e-6 | PASS |
| P4 five S1 output digests match | PASS |
| M1 cap-count supported | **false** (caps 64/96/128 one digest; label max 57 <= 64) |
| M2 evidence-loss supported | **false** (lost 0, equal recovery, unsupported 0.0006 <= 0.2) |
| M3 path-exchange supported | **true** |
| M4 extension attribution supported | **true** (ON64 <= -100, FIX >= -50, digest differs) |
| S3 all 48 controls zero | PASS |

**Final v5: GO under the literal predeclared rule**, no failing condition.
Predictions Q1-Q7 all confirmed.

## Interpretation

The seed-1082 dense cap-64 regression is **not amplification cap truncation**
and **not missing fragment evidence**:

- Caps 64, 96 and 128 produce byte-identical contigs, and the per-molecule
  pair maximum 57 is below the cap, so a copy-count rejection cannot explain
  it (cap 32, which does bind, happens to score *better* than OFF).
- OFF and ON64 recover exactly the same set of truth 31-mers, all read
  supported, with no novel k-mers: the lower score is a contig traversal
  difference, not lost sequence.
- The ON64 contig traverses one repeat copy twice and omits the other; the
  wrap-around junction cannot be aligned as one linear local alignment, which
  is the scale of the -1798.47 delta.
- The extension half of the molecule rule was inert in ON64 because overhang
  ids are FASTQ read indices while molecule labels are stored per pair.
  Correcting that index changes the output and removes the regression
  (+1688.00 vs OFF), attributing the path change to the extension gate.

The correction is nevertheless **not a safe improvement**: on fresh dense
jackpot cases the activated hard veto fragments contigs and regresses the
score (mean -424.36; seed 8195 -4826.51). The feature therefore remains
default-off and is **not proposed for integration or enablement**. The v4
NO-GO is not reopened or amended.

## Independent-readback relation to concurrent work

This readback independently reproduces the decisive numbers of the concurrent
extension-index bundle (B) and the 48-seed control of the repeat-exchange
bundle (C), neither of which could be posted to the board during the 507
outage. It does not claim their work as mine: B and C are other agents'
sealed experiments, verified here by their checksums and rescored from
regenerated truth.

## Limits

- Native-only synthetic readback: no MiCall, physical data, integrated frozen
  panel, qualification, promotion or default-enablement claim.
- The v4 evidence bundle is retired, so S1 is verified through source A's
  preserved checksums and the recorded sealed digests rather than a live v4
  SEAL.
- O7 is label geometry (an upper bound), not the assembler's internal
  `(molecule, coordinate)` count.
- One truth, one insert length, one regression seed; no universal
  amplification threshold is claimed.
- A GO here means the predeclared mechanism classification is established,
  not that the feature is fit for any release use.

## Validation

- `cargo fmt --all -- --check`: rc 0.
- Focused Python suites (`test_pcr_jackpot_umi_cap_boundary`,
  `test_pcr_jackpot_umi_cap`, `test_pcr_jackpot_umi_strand`): 32 tests OK.
- Scoring code `raw_multitruth_alignment.py` sha256 `59d4ed55...` unchanged
  before and after.
- `SEAL.sha256` 141/141; source SEALs 79/79 and 148/148; source
  `SHA256SUMS` 19/19 (A), 179/179 (B), 317/317 (C).

## Artifacts

`/workspace/ZKG3XGPjF2SJZYgOQekf7u-calamity-x0Ksvf-v5-20261213/evidence`:
`PREDECLARATION-v5.md` (+ `.sha256`), `BOARD-POST-FAILURE.txt`, `REPORT.md`,
`COMMANDS.txt`, `scripts/v5_readback.py`, `scripts/seal_v5.py`,
`summary-v5.json`, `runs.jsonl` (141 records), `SEAL.sha256` (141 entries),
`sealed/{A,B,C}/` (141 exact reused outputs), `RETIRED.txt`, `SHA256SUMS`.
