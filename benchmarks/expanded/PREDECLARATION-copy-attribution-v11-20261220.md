# Predeclaration v11: corrected replication of seed-weighting versus extension-clamp attribution

Hashed BEFORE any declared v11 case generation or v11 assembler arm. Source
reading, clone/branch setup, hash verification, freshness searches, unit
tests, formatting and builds may run after this hash. The question, cases,
arms, feature semantics, controls, observables, decision rule and stop rule
below may not change; any change needs a new predeclaration.

This is a corrected replication of v10. The v10 predeclaration is exhausted
and its binding verdict was INVALID (named gate `V3-no-umi-identity`) because
V3 pinned the sealed digest of a DIFFERENT no-UMI case; v10 issued no
attribution. v11 changes only the control specification and the decision
rule, never the features, cases regime, arms or scoring harness.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; RAM rules are unchanged and
  this experiment makes no RAM or timing claim.
- Agent: `J0ovz9XrSWQjbEocNBmBzU-iliac`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer board comment gives
  a contrary host direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone:
  `/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-copy-attribution-v11-20261220` (local; no
  feature code is pushed from v11).

## Recovery-first

- The v9 evidence bundle at
  `/tmp/opencode/sSweVPzp-x0Ksvf-jackpot-v9-20261220/evidence` was verified
  read-only with `sha256sum -c SHA256SUMS`: 68/68 entries OK, rc 0, before
  any v11 work. Its sealed arms were NOT rerun.
- The v10 evidence bundle at
  `/workspace/lbJTUo2-x0Ksvf-jackpot-v10-20261220/evidence` was verified
  read-only with `sha256sum -c SHA256SUMS`: 306/306 entries OK, rc 0, before
  any v11 work. Its 140 sealed arms were NOT rerun.
- The v9 branch tip was independently re-verified as
  `c010b63009bfd8f89c6202e84c998f5e9f035181`. The v10 branch tip
  `work/x0Ksvf-copy-attribution-v10-20261220` is
  `d78c66054c388de32b2bcc5df90b2c61771463f6` (predeclaration `55d86a2f`,
  implementation `08d6e6cf`, report `d78c6605`).
- v10 sealed result (read from the verified bundle, not rerun): INVALID on
  V3. Descriptively, `ext` equalled `indep` in truth recovery on 18/18 dense
  seeds, `seed` alone was unsafe (< 0.9) on 7/18 and never equalled `indep`,
  `clamp` was byte-identical to `on128` on 18/18, and mixture gate M2 failed.
  These descriptive observations are not an attribution and do not bind v11.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `e2ec75953e5a95808bffde2489cd957e32deca5b`. At it, AGENTS.md is
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  `docs/intents/021-alignment-ram-qualification.md` is
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`.
- The cap features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf line.
- Base: `d78c66054c388de32b2bcc5df90b2c61771463f6`, the pushed v10 tip.
  Its AGENTS.md is
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d` and
  its Intent 021 is the same `9205af50...`. Nothing is merged or enabled.

## Question and hypotheses

The v9 candidate changed two things at once relative to cap-64 rejection:
seed support became a bounded maximum matching of independent placements,
and both UMI admissibility gates clamped over-cap placements instead of
rejecting them. This experiment crosses the two changes to attribute the
observed recovery.

- **H-seed**: the independent-placement seed-support weighting alone is the
  load-bearing change.
- **H-ext**: the extension clamp alone is the load-bearing change.

## Features and exact semantics (`default off`)

No feature code changes in v11. The feature semantics are exactly those of
v10 implementation commit `08d6e6cf` on the v11 base. All three features
imply `umi-multimolecule-strand-experiment`; none changes any gate,
threshold, registry or receipt outside the default-off experiment.

- `umi-copy-seed-independent`: seed support for a k-mer is
  `max(min(reads, COPY_CAP * I), SOLID * I)`, where `I` is the size of a
  maximum bipartite matching between its distinct molecules and distinct
  fragment coordinates and `SOLID = 15`. The extension gate keeps the
  ordinary pairing rule with raw copy counts (rejection of over-cap groups).
