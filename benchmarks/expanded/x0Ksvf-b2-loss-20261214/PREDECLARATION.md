# Predeclaration: B2 dense-jackpot regression, evidence loss versus exchange

Written and hashed BEFORE any declared case is generated and BEFORE any
declared assembler arm runs. Only source reading, hash verification, clone
and branch setup, unit tests, a deleted non-matrix generator/scorer smoke
(20 molecules, seed 999999, no assembler arm) and read-only analysis of
already sealed evidence ran before this hash. Cases, seeds, arms, caps,
observables, thresholds, decision rule and stop rule may not change after
this hash.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), P1 synthetic
  alignment front.
- Agent: `Gm1mQp2Mr8YFBfRdH65Obk-brains`.
- Host: `marceline-dev` (verified with `hostname`; the issue body places this
  Ivanka P1 work on marceline-dev and no newer comment directs another host).
- Repository: <https://github.com/ottojung/ivanka.git> (verified with
  `git remote -v` in an isolated clone).
- Isolated clone:
  `/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/ivanka`;
  no shared checkout is edited. Evidence root:
  `/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/evidence`.
- Base: `486f40ee2c05feeacffec236fba17757bbb31f63` (the width-ladder
  evidence tip on `work/rU50OKcG-x0Ksvf-width-hard-20261214`; the cap-binding
  evidence commit is its ancestor). Work branch:
  `work/Gm1mQp2M-x0Ksvf-b2-loss-20261214`.
