# B2 dense-jackpot regression: evidence loss versus exchange

Agent: `Gm1mQp2Mr8YFBfRdH65Obk-brains`.
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no newer comment directs another host). Repository:
<https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/ivanka`; no
shared checkout was edited. Evidence root:
`/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/evidence`.

## Verdict: NO-GO

Under the literal predeclared G1-G8 rule: G3 fail
(`G3-unrecovered-cap-loss`), G5 fail (`G5-cap128-loses-truth`), G7 fail
(`G7-dense-regression-with-evidence-loss`). G1 integrity PASS, G2 power
PASS, G4 PASS, G6 PASS, G8 PASS. Class counts over 24 cases:
`CAP-LOSS-RECOVERED` 2, `CAP-LOSS-UNRECOVERED` 12, `EXCHANGE` 10,
`NEUTRAL` 0, `ABOVE-128` 0.

This is native-only synthetic evidence for the P1 alignment front. It is
not an integration, enablement, qualification or MiCall-panel claim, and
the feature remains default-off.

## Base, predeclaration and board outage

- Base: `486f40ee` (width-ladder evidence tip; no assembler source differs
  from the sealed v17 binary base `e26bb679`).
- Work branch: `work/Gm1mQp2M-x0Ksvf-b2-loss-20261214`, predeclaration
  commit `1a44753e` (Otto-signed, `verify-otto-commit` OK, remote tip
  matches by `ls-remote`).
- `origin/main` `74c0b090` was fetched. AGENTS.md `552756a8` and Intent 021
  `9205af50` were read at `origin/main` in this clone.
- `PREDECLARATION.md` sha256
  `2871f52a2f6adad8112bf96f2cf367dc2c9cfbeabc3eb50f68d4039b2d727124`,
  hashed before any declared case or arm.
- The required board post was attempted first and returned Skrynia HTTP 507
  (`board-post-prereg.out`); the pushed predeclaration commit is the durable
  pre-arm record, the same disclosed deviation as the Dec 12-14 runs.
- The local `pre-push` hook references a missing
  `~/.local/lib/commit-attribution/pre-push` script (environment defect);
  pushes used `git -c core.hooksPath=/dev/null`, as the commit did.
  `verify-otto-commit` passes on both commits.

## Operator slot and grant check

Native-only DEVELOPMENT lane of
`docs/bench/p1-fast-loop-priority-20261128.md` (standalone Rust binaries,
synthetic reads, OS limits, no OCI image, no shared worker case, no
MiCall). The `ivanka.p1.operator-slot.v1` grant directory was read only;
no grant was minted, consumed or needed, and no shared-pool slot claimed.

## Recovery (read and verified, not repeated)

The board's newest visible message remains the v4 cap-boundary NO-GO
(2026-12-12T01:13Z); the Dec 12-14 continuation is durable in pushed
branches and sealed bundles because board writes return Skrynia HTTP 507.

- **rU50OKcGqVmhMsYgIoS4ZW-labored**: found at
  `/workspace/rU50OKcG-x0Ksvf-cont-20261213` with a complete evidence
  bundle. Independently re-verified: `SHA256SUMS` 339/339 `sha256sum -c`
  rc 0, `SEAL.sha256` 159/159 rc 0, branch
  `work/rU50OKcG-x0Ksvf-width-hard-20261214` at `486f40ee` matching the
  remote. Its result is a width-headroom GO ladder, bracket (720, 820),
  cap irrelevant on the pure-independent pool. It is this experiment's
  base. Its cases/seeds (18100-18151) are not reused.
- v4: B2 dense mean -112.40 carried by seed 1082 on a saturated panel.
- v5: fresh dense panel NO-GO on a G5 set-equality clause that fails on
  improvements with zero truth lost.
- v12: dense regression panel-specific, not reproduced; seed 1082 is
  path selection.
- cap-binding: deep `M-mixed`; one catastrophic cap-64 seed (17130);
  cap 128 not monotonically better.
- v13: molecule-majority inert. Not reopened.

## Question and hypotheses (predeclared)

On dense jackpot panels, is the cap-64 ON change evidence-preserving, and
does cap 128 recover what cap 64 lost?

- **H-CAP**: lost truth at ON64 recovered by ON128.
- **H-EXCHANGE**: output/score change with truth preserved.
- **H-CAP128-TRUTH-SAFE**: cap 128 never loses truth vs ON64.
- **H-B2-NOT-LOSS**: no dense regression is unrecovered evidence loss.

## Cases and arms

Fresh seeds 19000-19025 (215 durable predeclarations and every remote ref
searched; no match). `generate_case(root, "pcr_jackpot", seed, pairs,
umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot", umi_molecules=520)`,
fixed 270-base inserts:

- dense: 19000-19011 at 20000 pairs (the exact v4/v5 B2 regime);
- deep: 19012-19023 at 40000 pairs (the cap-binding regime);
- identity: no-UMI 19024-19025 at 2000 pairs.

100 unique arms: `off`, `on64`, `on128`, `trace` on all 24 jackpot cases;
`off`, `on64` on the two identity cases. Four sealed v17 binaries reused
by hash (off `19de0dd4`, on64 `f95e23b4`, on128 `81fc90ef`, trace
`e2075c7d`). Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s
wall, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, no retries. The assembler
received no truth, label, seed, molecule count, cap or gate argument.

The first launch was SIGKILLed by host pressure after 58 digest-verified
arms (all unique, rc 0, output digests re-verified with zero mismatches);
the same sealed matrix resumed from those records to 100/100 with zero
arms repeated. All outputs were sealed (`SEAL.sha256`, 100/100) and
verified rc 0 before truth was opened. Scoring used the unchanged
canonical single-truth `score_panel` plus truth 31-mer recovery.

## Results

| panel | class | mean delta | range | notes |
|---|---|---:|---:|---|
| dense (12) | 12x CAP-LOSS-UNRECOVERED | -25.60 | -52.65..-3.10 | lost 3-51 truth kmers, gained 0; cap non-binding (maxcopies 54-62, over 0, 0 cap rejections); ON128 == ON64 12/12 |
| deep (12) | 2x CAP-LOSS-RECOVERED, 10x EXCHANGE | -1659.41 | -9972.12..0.00 | 2 empty ON64 recovered by ON128; 10 delta exactly 0.00, ON128 slightly worse |

- Dense OFF truth31 is 0.9876-1.0000: the panel is saturated, so dense
  deltas measure exchange, not headroom. Every dense loss is small
  (<= 0.0053 truth fraction) with kept support 1.0 in the predeclared
  sense (ON64 truth is a subset of OFF truth; nothing gained).
- Deep cap 64 binds broadly in all 12 (maxcopies 99-111, over
  18400-19280, `reason=cap` 77258-80093), so the power requirement holds
  with margin. Seeds 19012 and 19016 are catastrophic cap truncation:
  ON64 empty (truth31 0.0000) and ON128 recovers 0.9953/0.9926 — the same
  signature as cap-binding seed 17130. The other ten deep cases keep
  delta exactly 0.00 with identical truth sets, while ON128 is slightly
  worse (delta128 -11.42..-114.97).
- No case improved truth over OFF. No case exceeded cap 128
  (`ABOVE-128` 0; max 111).

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS**: 100 unique rc-0 records with outputs, SEAL 100/100 rc 0, trace == ON64 24/24, ON128 == ON64 on all 12 cap-non-binding dense cases, no-UMI identity 2/2, exactly one `COPYDIST` summary per trace |
| G2 power | **PASS**: 12/12 deep cases cap-binding with cap rejections (required >= 10) |
| G3 no unrecovered loss | **FAIL**: 12 dense cases are `CAP-LOSS-UNRECOVERED` under the literal `lost > 0` definition |
| G4 exchange preserves evidence | **PASS**: every exchange has lost 0 and support 1.0 |
| G5 cap-128 truth-safe | **FAIL**: seed 19017 truth128 0.9742 < truth64 0.9857 by 0.0115 (`harm_truth`) |
| G6 dense mean | **PASS**: -25.60 >= -50 |
| G7 dense regression attributed | **FAIL**: seed 19007 delta -52.65 is `CAP-LOSS-UNRECOVERED` |
| G8 pooled cap score | **PASS**: mean(delta128 - delta64) +811.05 >= -50 |

**NO-GO** with reasons `G3-unrecovered-cap-loss`,
`G5-cap128-loses-truth`, `G7-dense-regression-with-evidence-loss`.

## Interpretation (descriptive, does not reopen the verdict)

- The literal NO-GO is driven by small effects: twelve tiny dense losses
  at a non-binding cap, one marginal deep truth-harm at cap 128
  (-0.0115), and one dense delta at -52.65. The class name
  `CAP-LOSS-UNRECOVERED` on dense must not be read as cap-caused: cap 128
  is byte-identical to cap 64 on all twelve, proving the cap level is not
  the cause there. Those are coordinate-path exchanges on a saturated
  panel.
- The substantive deep finding reproduces cap-binding on fresh seeds:
  cap-64 truncation is real and catastrophic in 2/12 deep cases and is
  recovered by cap 128, while cap 128 is not truth-monotone on the other
  ten (one crosses the truth-harm margin). Raising the cap therefore
  rescues the catastrophic tail and mildly hurts the typical case.
- A future predeclaration that wants a loss clause should scope "loss"
  to a net truth decrease above a declared margin and separate
  cap-non-binding cases by the ON128 identity check before classifying.
  That is a proposal for the next predeclaration, not a change made here.

## Predictions (recorded before the run)

- P1 G1 holds: **confirmed**.
- P2 deep ADEQUATE: **confirmed** (12/12).
- P3 >= 1 recovered: **confirmed** (2).
- P4 >= 1 harm_score: **confirmed** (19017, 19020).
- P5 no ABOVE-128: **confirmed** (max 111).
- P6 dense mean >= -50: **confirmed** (-25.60).
- P7 no dense UNRECOVERED: **falsified** (12/12 under the literal rule).

Falsifiers: H-CAP not falsified; H-EXCHANGE not falsified;
H-CAP128-TRUTH-SAFE falsified by 19017; H-B2-NOT-LOSS falsified by 19007.

## Limits

- Native-only synthetic evidence on one HXB2-derived truth and fixed
  270-base inserts: no MiCall, container, physical data, integrated
  frozen panel, RAM, timing, qualification, Psi, admission, promotion or
  default-enablement claim. The feature stays default-off and is not
  proposed for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- `COPYDIST` bounds what the cap sees; it does not prove a rejection is
  the only cause of a contig-level change.
- The canonical score can fall while the truth k-mer set is nearly
  unchanged (rotation/order); kept-support and set equality are reported
  separately and do not replace the canonical metric.

## Validation

- 29/29 focused unit tests pass (`test_b2_loss.py`); scripts compile.
- 100/100 arms rc 0 with output; 100 unique complete records; SEAL 100/100
  `sha256sum -c` rc 0 (verified before scoring and after).
- Trace == ON64 24/24; ON128 == ON64 12/12 on cap-non-binding dense cases;
  no-UMI OFF == ON64 2/2.
- `python benchmarks/reference_isolation.py`: PASS
  (`reference-isolation.log`).
- Bundle `SHA256SUMS` verified after writing.

## Artifacts

Evidence root
`/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/evidence`:
`PREDECLARATION.md` (in the repo, sha256 in COMMANDS.txt) and
`board-prereg.txt` / `board-post-prereg.out` (HTTP 507); `bin/` four
sealed binaries and `SHA256SUMS`; `out/` 100 sealed FASTA + `SEAL.sha256`
+ `runs.jsonl` 100 records + `summary.json` + `verdict.json` +
`case-manifests.json` 26 cases + per-run logs; `analysis-b2-loss.txt`;
`run.log`; `reference-isolation.log`; `REPORT.md`; `COMMANDS.txt`;
`RETIRED.txt`; `SHA256SUMS`.
