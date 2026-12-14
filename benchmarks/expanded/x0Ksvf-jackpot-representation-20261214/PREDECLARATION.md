# Predeclaration: is the cap-64 dense-jackpot delta a contig-linearization effect?

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`
Agent: `jHSOjYa3YlYm0Tl1npSBKO-leakage`
Host: `marceline-dev` (`hostname` verified; no comment directs this work elsewhere)
Repository: <https://github.com/ottojung/ivanka.git>
Fetched `origin/main`: `f5aed9fdffcaa33b6e71a0d79a389e53aa41fbee`.
Experiment source: `work/x0Ksvf-cap-boundary-20261211` tip
`b78b17df4952137f083ee7e81e422a1f4582ceee` (the v4 NO-GO source; the cap
features exist only on this experiment line, not on `main`).
Work branch: `work/x0Ksvf-jackpot-representation-20261214`.
This predeclaration is written and hashed at 2026-12-14T12:15Z, BEFORE any
case for seeds 18000-18063 was generated and before any arm of this
experiment ran.

## Context (recorded, not reopened)

The recorded v4 NO-GO fails B2: dense jackpot (`jackpot-dense`, 20000 pairs,
520 molecules) mean delta -112.40 over 16 seeds, with 15 deltas exactly 0.00
and seed 1082 at -1798.472021. The continuation already established at seed
1082 that the copy cap is non-binding (maximum per-(molecule, placement)
copies 56, label upper bound 57 < 64), that cap-64/96/128/256 outputs are
byte-identical (`cf8754ac...`), that molecule-weighted support alone is inert,
and that the strand admissibility rule is the causal component of the linear
score change. No threshold was tuned and the feature stays default-off.

Pre-predeclaration investigation of already-consumed sealed data only (the
`mJaq4nT1c` evidence bundle, SEAL verified): at seed 1082 the sealed OFF
digest is `d904e609...` and the sealed ON64 digest is `cf8754ac...`. Canonical
truth 31-mer union recovery is **0.947838 for both**, and the **same 503 truth
31-mers are missing from both** contigs. The canonical linear scores are
8247.986785 (OFF) and 6449.514764 (ON64), delta -1798.472021. Scoring each
contig doubled (`contig + contig`, which makes the local alignment
origin-invariant) gives 9343.382 (OFF) and 9312.410 (ON64), delta **-30.972**.
The ON contig is the OFF assembly re-linearized at a different origin plus a
30 nt junction difference. This motivates H-REP; it is not a result of this
experiment.

## Hypotheses

- **H-REP (representation).** At cap 64 on the dense-jackpot pool, every
  non-zero ON-OFF linear score delta is a contig-linearization effect: the ON
  and OFF outputs recover the same truth 31-mer content, and the
  origin-invariant score difference is small.
- **H-CONTENT (content change).** At least one non-zero ON-OFF linear delta
  reflects a real change in recovered truth content (lost or gained sequence
  under the admissibility rule), not merely a different linearization origin.

These are mutually exclusive per case; H-REP is the claim that no case is
H-CONTENT.

## Predictions

- **P1 (H-REP).** On every non-zero case, `truth31(ON) >= truth31(OFF) -
  0.001` and `d_circ >= -50`.
- **P2 (H-CONTENT).** At least one case has `truth31(ON) < truth31(OFF) -
  0.005` or `d_circ <= -100`.
- **P3 (metric control, representation).** Rotating the sealed 1082 OFF
  contig by `len/3` and by `2*len/3` leaves the doubled-contig score
  unchanged (`d_circ >= -50` for both), while the linear score is not
  invariant.
- **P4 (metric control, content).** Deleting 1000 nt at contig positions
  [2000:3000] from the sealed 1082 OFF contig lowers the doubled-contig score
  by at least 900 (`d_circ <= -900`).
- **P5 (identity).** Rebuilding from `b78b17df` reproduces the sealed
  digests: OFF at 1082 = `d904e609...`, ON64 at 1082 = `cf8754ac...`, and
  ON128 = ON64 at 1082 and 1083.
- **P6 (cap binding, descriptive).** At cap 16 (which binds on these dense
  cases because per-placement copies exceed 16) the doubled-contig delta is
  more negative than at cap 64 on the measured cases.

## Cases, seeds and arms

Dense jackpot pool exactly as v4: `generate_case(data_root, "pcr_jackpot",
seed, 20000, umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
umi_molecules=520)`. Case names `pcr_jackpot-jackpot-m520-s<seed>`.

- Fresh multi-seed panel: seeds **18000-18063** (64 seeds). These numbers
  match no text in the board issue pages 1-4 and no `REPORT.md`,
  `PREDECLARATION*.md` or `*.txt` durable evidence file under `/workspace`
  (searched 2026-12-14); the repository's v4 dense panel used 1072-1087.
- Target control: seed **1082** (consumed by v4).
- Control: seed **1083** (consumed by v4).
- Arms on all 66 cases: `off` (no feature) and `on64`
  (`umi-multimolecule-strand-experiment`, default cap 64).
- `on128` (`umi-copy-cap-128`) on 1082 and 1083.
- `on16` (`umi-copy-cap-16`) on 1082 and 18000-18007 (9 cases), descriptive
  only (P6).

Total 143 assembler arms. Every invocation is exactly `--reads1 R1
--reads2 R2 --output OUT` with an empty environment; the assembler never
receives truth, labels, seed, cap or audit arguments (cap variants are
separate builds). No timeout is expected; a declared wall bound of 900 s and
`RLIMIT_AS` 4e9 applies if enforced by the harness.

Binaries are release builds of this working tree with `CARGO_TARGET_DIR`
outside the repository and `CARGO_INCREMENTAL=0`. Their sha256 digests are
recorded before any arm runs.

## Metrics

For one case, with the single qualifying truth from the sealed manifest and
the canonical `benchmarks.raw_multitruth_alignment.score_panel` (local
alignment, +1/-1/-2/-1), exactly as the v4 runner scores:

- `score(C)` = canonical linear score of contig set C.
- `d_lin = score(ON) - score(OFF)`.
- `d_circ = score(ON + ON) - score(OFF + OFF)` (origin-invariant: a rotation
  of a contig does not change the doubled sequence's best local alignment).
- `truth31(C)` = fraction of canonical truth 31-mers present in C (repo
  `canonical_kmers`).

A case is **non-zero** when `|d_lin| > 50`.

Classification of a non-zero case:
- **REPRESENTATION** iff `truth31(ON) >= truth31(OFF) - 0.001` and
  `d_circ >= -50`.
- **CONTENT** iff `truth31(ON) < truth31(OFF) - 0.005` or
  `d_circ <= -100`.
- **AMBIGUOUS** otherwise.

## Binding GO rule

- **G1 integrity.** All 143 arms rc 0 with output; SEAL verified; identity
  P5 holds; seed 1083 `d_lin = 0`.
- **G2 metric controls.** P3 and P4 hold.
- **G3 power.** At least 2 of the 64 fresh seeds are non-zero.
- **G4 representation.** Every non-zero case (fresh seeds plus 1082) is
  classified REPRESENTATION.

**GO** iff G1-G4 hold: H-REP is accepted and H-CONTENT is rejected on this
panel. If any non-zero case is CONTENT, H-REP is rejected for that case. If
G3 fails, the experiment is **INCONCLUSIVE** (underpowered) and only the
single-seed target result is reported. If G2 fails, the metric controls are
invalid and the experiment is **INCONCLUSIVE** regardless of G3/G4.

The observed non-zero rate is reported with a 95% Wilson interval; no rate
is claimed as a population parameter from 64 seeds.

## Integrity notes

- Base tree clean at `b78b17df`; no shared checkout edited; frozen MiCall and
  the frozen seven untouched; no MiCall, container, physical, RAM, timing,
  qualification, Psi, admission or default-enablement claim.
- The feature remains default-off. No threshold, cap or rule is changed; the
  only source artifact is the experiment branch point (the pre-existing v4
  branch), no new Rust change is required for this experiment.
- All outputs are sealed by sha256 before truth is opened for scoring.
- Regenerable case reads are retired after their manifest digests are
  recorded.
