# Predeclaration v5: dense-jackpot cap-64 regression mechanism

Written and hashed BEFORE any v5 case is generated or any v5 assembler arm is
run. Implementation edits, unit tests, formatting and builds may run after this
hash; if they reveal an implementation bug, the bug may be fixed before the
first case run, but the hypotheses, pools, seeds, caps, metrics, controls and
GO/NO-GO rules below may not change. Any such change requires a new
predeclaration.

## Relation to the sealed experiments

- v1: `9438052e...` seeds 1008-1023, NO-GO (jackpot-not-suppressed).
- v2: `d355a95a...` seeds 1024-1039, GO for the per-placement copy rule.
- v3: `8ed0bb3f...` seeds 1040-1071, GO; core separated at {32,128,256,512}.
- v4: `a8b86889...` seeds 1072-1103, NO-GO. Named failures:
  `primary-panel-no-go` (jackpot-dense mean -112.40, 15/16 seeds exactly 0.00,
  seed 1082 -1798.47) and `width-panel-not-surviving-at-64`. The lower cap
  boundary was measured in (16,32]; depth survived 64/96/128.

No earlier matrix is rerun or rescored. Seeds used by earlier panels
(900-915, 920-935, 940-955, 960-975, 976-991, 992-1007, 1008-1023, 1024-1039,
1040-1055, 1056-1071, 1072-1103) are excluded from fresh cells. The sealed v4
harness (runner helpers, arm execution, sealing and canonical scoring) is reused
unchanged: `benchmarks/expanded/synthetic.py` `4e1b380b`,
`benchmarks/expanded/pcr_jackpot_umi_cap.py` `c259319e`,
`benchmarks/expanded/pcr_jackpot_umi_molecule.py` `c557560a`. No v4 case,
output or run record is reused as a v5 arm; three cells repeat a v4 arm
(see "Repeated cells") only to give this experiment one same-run baseline.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: XxhoSDwHpomkgvuzqcsOxs-mother
- Host: marceline-dev (verified by `hostname`)
- Repository: https://github.com/ottojung/ivanka.git
- Base: branch `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df4952137f083ee7e81e422a1f4582ceee` (the sealed v4 branch tip).
  AGENTS.md `552756a8` and docs/intents/021-alignment-ram-qualification.md
  `9205af50` verified at this base.
- New branch: `work/x0Ksvf-dense-jackpot-regression-20261212`. Nothing is
  merged to main.

## Prior observations from existing sealed artifacts (disclosed)

Read from the durable v4 evidence only; no new arm was run for these:

- Seed 1082 jackpot-dense (M=520, 20000 pairs): OFF output is one 9572 bp
  contig (score 8248.0), ON64 is one 9602 bp contig (score 6449.5), delta
  -1798.5. Union truth-31-mer recovery is 0.9900 for both arms
  (`analysis-v4.txt`).
- A block decomposition of the sealed ON64 contig against the sealed OFF
  contig (same metric defined below) gives 2 blocks, block coverage 1.000,
  content coverage 1.000: the ON64 contig is a rearrangement of essentially
  all OFF content, not a loss of content.
- v4 REPORT: seed 1082 per-molecule pair-count upper bound median 38 / max 57,
  below the cap 64. v4's cap sweep covered seeds 1072-1079 only, so seed 1082
  has no cap titration.

These observations motivate the hypotheses but are not evidence for the v5
decision; v5 re-measures everything with its own declared arms.

## Question and hypotheses

The v4 NO-GO rests on one dense-jackpot seed. Two competing explanations:

- **H1, amplification collapse (seed-sensitive).** The regression is copy-
  multiplicity suppression near the cap. Predictions: (A1) raising the cap
  above 64 recovers the score; (A2) at least one (molecule, placement) has more
  than 64 copies, so cap 64 actually binds; (A3) at least one fresh seed
  recurs with delta <= -50.
- **H2, case-specific assembly artifact.** The regression is a representation
  artifact of the assembly path for that one read set (a block rearrangement /
  rotation of the same content), not amplification and not information loss.
  Predictions: (B1) caps 64, 96, 128 and 1024 produce byte-identical outputs on
  seed 1082; (B2) the ON64 contig is a block rearrangement of the OFF contig
  with full content, the alignment fraction drops while truth 31-mer recovery
  is preserved; (B3) at most one fresh seed recurs with delta <= -50.

A1 and B1 are mutually exclusive by construction (byte-identical outputs imply
equal deltas).

## Case cells

Jackpot-dense pool = `generate_case(..., "pcr_jackpot", seed, 20000,
umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot", umi_molecules=520)`, fixed
270-base inserts (the v4 jackpot-dense spec). Fresh seeds are 1104-1115
(disjoint from every earlier panel listed above).

| cell set | seeds | arms |
|---|---|---|
| primary | 1082, 1104-1115 (13 seeds) | OFF, ON64 |
| cap titration | 1082 | ON16, ON32, ON96, ON128, ON1024 |
| order control | 1082, pairs permuted | OFF, ON64 |
| cap wiring control | 1072 | ON64, ON1024 |
| identity I1 | 1082, 1104 | BASE |
| identity I2 (no-UMI) | 1072, 1073 | BASE, OFF, ON64 |
| positive control | 1104 independent-dense (520 pairs, 520 molecules) | OFF, ON64 |

Total 45 arms: 26 primary + 5 titration + 2 order + 2 wiring + 2 I1 + 6 I2 +
2 positive.

Order control: the same 20000 read pairs as seed 1082, permuted by sorting pair
index `i` on `sha256("order-control:20261212:" + str(i))` (pairs stay together;
no read is altered). The derived case carries the same hidden truth.