- `umi-copy-extension-clamp`: the extension gate compares
  `min(copies, COPY_CAP)` with `COPY_CAP`, so an over-cap `(molecule,
  coordinate)` group stays eligible evidence. Grouping and the
  two-different-molecules-at-two-different-coordinates pairing requirement
  are unchanged. The seed gate keeps ordinary raw-count cap rejection.
- `umi-copy-independent` (existing, now implies `umi-copy-clamp` and
  `umi-copy-seed-independent`): matching seed support plus clamp at both
  gates; behaviourally identical to its v9 meaning.
- `umi-copy-clamp` (existing): clamp at both gates.

The five reference binaries are built from pristine `84611ff`; the four
experimental binaries from the v10 tip. The v9 candidate binary is rebuilt
from the v10 tip as `indep`.

## Cases

Generated by `benchmarks/expanded/synthetic.py` `generate_case` with fixed
270-base inserts, HXB2-derived truth.

- **Dense primary**: 18 fresh seeds `24400`-`24417`, each
  `("pcr_jackpot", seed, 40000)`, `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520` (the same deep regime as the
  sealed v6/v7/v8/v9/v10 dense panels).
- **Mixture amplification-ladder**: fresh seed `24450`,
  `("pcr_jackpot", 24450, 12441)`, `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="mixture"`, `umi_molecules=520`. The generator's fixed ladder is
  13 molecules x 800 copies, 13 x 80, 13 x 40 and 481 independent molecules;
  `12441 = 481 + 13*(800+80+40)`. Per-placement copies reach 800, above both
  cap 64 and cap 128, while 481 independent fragments match the dense
  panel's fragment diversity.
- **No-UMI control**: fresh seed `24451`, 2000 pairs, no UMI arguments.

### Freshness

Before this hash, no `PREDECLARATION*` file under `/workspace` or
`/tmp/opencode` contains any of the 20 seeds as a word (431 predeclaration
files searched), no case directory is named with any of them, and
`origin/main` has no word-boundary occurrence (searches recorded in the
evidence bundle). Hidden truth and molecule labels are never assembler
inputs.

## Binaries

Release binaries from the verified v10 sealed bundle, reused byte-for-byte
so the feature semantics are exactly the v10 implementation
(`08d6e6cf`). They were copied only after the v10 bundle passed
`sha256sum -c SHA256SUMS` 306/306 rc 0, and their digests are pinned here
and re-checked in V0:

| arm | features | sha256 |
|---|---|---|
| `off` | none (pristine `84611ff`) | `6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854` |
| `on64` | `umi-multimolecule-strand-experiment` (pristine `84611ff`) | `ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9` |
| `on128` | `umi-copy-cap-128` (pristine `84611ff`) | `cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f` |
| `clamp` | `umi-copy-clamp` (pristine `84611ff`) | `f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086` |
| `indep` | `umi-copy-independent` | `2140d7de43334168fb6f4365e5c2710fb90961238b18e09acd71aa75f3e5ec73` |
| `seed` | `umi-copy-seed-independent` | `9ece07c4c52d107b6baedd80fff5f7a0d62788cf9cf5e6b4874dd22cc3a736ef` |
| `ext` | `umi-copy-extension-clamp` | `9691da9f0c7edfc83d1d4fc3b5fb56c34d5e92b10a949ecea8fc41e708eccccb` |
| `trace_seed` | `umi-copy-seed-independent`,`umi-decision-trace` | `25954deb348e2934bbf4afe9c6ba2ac2a644ce1bf1f7dab3572985a190e396ed` |
| `trace_ext` | `umi-copy-extension-clamp`,`umi-decision-trace` | `65c552bf403b3c6351f04a70f6de0d552f74aa09f2d3bd489f219b93c9a2effa` |

The four pristine binaries are the sealed reference digests V0 checks. The
v11 sources at the base are the exact source of the reused experimental
binaries; no v11 arm uses a binary of unknown provenance.

## Arms (140 run records, no retry)

- Dense, each of the 18 seeds: `off`, `on64`, `on128`, `clamp`, `indep`,
  `seed`, `ext` (126).
