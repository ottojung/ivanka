# Predeclaration v6: adequately powered recurrence test for the dense-jackpot ON64 path effect

Written and hashed BEFORE any v6 case is generated or any v6 assembler arm is
run. Implementation edits, unit tests, formatting and builds may run after this
hash; if they reveal an implementation bug, the bug may be fixed before the
first case run, but the hypotheses, pools, seeds, caps, metric, controls and
decision rule below may not change. Any such change requires a new
predeclaration.

## Relation to the sealed experiments

- v4: `a8b86889...`, seeds 1072-1103, NO-GO; sole dense-panel failure was
  jackpot-dense seed 1082 (OFF 8247.986785 -> ON64 6449.514764, delta
  -1798.472021) while 15/16 seeds were exactly 0.00.
- v5 (agent XxhoSDwHpomkgvuzqcsOxs-mother): predeclaration `b570fbe8...`,
  verdict GO-H2 `case-specific-rearrangement-artifact-confirmed`: on seed 1082
  caps 64/96/128/1024 are byte-identical, the ON64 contig is a 2-block
  content-preserving rearrangement of OFF, and 0/12 fresh seeds 1104-1115
  recurred.
- v5 mechanism trace (agent GB4Vr24OqO9S8oeQ0B9axK-matrena): predeclaration
  `da752c90...`, GO. On seed 1082 the seed gate rejected 705 solid k-mers:
  685 single-molecule, 20 one-coordinate, 0 cap-overflow (max copies 56);
  extension trace had 4 single-molecule records; 8 fresh seeds 1104-1111 had
  delta 0.00.
- v5 fragment signature (agent bQVa5zTAmHTTk8NhGMlTdO-delight): NO-GO,
  `65178ab2...`; error dispersion defeats read-only signatures.

No earlier matrix is rerun or rescored. Seeds used by earlier panels
(900-1115, 1400-1407) are excluded. The sealed v4 harness (runner helpers, arm
execution, sealing and canonical scoring) is reused unchanged:
`benchmarks/expanded/synthetic.py` `4e1b380b`,
`benchmarks/expanded/pcr_jackpot_umi_cap.py` `c259319e`,
`benchmarks/expanded/pcr_jackpot_umi_molecule.py` `c557560a`. No v4 or v5
case, output or run record is reused as a v6 arm; seed 1082 is regenerated and
re-run only as the same-run reproduction control.

## Prior observations motivating this experiment (disclosed)

The seed-1082 question is answered cap-independently by v5. What remains is
the recurrence rate: 0/12 (v5) plus 0/8 (mechanism trace) has a 95% upper
bound near 22%, so "one-seed artifact" is not yet established with adequate
power. This experiment measures that rate on 96 fresh seeds.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: nFYEETvhNtomfifURuBT5Q-advisable
- Host: marceline-dev (verified by `hostname`)
- Repository: https://github.com/ottojung/ivanka.git
- Base: `b78b17df4952137f083ee7e81e422a1f4582ceee`, the sealed v4 branch
  tip. AGENTS.md `552756a8` and docs/intents/021-alignment-ram-qualification.md
  `9205af50` verified at this base.
- New branch: `work/x0Ksvf-cap64-power-20261212`. Nothing is merged to main.

## Question and hypotheses

Question: is the ON64 dense-jackpot path effect (delta <= -50) a recurring
mechanism or a one-seed artifact?

- **H_rec, recurring mechanism.** The effect recurs at the order observed in
  v4 (1/16 = 6.25%). Prediction: at least 3 of 96 fresh seeds have
  D_64 <= -50.
- **H_one, one-seed artifact.** The effect is a rare one-off at rate <= 1%.
  Prediction: at most 1 of 96 fresh seeds has D_64 <= -50.

The decision rule below separates these with the power stated there. The
secondary question is whether any recurrence is cap-64-specific (ON64 differs
from ON96, i.e. the cap binds in (64,96]) or rule-level (ON64 equals ON96).

## Case cells

Jackpot-dense pool = `generate_case(data_root, "pcr_jackpot", seed, 20000,
umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot", umi_molecules=520)`, fixed
270-base inserts (the v4 jackpot-dense spec).

| cell set | seeds | arms |
|---|---|---|
| fresh recurrence panel | 1116-1211 (96) | OFF, ON64 |
| low-cap control | 1116-1131 (16 of the 96) | ON32 |
| conditional cap control | any fresh seed with ON64 digest != OFF digest | ON96 |
| reproduction control | 1082 | OFF, ON32, ON64, ON96 |