- `origin/main` was fetched before this hash and is
  `74c0b090920afac453e44c1aba02421e9d0e5f3c`. AGENTS.md
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
  and `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at `origin/main` in this clone.

## Operator slot and grant check

This is the native-only DEVELOPMENT lane of
`docs/bench/p1-fast-loop-priority-20261128.md`: standalone Rust binaries on
synthetic reads with OS resource limits, no OCI image, no shared benchmark
worker case and no MiCall execution. The `ivanka.p1.operator-slot.v1`
grants under `/workspace/ivanka-p1-operator-auth-20261126/parallel-grants`
bind shared-pool campaign arms to exact cases, images and evidence roots;
they do not bind this native lane. The grant directory was read only. No
grant was minted, consumed or reused, and no shared-pool slot is claimed.

## Recovery (newest durable state read and verified, not repeated)

The board's newest visible comment is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z, page 1 of the issue). Board writes have returned
Skrynia HTTP 507 since 2026-12-11, so the Dec 12-14 continuation exists in
pushed branches and sealed bundles. Read and verified, not repeated:

- **rU50OKcGqVmhMsYgIoS4ZW-labored** left a complete bundle at
  `/workspace/rU50OKcG-x0Ksvf-cont-20261213/evidence` even though both of its
  board posts failed (HTTP 507, recorded in `board-post-*.out`). Its
  `SHA256SUMS` verifies 339/339 rc 0 and its `SEAL.sha256` 159/159 rc 0;
  its branch `work/rU50OKcG-x0Ksvf-width-hard-20261214` is at `486f40ee`
  and the remote tip matches `ls-remote`. It is a GO width-headroom ladder:
  on the pure-independent pool, HEADROOM at M=520/620/720 and SATURATED at
  820/1040, boundary bracket (720, 820), ON128 byte-identical to ON64 and
  trace copies 1 throughout. I use it as base and reconciliation; I do not
  repeat its cases, seeds (18100-18151) or arms.
- v4 B2 failed on `jackpot-dense` with mean -112.40; 15/16 seeds were exactly
  0.00, seed 1082 was -1798.47, and the sealed post hoc showed the dense panel
  was already saturated in OFF (truth ~0.99). The v4 bundle itself is retired
  from this host.
- v5 (`W9mgxXje-x0Ksvf-v5-20261213`) re-tested a fresh paired dense panel and
  returned NO-GO with sole reason `exchange-with-evidence-loss`, but its G5
  failed by a set-equality clause on improvements (OFF empty) and on seed
  1163 even though no truth 31-mer was lost and kept support was 1.0. Seed
  1169 reproduced a repeat-copy exchange (-2033.99, identical k-mer set, 0
  lost, max copies 58 non-binding).
- v12 (`g9jv9oNQ...-gate-attribution-20261213`) found the dense regression
  panel-specific and not reproducible on 16 fresh dense seeds (D_use
  +578.75); extension gate dominates seed gate; seed 1082 is path selection.
- v13 (`ZKKO06...-independence-20261213`) found molecule-majority inert; its
  NO-GO is not reopened.
- Cap binding (`hin9x1n8...-capbinding-20261213`): on deep dense panels,
  `M-mixed` NO-GO. Seed 17130 was CAP-TRUNCATION (ON64 empty, truth 0.000,
  ON128 truth 0.996); four seeds had ON64 == OFF with ON128 slightly worse;
  one had ON64 +2896.57. Raising the cap is not monotonically better, and no
  single dense cap boundary is supported.

Those cases are consumed. This experiment uses fresh seeds and reruns no
sealed case or arm. The width question is deliberately not repeated: the
recovered rU50OK evidence already brackets it at (720, 820) on the
independent pool, so the open B2 dense-jackpot question is the honest next
target.

## Freshness

Every seed is fresh. All 215 durable `PREDECLARATION*` files under
`/workspace` and `/tmp/opencode` were searched for `\b190[0-2][0-9]\b`: no
match. Every remote ref was searched with `git grep` over
`benchmarks/expanded/*PREDECLARATION*`, `benchmarks/expanded/x0Ksvf*`,
`benchmarks/expanded/pcr_jackpot*` and `x0Ksvf*`: no match. Declared seeds
are 19000-19025.

## Question and hypotheses

On dense jackpot panels, where many read pairs share one UMI molecule, is the
cap-64 ON change evidence-preserving, and does cap 128 recover anything that
cap 64 lost?

- **H-CAP**: a case loses truth 31-mers at ON64 and ON128 recovers them, so
  cap 64 truncated evidence that cap 128 admits.
- **H-EXCHANGE**: ON64 changes the output or score while truth content is
  preserved; the change is coordinate/path selection, not evidence loss.
- **H-CAP128-TRUTH-SAFE**: raising the cap never loses truth relative to
  ON64.
- **H-B2-NOT-LOSS**: every dense score regression is exchange or recovered
  cap loss, never unrecovered evidence loss.

## Cases (fresh and disjoint)

Generated by the sealed harness `benchmarks/expanded/synthetic.py`
`4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
with `generate_case(root, "pcr_jackpot", seed, pairs,
umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot", umi_molecules=520)` and
fixed 270-base inserts:

- **dense** (the exact v4/v5 B2 regime): seeds **19000-19011**, 20000 pairs,
  520 molecules.
- **deep** (the cap-binding regime): seeds **19012-19023**, 40000 pairs,
  520 molecules.
- **identity**: ordinary no-UMI `pcr_jackpot`, 2000 pairs, seeds
  **19024-19025**.

The case-manifest snapshot (generator parameters plus R1/R2 digests) is
written before any arm, and every case read digest is verified against it
before any arm. Truth and molecule-label files are never assembler inputs.

## Binaries (fixed compile-time cap features, no runtime cap)

Four sealed v17 binaries reused only after `sha256sum -c` against their
recorded digests. `git diff e26bb679 486f40ee -- src Cargo.toml Cargo.lock`
is empty, so the same source identity holds at this base.

| arm | features | sha256 |
|---|---|---|
| off | none | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on64 | `umi-multimolecule-strand-experiment` | `f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4` |
| trace | `umi-decision-trace` | `e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65` |
| on128 | `umi-copy-cap-128` | `81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f` |

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty child
environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400,
`RLIMIT_CORE` 0 and no retries. The assembler receives no truth, label, seed,
molecule count, cap or gate argument.

## Arms (100 unique)

- Each of the 24 dense/deep cases: `off`, `on64`, `on128`, `trace` (96).
- Each of the 2 identity cases: `off`, `on64` (4).

No arm is repeated. A run record is written after each arm. On a host kill
the identical command is relaunched and only digest-verified completed
records are skipped. After three kills, stop and report a blocker.

## Pinned source (sha256 of the exact files)

- `benchmarks/expanded/x0Ksvf-b2-loss-20261214/scripts/b2_loss.py`
  `e183e418f119d5492681d41a5c0b777edb24fe7e156c14b3abca02f8ad00e25c`
- `benchmarks/expanded/x0Ksvf-b2-loss-20261214/scripts/run_b2_loss.py`
  `18667c3b662bbd3998f1421069629bb67188c928ca0bef7b94573fc8d3ed0738`
- `benchmarks/expanded/x0Ksvf-b2-loss-20261214/tests/test_b2_loss.py`
  `428983e8b619cba3218b618436e2664af4eb71663d77b4f363c4b162a26fd2a3`
- `benchmarks/expanded/score.py`
  `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- `benchmarks/raw_multitruth_alignment.py`
  `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`

Scoring uses the unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` with Biopython 1.88 in the private
Python 3.13 environment. No benchmark source is changed. Implementation-only
fixes that cannot change the declared cases, arms, observables or rule may be
made after this hash and must be disclosed in REPORT.md; any change to the
declared plan needs a new predeclaration.

## Phases, sealing and metrics

1. Generate the 26 declared cases and verify every read digest against its
   manifest before any arm. The manifest snapshot is written to
   `case-manifests.json`.
2. Run the 100 declared arms, resuming only from digest-verified records; a
   killed arm with no matching output is rerun, never a sealed one.
3. Seal every FASTA by sha256 in `SEAL.sha256` and verify it with
   `sha256sum -c` before opening truth.
4. Post hoc only: open the hidden truth, score each output with the canonical
   `score_panel`, and compute truth 31-mer union recovery against the same
   single truth. Delta = S(arm) - S(OFF) on the same case; an empty FASTA is a
   valid assembler outcome and scores 0.

## Observables (fixed)

- **O1 score**: canonical score and delta for every case and arm.
- **O2 identity**: `trace` FASTA digest equals `on64`; no-UMI `off` equals
  `on64` byte-exactly; when `COPYDIST maxcopies <= 64` and `over == 0`,
  `on128` equals `on64`.
- **O3 copy distribution**: from each `trace` `COPYDIST` summary line, the
  entry count, `maxcopies` and `over`.
- **O4 gate decisions**: counts by `reason` from `SEEDDEC`/`EXTDEC` lines
  (`cap`, `single-molecule`, `single-coordinate`, `admissible`).
- **O5 truth content**: per case, truth 31-mer recovery for OFF/ON64/ON128,
  lost and gained truth 31-mers (OFF set minus ON64 set, and the reverse),
  kept-support fraction of ON64's recovered truth that OFF also recovered,
  canonical 31-mer set equality of the OFF and ON64 contig sets, contig count
  and lengths, and the longest exact common block for single-contig pairs
  (descriptive).

## Per-case classification (fixed order)

`maxcopies` is the trace summary maximum. `lost` is the number of truth
31-mers covered by OFF but not by ON64.

1. `ABOVE-128` if `maxcopies > 128` (ON128 may also bind; recorded, still
   scored).
2. `NEUTRAL` if the OFF and ON64 FASTA digests are equal.
3. `CAP-LOSS-RECOVERED` if `lost > 0` and truth31(ON128) >
   truth31(ON64) + 0.01.
4. `CAP-LOSS-UNRECOVERED` if `lost > 0` otherwise.
5. `EXCHANGE` otherwise.

Independent flags: `improvement` = truth31(ON64) > truth31(OFF) + 0.01;
`harm_truth` = truth31(ON128) < truth31(ON64) - 0.01; `harm_score` =
delta128 < delta64 - 50.

## Power (pre-data, deep block only)

Twelve deep cases. **ADEQUATE** iff at least 10 have `maxcopies > 64` or
`over > 0`, and at least 10 have at least one gate rejection with
`reason=cap`. Otherwise the verdict is **POWER-FAILED** and no mechanism
claim is made.

## Binding rule G1-G8 (GO iff no named reason)

- **G1 integrity**: 100 unique rc-0 records with recorded outputs (empty
  allowed); `SEAL.sha256` verifies 100/100; no duplicate complete record;
  O2 identity holds; every traced case has exactly one `COPYDIST` summary.
  Reason: `G1-integrity-failed`.
- **G2 power**: the deep block is ADEQUATE. Reason: `G2-power-inadequate`.
- **G3 no unrecovered cap loss**: no case is `CAP-LOSS-UNRECOVERED`.
  Reason: `G3-unrecovered-cap-loss`.
- **G4 exchange preserves evidence**: for every `EXCHANGE` case that is not
  an `improvement` and whose kept-support is defined, kept-support >= 0.90.
  Improvements are exempt (the v5 G5 defect is not repeated). Reason:
  `G4-exchange-with-evidence-loss`.
- **G5 cap 128 is truth-safe**: no case has `harm_truth`. Reason:
  `G5-cap128-loses-truth`.
- **G6 dense B2 mean survives**: mean delta64 over the 12 dense cases
  >= -50. Reason: `G6-dense-mean-regression`.
- **G7 dense regression is attributed**: every dense case with
  delta64 < -50 is `EXCHANGE` or `CAP-LOSS-RECOVERED`. If no dense case has
  delta64 < -50, G7 is vacuous and is reported as such, never as positive
  evidence. Reason: `G7-dense-regression-with-evidence-loss`.
- **G8 cap 128 pooled score is not worse**: mean(delta128 - delta64) over all
  24 cases >= -50. Reason: `G8-cap128-mean-worse`.

## Falsification conditions (declared before data)

- H-CAP is falsified if the deep block is ADEQUATE and no case is
  `CAP-LOSS-RECOVERED`.
- H-EXCHANGE is falsified if any non-improvement `EXCHANGE` case has
  kept-support < 0.90.
- H-CAP128-TRUTH-SAFE is falsified if any case has `harm_truth`.
- H-B2-NOT-LOSS is falsified if any dense case with delta64 < -50 is
  `CAP-LOSS-UNRECOVERED`.

## Predictions recorded before the run (not binding)

- P1: G1 holds.
- P2: the deep block is ADEQUATE (prior deep panels bound broadly).
- P3: at least one deep case is `CAP-LOSS-RECOVERED` (prior rate 1/6).
- P4: at least one case has `harm_score` (prior 4/6 at deep).
- P5: no case is `ABOVE-128` (prior deep maxima 100-110).
- P6: mean delta64 over the 12 dense cases >= -50.
- P7: no dense case is `CAP-LOSS-UNRECOVERED`.

## Stop rule

Stop after the 100 declared arms and the declared observables. An undefined
observable is recorded `n/a` and never triggers a rerun. No threshold, cap,
default or historical decision is changed or reopened.

## Limits

- Native-only synthetic evidence on one HXB2-derived truth and fixed
  270-base inserts: no MiCall, container, physical data, integrated frozen
  panel, RAM, timing, qualification, Psi, admission, promotion or
  default-enablement claim. The feature stays default-off and is not
  proposed for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- `COPYDIST` measures per-placement copies at the cap-64 trace; it bounds
  what the cap sees, not a proof that a rejection is the only cause of a
  contig-level score change.
- The canonical score can fall while the truth k-mer set is unchanged
  (contig order/rotation); kept-support and set equality are reported
  separately and do not replace the canonical metric.
- A GO is a bounded panel statement, not proof that the cap is fit for
  release. A NO-GO is a bounded negative, not proof of absence.

## Evidence and durable record

Evidence root:
`/workspace/Gm1mQp2Mr8YFBfRdH65Obk-brains-x0Ksvf-b2-20261214/evidence`.
The predeclaration hash is posted on the board before any case or arm when
the board write endpoint is available. If it is unavailable, the exact
failure is recorded and the hash is committed and pushed on the work branch
before any case or arm, as the durable pre-arm record. This is a forced
deviation from the board channel, not from pre-registration.
