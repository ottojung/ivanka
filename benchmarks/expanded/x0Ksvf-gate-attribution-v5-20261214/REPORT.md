# v5: seed-gate versus extension-gate attribution of dense-jackpot cap-64 changes

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `LLXPfRzJ9aEiXpgUnzq3vr-expert` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/ivanka`; no shared checkout was
edited. Evidence root:
`/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/evidence`.

## Verdict

**GO-M-EXT.** All five predeclared gates pass: the extension coordinate gate
alone reproduces every dense-jackpot cap-64 truth loss (15/15 truth-losing
cases), while the seed coordinate gate alone recovers exactly the OFF truth
content on all 16 cases. This is a mechanism diagnostic, not an improvement,
integration, enablement or qualification claim; the feature stays
default-off.

## Base, predeclaration and board outage

- Base: `729ba110` (newest x0Ksvf experiment tip; source equal to the v17
  trace tip `e26bb679`). Work branch:
  `work/x0Ksvf-gate-attribution-v5-20261214`.
- Predeclaration commit `b0162546` was pushed before any declared case was
  generated or any declared arm ran; `PREDECLARATION-v5.md` sha256
  `2eb06f1187e7715481c2d56cc10d9da5962dd7cedb139e5c3e6436c1f99fd5dd`.
- The board post returned Skrynia HTTP 507
  (`board-post-prereg-v5.out`); board reads work. The pushed predeclaration is
  the durable pre-arm record, the same disclosed outage as the Dec 12-14 runs.
- `origin/main` `63d3982f` was fetched. AGENTS.md `75d6965d` and Intent 021
  `9205af50` were read at it in this clone.

## Source change (unmerged, default-off)

`c8b48215` fixes a real compile defect of the independent-gate seam:
`--features umi-seed-coordinate-gate` alone failed because the extension
admissibility module was unconditional while its `COPY_CAP` and gate import
are extension-gated. The module and call are now gated on the extension
feature and the check is inert otherwise, with a seed-only regression test.
The extension-enabled builds are behaviorally unchanged: the fixed-tree on64
smoke FASTA is byte-identical to the sealed on64 smoke FASTA on the deleted
non-matrix smoke (seed 999999, M=20, 200 pairs). All four feature
configurations pass their Rust suites (default 221+51+13+6, on64
235+51+13+6, seed-only 233+51+13+6, trace 235+51+13+6) and `cargo fmt` is
clean. Nothing is merged or enabled.

## Recovery (read and verified, not repeated)

The board's newest visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z). Board writes have returned HTTP 507 since 2026-12-11, so
the Dec 12-14 continuation is durable only in pushed branches and sealed
bundles. Verified in this invocation (SHA256SUMS/SEAL rc 0), not repeated:

- `jHSOjYa3-x0Ksvf-jackpot-20261214` (latest terminal run, branch
  `work/x0Ksvf-jackpot-representation-20261214` @ `7ae2987d`): dense-jackpot
  representation discriminator on 64 fresh seeds; the recorded B2 driver
  1082 is representation, and 18059 is the one fresh CONTENT case.
- `mJaq4nT1cVvbz1CBeOIsKy-sell-x0Ksvf-seed1082-20261214`: cap non-binding at
  1082 (max placement copies 56), caps 64/96/128/256 byte-identical,
  molecule-weighted support alone inert, strand admissibility causal.
- `L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214`: same-coordinate singleton
  relaxation restores SPLIT to OFF on 6/6 while EXACT stays suppressed.
- v17 trace (`work/x0Ksvf-decision-trace-20261213` @ `e26bb679`): zero
  cap-class rejections at 1082; rejections dominated by seed single-molecule.
- B2 loss-versus-exchange (`work/Gm1mQp2M-x0Ksvf-b2-loss-20261214` @
  `0602ced1`, NO-GO G3/G5/G7): 12/12 dense truth losses, cap non-binding,
  ON128 == ON64. Its seeds 19000-19025 are not reused.

Seed 1082 is consumed and is not rerun. Its recorded v4 value -1798.47 is
resolved as representation; on the corrected source the same seed is
+1688.00 with truth 0.9478 -> 0.9949.

## Independent read-only check of the 1082/18059 sealed contigs

No assembler arm was run. Hidden truth was regenerated deterministically from
the seeded generator and compared with the sealed contigs
(`verify-1082-18059.txt`, `scripts/verify_1082_18059.py`):

- 1082: OFF (9572 nt) and ON64 (9602 nt) recover the same truth31 0.947838
  and the same 503 missing truth 31-mers; their canonical 31-mer sets are
  identical (Jaccard 1.0). The -1798.47 linear delta is a linearization
  representation effect.
- 18059: OFF 0.946638 -> ON64 0.948088, but the contigs are rearranged:
  OFF[0:2830] is dropped and 3262 nt are appended after OFF[2830:9166]. The
  doubled-contig delta (-337.25) reflects this exchange, not a simple
  duplicate.

## Question, cases, arms and rule

Exactly as predeclared in `PREDECLARATION-v5.md`: fresh seeds only
(22000-22021; no match in 881 durable workspace files or any remote x0Ksvf
predeclaration), dense jackpot 520 molecules / 20000 pairs on 22000-22015,
independent positive control 22016-22017, clonal negative control
22018-22019, no-UMI identity 22020-22021. 108 arms: dense
off/on64/us/ue/trace/on128 and controls off/on64, empty environment,
reads-only argv, outputs sealed before truth was opened. Binding rule:
G1 integrity, G2 metric controls, G3 power (>= 8/16 truth-losing), G4
attribution (>= 75% single-gate and one gate primary in >= 75%), G5 controls;
GO iff G1-G5.

Binaries (sha256): off `19de0dd4`, on64 `f95e23b4`, us `86ee7468`,
ue `94126e3e`, trace `e2075c7d`, on128 `81fc90ef`. The off/on64/trace/on128
hashes are the sealed v17 binaries; `us` is the only binary from the fixed
tree and its extension check is inert by construction.

## Results

All 108 declared arms exited 0 with output, 108 unique records, `SEAL.sha256`
108/108 verified before truth was opened. No case was cap-bound
(`on128` == `on64` on 16/16; trace maximum placement copies 54-62 < 64).

| seed | truth31 off | truth31 on64 | truth31 us | truth31 ue | L(on64) | L(us) | L(ue) | d(on64) | d_circ | class |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 22000 | 0.998958 | 0.998541 | 0.998958 | 0.998541 | 0.000417 | 0 | 0.000417 | -12.45 | -10.37 | EXT |
| 22001 | 0.995845 | 0.992730 | 0.995845 | 0.992730 | 0.003116 | 0 | 0.003116 | -31.06 | -31.06 | EXT |
| 22002 | 0.999689 | 0.995959 | 0.999689 | 0.995959 | 0.003731 | 0 | 0.003731 | -37.19 | -37.19 | EXT |
| 22003 | 0.995933 | 0.994891 | 0.995933 | 0.994891 | 0.001043 | 0 | 0.001043 | -10.38 | -7.26 | EXT |
| 22004 | 0.994692 | 0.989489 | 0.994692 | 0.989489 | 0.005203 | 0 | 0.005203 | -51.87 | -50.84 | EXT |
| 22005 | 0.992951 | 0.992537 | 0.992951 | 0.992537 | 0.000415 | 0 | 0.000415 | -4.13 | -5.17 | EXT |
| 22006 | 0.995547 | 0.993061 | 0.995547 | 0.993061 | 0.002486 | 0 | 0.002486 | -24.78 | -23.75 | EXT |
| 22007 | 0.999061 | 0.993740 | 0.999061 | 0.993740 | 0.005321 | 0 | 0.005321 | -57.11 | -56.07 | EXT |
| 22008 | 0.995323 | 0.994907 | 0.995323 | 0.994907 | 0.000416 | 0 | 0.000416 | -4.14 | -3.11 | EXT |
| 22009 | 0.947462 | 0.995830 | 0.947462 | 0.995830 | -0.048369 | 0 | -0.048369 | +549.04 | +177.48 | NONE (gain) |
| 22010 | 0.992956 | 0.990885 | 0.992956 | 0.990885 | 0.002072 | 0 | 0.002072 | -22.71 | -19.62 | EXT |
| 22011 | 0.998229 | 0.996040 | 0.998229 | 0.996040 | 0.002188 | 0 | 0.002188 | -21.79 | -21.79 | EXT |
| 22012 | 0.997927 | 0.993676 | 0.997927 | 0.993676 | 0.004250 | 0 | 0.004250 | -42.37 | -43.41 | EXT |
| 22013 | 0.998964 | 0.995029 | 0.998964 | 0.995029 | 0.003935 | 0 | 0.003935 | -39.23 | -38.20 | EXT |
| 22014 | 0.998029 | 0.993048 | 0.998029 | 0.993048 | 0.004980 | 0 | 0.004980 | -49.65 | -50.68 | EXT |
| 22015 | 0.998025 | 0.997401 | 0.998025 | 0.997401 | 0.000624 | 0 | 0.000624 | -6.22 | -7.25 | EXT |

- `us` (seed gate only) has `L = 0` on 16/16 and is byte-identical to `off`
  on 11/16; its only non-zero score delta is seed 22009 (-1482.10), where it
  is worse and truth-neutral.
- `ue` (extension gate only) equals `on64` in truth31 and score on 16/16 and
  is byte-identical to `on64` on 15/16 (22010 differs in bytes only, same
  score and truth).
- `trace` equals `on64` byte-identically on 16/16.

Trace rejection volumes (full reason names in `out/trace-stats-v5.txt`; the
renderer in `out/analysis-v5.txt` truncated `single-molecule` at the hyphen,
disclosed, and the logs were re-parsed): the seed gate rejects about 39k-41k
placements per case and the extension gate about 1.0k-2.0k, dominated by
single-molecule, with single-coordinate classes present at both gates.
Rejection volume is not causal: the seed gate rejects 20-40x more placements
yet changes no truth content.

Controls: clonal mean `d(on64)` -155.52 (truth 0.0125 -> 0, amplified
evidence suppressed); independent mean `d(on64)` +9966.93 (OFF empty,
truth 0 -> 0.997); no-UMI identity byte-identical 2/2. Metric controls: rotation
`d_circ` exactly 0.00 with `d_lin` -3329.18; 1000 nt deletion `d_circ`
-2075.94.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS**: 108/108 rc 0 with output, unique records, SEAL 108/108, binary hashes match, trace = on64 16/16, no-UMI 2/2 |
| G2 metric controls | **PASS**: rotation `d_circ` 0.00; deletion `d_circ` -2075.94 <= -900 |
| G3 power | **PASS**: 15/16 truth-losing (>= 8) |
| G4 attribution | **PASS**: eligible 15, EXT 15 (100%), SEED 0, BOTH 0, INTERACTION 0 |
| G5 controls | **PASS**: clonal -155.52 <= -100; independent +9966.93 >= +50 |

**Literal verdict: GO-M-EXT.** The mechanism named by the predeclared rule is
the extension coordinate gate.

## Interpretation

On this fresh dense-jackpot panel the cap is non-binding (max placement copies
54-62), every ON64 change is produced by the extension coordinate gate alone,
and the seed coordinate gate is truth-neutral. The extension gate is therefore
the component that trades dense-jackpot truth recovery for amplification
specificity. This is consistent with, and now causally confirms on fresh data,
the v17 observation at 1082 (extension-dominated path exchange, zero cap-class
rejections) and the B2-loss panel's dense losses (cap non-binding,
ON128 == ON64). Combined with the SPLIT finding on the singleton branch (the
extension coordinate gate is the only single gate that suppresses
label-independent evidence), the open product question is whether the
extension gate's same-coordinate clause should be relaxed; relaxing the seed
gate would not address this dense loss.

## Limits

Native-only synthetic evidence on one HXB2-derived truth family at fixed
270-base inserts. Exact UMI equality is the declared molecule identity,
bounded by the existing collision/error pools. The trace observes gate
rejections and does not prove that a rejection is the only cause of a
contig-level change; the causal claim here rests on the single-gate arms, not
on the trace. The `us` binary is the only one from the fixed tree, and its
inert extension check is covered by unit tests and the byte-identity smoke.
No MiCall, container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is made.

## Precise next action

The next bounded question is on the extension gate only: does relaxing the
same-coordinate clause (as predeclared on `work/x0Ksvf-extension-singleton-20261214`)
stay specific at a low copy scale where amplified molecules can present
singleton placements? That branch's own next action already predeclares it.
The seed gate needs no relaxation for this dense failure.

## Artifacts

Evidence root `/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/evidence`:
`PREDECLARATION-v5.md` + `.sha256`, `board-prereg-v5.txt` and
`board-post-prereg-v5.out` (Skrynia 507), `COMMANDS.txt`, `scripts/`
(`run_v5.py`, `gen_case.py`, `analyze_v5.py`, `verify_1082_18059.py`),
`bin/` 6 binaries, `out/` 108 sealed FASTA + `SEAL.sha256` + `runs.jsonl` +
`summary.json` + `verdict.json` + `case-manifests.json` + `analysis-v5.txt` +
`trace-stats-v5.txt`, per-run logs, `verify-1082-18059.txt`, `REPORT.md`,
`SHA256SUMS`, `RETIRED.txt`.