Arms are compile-time builds: BASE from pristine `d3fb50a5`; OFF from the
branch tip with no feature; ONc from the branch tip with
`--features umi-copy-cap-c` for c in {16,32,96,128,1024} and
`--features umi-multimolecule-strand-experiment` for ON64. There is no runtime
cap argument. Every invocation uses an empty environment and exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm>.fasta`.

## Repeated cells

OFF and ON64 on seed 1082 and ON64 on seed 1072 already exist in v4. They are
re-run here (3 cells) so the deltas share one run, and the resulting digests are
cross-checked against the v4 sealed outputs after sealing. The v4 matrix is not
repeated.

## Sealing, scoring and fixed analysis

After every run, all FASTA outputs are hashed into SEAL.sha256. Only then is
hidden truth opened, post hoc, by the canonical single-truth `score_panel`
(`score_output`, the v4 scorer). Per case: S = 10000 * (best distinct contig
local-alignment points) / truth length; delta D_c = S_ONc - S_OFF on the same
case. Truth and labels are never assembler inputs.

Per primary seed, post seal:
- D_64, contig count and lengths, alignment fraction, union 31-mer recovery.
- Pmax: maximum per-molecule pair count from the generator's evaluation labels
  (same `copy_scale` as v4). This is an upper bound on any per-(molecule,
  placement) copy count.
- Rearrangement metric between ON64 and OFF contigs, in the orientation with
  the better result (ON64 or its reverse complement):
  map every 31-mer of the ON64 contig to its unique position in the OFF
  contig; walk mapped positions in ON64 order; keep a run while the
  OFF-minus-ON offset stays within 100 bp of the previous offset and the ON64
  position gap is <= 50; close otherwise; keep runs of >= 500 mapped k-mers.
  `block_coverage` = mapped k-mers in kept runs / all mapped k-mers;
  `block_count` = number of kept runs; `content_coverage` = |unique OFF
  31-mers ∩ unique ON64 31-mers| / |unique OFF 31-mers|.
  `rearrangement_like` = block_coverage >= 0.95 and block_count >= 2 and
  content_coverage >= 0.99.
- F = number of fresh seeds 1104-1115 with D_64 <= -50 (the existing v4
  dense-survives margin, not a new threshold).

Descriptive only: order-control digest equality and delta, cap-wiring digest
equality, positive-control delta, per-seed Pmax and its relation to D_64,
runtime and contig counts.

## GO / NO-GO rule (binding, fixed above)

Control gate C (all must hold):
- C1: I1 and I2 byte identity on every identity cell.
- C2: every arm exited rc 0.
- C3: ON64 and ON1024 are byte-identical on the cap-wiring control (seed 1072).
- C4: the v4 regression reproduces: D_64(seed 1082) <= -100.

If C fails: NO-GO, named `control-failed:<C1|C2|C3|C4>`, and no hypothesis is
claimed.

H1 is confirmed (GO-H1) iff A1 and A2 and A3:
- A1: D_96 >= -50 or D_128 >= -50 or D_1024 >= -50.
- A2: Pmax(seed 1082) > 64.
- A3: F >= 1.

H2 is confirmed (GO-H2) iff B1 and B2 and B3:
- B1: ON64, ON96, ON128 and ON1024 outputs on seed 1082 are byte-identical.
- B2: rearrangement_like(seed 1082) and (fraction_OFF - fraction_ON64) >= 0.10
  and (truth31_ON64 - truth31_OFF) >= -0.01.
- B3: F <= 1.

Final v5 is GO if exactly one of GO-H1 or GO-H2 holds; otherwise NO-GO with
each failing condition named (`mechanism-unresolved`). A1/B1 exclusivity makes
at most one GO possible. A NO-GO records the precise residual and stops; no
threshold is tuned and no arm is re-run under this predeclaration.

## Falsifiable predictions recorded before the run

- P1: B1 holds: ON64, ON96, ON128 and ON1024 are byte-identical on seed 1082
  (Pmax is far below 64 at the v4 measurement, so the cap cannot bind).
- P2: B2 holds: the ON64 contig is a block rearrangement of OFF with full
  content, while the alignment fraction drops by >= 0.10 and truth 31-mer
  recovery is preserved.
- P3: F = 0 or 1 (the rearrangement is case-specific, not a recurring tail).
- P4: the order control changes the outcome (assembly path is tie-break
  sensitive), or is byte-identical (order invariant); either outcome is
  reported descriptively and neither is binding.
- P5: the positive control independent-dense still improves under ON64.
- P6: the repeated v4 cells reproduce the v4 digests exactly.

## Explicit limits

- Native-only: no integrated frozen-MiCall panel, no qualification, promotion
  or default-enablement claim. The feature stays default-off and is not
  integrated here.
- One pool, one depth, one insert length: conclusions are about the
  jackpot-dense synthetic cell, not a biological amplification rate or a
  universal cap threshold.
- The rearrangement metric compares ON64 to OFF, so it describes a
  representation difference, not a truth-level loss; truth 31-mer recovery and
  the canonical score are reported separately.
- Exact UMI equality is assumed to be original-molecule identity, as in
  v1-v4; no new UMI-collision bound is claimed here.
- Pmax is an upper bound on placement copies; if the assembler counted copies
  differently, A2 would be conservative and the cap-dependence arms would show
  it.
- The order control permutes pairs only; it does not create new evidence.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

cargo build/test for BASE/OFF/ONc; generation and the sealed matrix via a new
bounded runner importing the sealed v4 harness (phases generate -> run -> seal
-> score); canonical Python/Rust suites; reference isolation; SHA256SUMS over
the evidence bundle; Otto-signed commit on branch
`work/x0Ksvf-dense-jackpot-regression-20261212`.