- Dense determinism repeat: `ext-r` on seed 24400 (1).
- Dense trace wiring: `trace_seed` and `trace_ext` on seed 24400 (2).
- No-UMI seed 24451: `off`, `seed`, `ext` (3).
- Mixture seed 24450: `off`, `on64`, `on128`, `clamp`, `indep`, `seed`,
  `ext`, `ext-r` determinism repeat (8).

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall
and no retries. These are native local arms inside those limits: no
benchmark worker is needed, no grant is used or minted, no global STOP is
written or read.

## Sealing and scoring

Every produced FASTA is hashed into `SEAL.sha256` and the seal is verified
before any hidden truth is opened. Truth is then opened post hoc with the
unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`). Per arm: score,
alignment fraction, contig count, longest contig,
`T = truth31_union_recovery`, output sha256, rc. From sealed trace stderr
only: `COPYDIST` summaries, `SEEDDEC`/`EXTDEC` reason counts and
`SEEDWEIGHT` records.

## Validity gate V (all must hold)

- **V0** the four pristine binary digests equal the sealed digests above.
- **V1** every one of the 140 run records has rc 0 and a stderr log.
- **V2** determinism: `ext-r` equals `ext` byte-identically on seed 24400.
- **V3** no-UMI mutual identity: `off-noumi`, `seed-noumi` and `ext-noumi`
  are pairwise byte-identical (one common sha256), each rc 0. The common
  digest is recorded as this fresh case's own digest. No cross-case constant
  is compared: a sealed digest from a different no-UMI case cannot apply to
  a fresh case.
- **V4** trace-seed wiring on 24400: FASTA equals `seed-s24400`, exactly one
  `COPYDIST`, at least one `SEEDWEIGHT`, zero `SEEDDEC` lines with
  `reason=cap`.
- **V5** trace-ext wiring on 24400: FASTA equals `ext-s24400`, exactly one
  `COPYDIST`, at least one `SEEDDEC` line with `reason=cap`.
- **V6** dense baseline informative: `T(off) >= 0.5` on every dense seed.
- **V7** exactly the 140 declared unique labels are recorded, none missing.

If V fails the verdict is **INVALID** with the named failing gates.

## Binding decision rule (fixed above)

For a dense seed `s` and arm `a`, `T(a,s)` is `truth31_union_recovery`.
- `C_s` (cap-64 catastrophe) iff `T(on64,s) < 0.5`.
- `S_s` (candidate safe) iff `T(indep,s) >= 0.9`.
- `R_a(s)` (arm safe) iff `T(a,s) >= 0.9`, for `a` in `seed`, `ext`.
- `G_a(s)` (single-change regression) iff `S_s` and not `R_a(s)`, for `a`
  in `seed`, `ext`. This is evaluated on EVERY candidate-safe dense seed,
  catastrophic or not, so a seed-only catastrophic loss on a
  non-catastrophic seed is seen.

**Necessity rule N.** With `n_seed = #{s: G_seed(s)}` and
`n_ext = #{s: G_ext(s)}`:
- `EXTENSION-CLAMP` if `n_seed > 0` and `n_ext == 0`;
- `SEED-WEIGHTING` if `n_ext > 0` and `n_seed == 0`;
- `BOTH-NECESSARY-INTERACTION` if both are positive;
- `NO-NECESSITY-SIGNAL` if both are zero.

`EXTENSION-CLAMP` means removing the extension clamp (the `seed` arm) loses
the 0.9 floor on at least one candidate-safe seed while removing the seed
weighting (the `ext` arm) never does.

**Catastrophe rule C.** On each catastrophic seed the class is `SEED` if
`R_seed and not R_ext`, `EXT` if `R_ext and not R_seed`, `BOTH` if both,
`NEITHER` if neither. C verdict: `NO-CATASTROPHE` if no catastrophe; else
`INTERACTION-OR-UNEXPLAINED` if any `NEITHER`; else `BOTH-SUFFICIENT` if all
`BOTH`; else `EXTENSION-CLAMP` if all in {`EXT`,`BOTH`}; else
`SEED-WEIGHTING` if all in {`SEED`,`BOTH`}; else `MIXED`.

**Binding verdict, first applicable:**