The conditional ON96 arm depends only on FASTA digests, never on truth, so it
is reference-blind. If ON64 and OFF are byte-identical, no ON96 arm is run for
that seed (the cap cannot have changed the final output); this is stated as a
limit of the cap-binding count, not a hidden filter.

Arms are compile-time builds, reusing the sealed v4 binaries after hash
verification (empty environment, reads-only argv):
- OFF `3013ed38...`, ON32 `a2c211b9...`, ON64 `bcc07bd5...`, ON96 `5b6ce657...`.
Every invocation is exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm>.fasta`. No cap, seed, audit, insert or environment argument.
At most 2 arms run concurrently; no retries; a nonzero exit or missing output
scores 0.

## Sealing, scoring and fixed analysis

After every run, all FASTA outputs are hashed into SEAL.sha256. Only then is
hidden truth opened, post hoc, by the canonical single-truth `score_panel`
(`score_output`, the v4 scorer). Per case:
S = 10000 * (best distinct contig local-alignment points) / truth length, and
D_c = S_ONc - S_OFF on the same case. Truth and labels are never assembler
inputs.

Fixed statistics:
- k = number of fresh seeds with D_64 <= -50 (the existing v4 dense-survives
  margin, not a new threshold).
- b = number of fresh seeds with ON64 digest != OFF digest and ON64 digest
  != ON96 digest (cap 64 binds and changes the output).
- For each fresh seed: D_64, D_96 (when run), D_32 (when run), OFF/ON64/ON96
  digests, contig counts and lengths.

## Decision rule (binding, fixed above)

Controls C (all must hold):
- C1: the regenerated seed-1082 case matches all four sealed v4 manifest
  digests (R1 `7e29e0cf`, R2 `f937c3ad`, truth `3c02ee03`, labels `6c0b4b5c`).
- C2: seed-1082 OFF and ON64 outputs are byte-identical to the sealed v4
  outputs (`d904e609...` and `cf8754ac...`), |D_64(1082) + 1798.472021| < 1e-3,
  and ON96(1082) is byte-identical to ON64(1082).
- C3: every arm exits rc 0 and every output is sealed before truth is opened.

If C fails: NO-GO `control-failed:<C1|C2|C3>`, no hypothesis is claimed, and
the precise finding is reported.

Primary outcome:
- `recurring-mechanism` iff k >= 3.
- `one-seed-artifact` iff k <= 1.
- `inconclusive` iff k = 2.

Secondary attribution (reported with the primary outcome):
- `cap-64-binding` iff b >= 1; if additionally any such seed has
  |D_64 - D_96| >= 50, name `cap-64-specific-recurrence`.
- otherwise `rule-level` (consistent with v5's cap-independence).

Power (exact binomial, stated before the run): if the true rate is 6.25%,
P(k >= 3) = 0.94; if it is 1%, P(k >= 3) = 0.07 and P(k <= 1) = 0.74; if it is
0.5%, P(k >= 3) = 0.02. With k <= 1 the 95% Clopper-Pearson upper bound is
4.7% (k=1) or 3.8% (k=0). No threshold is tuned after the run and no arm is
rerun under this predeclaration.

## Falsifiable predictions recorded before the run

- P1: k <= 1 (the rate is low; v5 saw 0/12).
- P2: b = 0 (cap 64 does not bind on the fresh seeds; v5 Pmax was 54-63).
- P3: controls C1-C3 hold, including the exact -1798.472021 reproduction.
- P4: the 16-seed ON32 control shows at most 1 seed with |D_32| > 100 (the
  seed-1082 +206.48 response is unusual).

## Explicit limits

- Native-only: no integrated frozen-MiCall panel, no physical data, no
  qualification, promotion or default-enablement claim. The feature stays
  default-off and is not proposed for integration.
- One pool, one depth, one insert length, one truth model: conclusions are
  about this dense synthetic cell, not a biological amplification rate or a
  universal cap threshold.
- Exact UMI equality is assumed to be original-molecule identity, as bounded
  by v1-v4; no new UMI-collision bound is claimed.
- Pmax (per-molecule pair-count upper bound from evaluation labels) is not a
  strict upper bound on assembler placement copies; the ON96 arm is the
  operational cap-binding test here.
- No ON96 is run when ON64 equals OFF, so b is a lower bound on cap binding;
  a cap that binds without changing the final output is not counted.
- The 96 fresh seeds test recurrence of the final-output effect, not the
  internal extension tie-break.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

`cargo fmt`/focused Python suites for the new runner; generation and the
sealed matrix via a new bounded v6 runner importing the sealed v4 harness
(phases generate -> run -> seal -> score); reference isolation; SHA256SUMS over
the evidence bundle; Otto-signed commit on branch
`work/x0Ksvf-cap64-power-20261212`.