1. V fails: **INVALID**.
2. Some dense seed has not `S_s`: **CANDIDATE-FAILS-NO-ATTRIBUTION**.
3. N verdict is `EXTENSION-CLAMP`: **EXTENSION-CLAMP**.
4. N verdict is `SEED-WEIGHTING`: **SEED-WEIGHTING**.
5. N verdict is `BOTH-NECESSARY-INTERACTION`:
   **INTERACTION-OR-UNEXPLAINED**.
6. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is `EXTENSION-CLAMP`:
   **EXTENSION-CLAMP**.
7. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is `SEED-WEIGHTING`:
   **SEED-WEIGHTING**.
8. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is `BOTH-SUFFICIENT`:
   **BOTH-SUFFICIENT**.
9. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is `MIXED`: **MIXED**.
10. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is
    `INTERACTION-OR-UNEXPLAINED`: **INTERACTION-OR-UNEXPLAINED**.
11. N verdict is `NO-NECESSITY-SIGNAL`, C verdict is `NO-CATASTROPHE`:
    **INCONCLUSIVE-NO-CATASTROPHE**.

The rule never ignores a seed-arm regression: a seed-only catastrophic loss
on a non-catastrophic seed makes `n_seed > 0` and forces a necessity verdict
before any catastrophe class is consulted.

### Mixture gates

- **M0 baseline informative**: `off` contig count >= 1 and `T(off) >= 0.5`.
- **M1 cap 128 binds**: sha256(`on128`) != sha256(`off`).
- **M2 cap 64 harms**: `T(on64) < T(off) - 0.005`.
- **M3 not a cap raise**: sha256(`clamp`) != sha256(`on128`) and
  sha256(`indep`) != sha256(`on128`).

Mixture verdict, first applicable: **MIXTURE-INVALID-DEGENERATE-BASELINE**
(not M0), **MIXTURE-CAP128-NEUTRAL** (not M1), **MIXTURE-CAP64-NEUTRAL**
(not M2), **MIXTURE-CAP-RAISE-EQUIVALENT** (not M3), else **MIXTURE-BOTH** if
both `seed` and `ext` reach 0.9, **MIXTURE-SEED** if only `seed`,
**MIXTURE-EXT** if only `ext`, **MIXTURE-NEITHER** if neither.

The mixture is secondary and descriptive: it does not change the dense
attribution verdict. Descriptive only (not gates): per-seed digest equality
of `indep` with `on128`, `seed` and `ext`; per-arm dense means; whether
`clamp` equals `on128` when `COPYDIST maxcopies <= 128`.

## Stop rule

Exactly the 18 dense seeds, the one mixture seed and the one no-UMI seed, and
exactly the 140 declared records: no early stop, no seed shopping or
replacement, no extra seed, cap, arm or retry, no replacement of a failed
arm, no second mixture seed, no post hoc exclusion, no threshold change, no
attribution beyond the rules in this document. If V fails or no catastrophe
occurs, record the outcome and stop; the experiment is not widened to rescue
a claim.

## Predictions recorded before the run

- **P1**: V holds (V0-V7, with V3 as mutual identity).
- **P2**: at least one dense cap-64 catastrophe occurs among the 18 seeds
  (the sealed v10 rate was 1/18 and the v9 rate 2/12).
- **P3**: `n_ext == 0` and `n_seed >= 1` (H-ext), given the v10 descriptive
  data where the extension clamp alone was never unsafe and the matching
  seed weighting alone was unsafe on 7/18.
- **P4**: the mixture `off` baseline is informative (`T >= 0.5`).
- **P5**: the mixture cap 128 binds (M1 holds), because the top stratum has
  800 copies.

## Limits

Native-only synthetic evidence on HXB2-derived truth, one insert length, two
pair depths and 20 cases. Exact UMI equality is the declared molecule
identity, bounded by existing collision/error pools. Matching is a structural
independence count, not a statistical proof that a placement is a true
fragment. The mixture has one genome truth and its ladder is a generator
constant. No MiCall, container, physical data, integrated frozen panel, RAM,
timing, qualification, Psi, admission, promotion, integration or
default-enablement claim is made. The feature stays default-off. No feature
code is pushed, enabled, integrated or merged by v11.
