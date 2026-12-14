# PREDECLARATION-v5: seed-gate versus extension-gate attribution of dense-jackpot cap-64 changes

Written and hashed BEFORE any declared case of this experiment is generated and
BEFORE any declared assembler arm runs. Only source reading, hash verification,
clone/branch setup, unit tests, binary builds, a deleted non-matrix smoke, and
read-only analysis of already sealed evidence ran before this hash. Cases, seeds,
arms, observables, thresholds, decision rule and stop rule may not change after
this hash.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1 synthetic
  alignment front.
- Agent: `LLXPfRzJ9aEiXpgUnzq3vr-expert` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`; the issue body places this
  Ivanka P1 work on marceline-dev and no comment directs another host).
- Repository: <https://github.com/ottojung/ivanka.git> (`git remote -v` in this
  clone). Isolated clone:
  `/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/ivanka`; no shared checkout is
  edited. Evidence root:
  `/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/evidence`.
- Base: `729ba110606f14a1deb9228e1e04b2c823fa78a9` (newest tip of the
  x0Ksvf experiment line; source identical to the v17 trace tip `e26bb679`
  and to `486f40ee`). Work branch:
  `work/x0Ksvf-gate-attribution-v5-20261214` at `c8b48215` (one Otto-signed
  source commit, see below).
- `origin/main` was fetched before this hash and is
  `63d3982f548673481e0c0af141ea4f5276d7c151`. AGENTS.md
  `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at `origin/main` in this clone.

## Operator slot and grant check

This is the native-only DEVELOPMENT lane of
`docs/bench/p1-fast-loop-priority-20261128.md`: standalone Rust binaries on
synthetic reads with OS resource limits, no OCI image, no shared benchmark
worker case and no MiCall execution. The `ivanka.p1.operator-slot.v1` grants
under `/workspace/ivanka-p1-operator-auth-20261126/parallel-grants` bind
shared-pool campaign arms to exact cases, images and evidence roots; they do
not bind this native lane. The grant directory was read only. No grant was
minted, consumed or reused, and no shared-pool slot is claimed.

## Source change in this experiment

The independent-gate seam (`e6077b08`) made the extension admissibility module
unconditional while its `COPY_CAP` and gate import are gated on
`umi-extension-coordinate-gate`; therefore `--features umi-seed-coordinate-gate`
alone did not compile. Commit `c8b48215` gates that module and call on the
extension feature and keeps the check inert otherwise. It changes no decision
when the extension gate is enabled: the fixed-tree on64 smoke FASTA is
byte-identical to the sealed on64 smoke FASTA. A seed-only regression test
covers the previously broken configuration. The feature remains default-off;
nothing is merged or enabled.

## Recovery (newest durable state read and verified, not repeated)

The board's newest visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z). Board writes have returned Skrynia HTTP 507 since
2026-12-11, so the Dec 12-14 continuation exists only in pushed branches and
sealed bundles. Read and SHA256SUMS-verified in this invocation, not repeated:

- `jHSOjYa3-x0Ksvf-jackpot-20261214` (latest terminal run; branch
  `work/x0Ksvf-jackpot-representation-20261214` @ `7ae2987d`): SHA256SUMS and
  SEAL both verify rc 0. On 64 fresh dense seeds plus 1082/1083 it found 4/64
  fresh non-zero cases and resolved the recorded B2 driver: at 1082 the OFF and
  ON64 contigs have the same canonical 31-mer set (independently re-checked
  here: 9140/9140 kmers, Jaccard 1.0), so -1798.47 is a contig-linearization
  representation effect, not truth-content loss. Seed 18059 was the one
  CONTENT case (ON 432 nt longer, truth31 slightly higher, `d_circ` -337.25).
- `mJaq4nT1cVvbz1CBeOIsKy-sell-x0Ksvf-seed1082-20261214`: the cap is
  non-binding at 1082 (max placement copies 56 < 64), caps 64/96/128/256 are
  byte-identical, and molecule-weighted support alone is inert; the strand
  admissibility rule is the causal component.
- `L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214`: same-coordinate singleton
  relaxation restores the SPLIT assembly to OFF on 6/6 while EXACT stays
  suppressed; it does not restore or worsen 1082.
- v17 per-decision trace (`work/x0Ksvf-decision-trace-20261213` @ `e26bb679`):
  at 1082 there are zero cap-class rejections; rejections are dominated by
  seed single-molecule (38302) with seed single-coordinate (49), extension
  single-molecule (1703) and extension single-coordinate (195). On the
  corrected source the 1082 delta is +1688.00 with truth 0.9478 -> 0.9949.
  Fresh dense controls showed truth losses with copy maxima mostly <= 64.
- B2 loss-versus-exchange (`work/Gm1mQp2M-x0Ksvf-b2-loss-20261214` @
  `0602ced1`, NO-GO G3/G5/G7): 12/12 fresh dense cases lost 3-51 truth 31-mers
  with the cap non-binding and ON128 == ON64; 2 catastrophic cap-64 empties on
  the deep panel were recovered by cap 128. This is the closest prior panel to
  the question below and its cases/seeds (19000-19025) are not reused.

Seed 1082 is consumed and is not rerun. This experiment does not reopen any
prior NO-GO; it measures the one factorization those runs left open: which
coordinate gate carries the dense ON64 truth loss.

## Freshness

Every seed is fresh. 881 durable `PREDECLARATION*`, `REPORT*` and
`COMMANDS.txt` files under `/workspace` (excluding this agent's own directory)
were searched for `22000`-`22021`: no match. Every remote `x0Ksvf` ref was
searched with `git grep` over `benchmarks/expanded/*PREDECL*`,
`docs/bench/*prereg*` and `benchmarks/expanded/x0Ksvf*`: no match. Declared
seeds are 22000-22021.

## Question and hypotheses

On fresh dense-jackpot cases at the exact v4/B2 regime (520 molecules, 20000
pairs), where the cap is non-binding, which component of the molecule-aware
rule carries the ON64 truth-content change: the seed-coordinate gate, the
extension-coordinate gate, both, or their interaction?

- **H-SEED**: the seed coordinate gate carries the loss.
- **H-EXT**: the extension coordinate gate carries the loss.
- **H-BOTH**: each gate alone carries at least half of the loss on the same cases.
- **H-INTERACTION**: neither gate alone carries half of the loss; both are needed.
- **H-UNREPRODUCED**: ON64 does not lose truth on this panel (power fails).

## Cases (fresh, unclaimed)

`generate_case(root, "pcr_jackpot", seed, pairs, umi_mode=PCR_JACKPOT_UMI_MODE,
umi_pool=..., umi_molecules=520)` with the active HXB2 truth generator:

- Dense jackpot: pool `jackpot`, 520 molecules, 20000 pairs, seeds
  **22000-22015** (16).
- Independent positive control: pool `independent`, 520 molecules, 520 pairs,
  seeds **22016-22017** (2).
- Clonal negative control: pool `clonal`, 520 molecules, 20000 pairs, seeds
  **22018-22019** (2).
- No-UMI identity control: ordinary `pcr_jackpot`, 2000 pairs, seeds
  **22020-22021** (2).

## Arms (compile-time features, no runtime switch)

108 declared arms, no retry:

| arm | cargo features | dense | controls |
|---|---|---|---|
| `off` | none | 16 | all 6 |
| `on64` | `umi-multimolecule-strand-experiment` | 16 | all 6 |
| `us` | `umi-seed-coordinate-gate` | 16 | - |
| `ue` | `umi-extension-coordinate-gate` | 16 | - |
| `trace` | `umi-decision-trace` (implies on64; stderr only) | 16 | - |
| `on128` | `umi-copy-cap-128` | 16 | - |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, 900 s wall, `RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400. The
assembler receives no truth, label, seed, molecule count, cap or gate
argument. Binaries are release builds with `CARGO_TARGET_DIR` outside the
repository and `CARGO_INCREMENTAL=0`:

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on64 | `f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4` |
| us | `86ee7468eaed05af18cd07671a195f22323332c9b7fb1a098929f5c8bee133b9` |
| ue | `94126e3e991d9a567abfaa300ce9ec8208985b53a50c606ec043e0c4de0f6d26` |
| trace | `e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65` |
| on128 | `81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f` |

`off`, `on64`, `trace` and `on128` are byte-identical to the sealed v17
binaries. `us` is the only binary from the fixed tree; its extension check is
inert by construction.

## Metrics

Canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (local alignment, +1/-1/-2/-1) on the
sealed manifest truth, applied post hoc after every output is sealed.

- `score(C)` = canonical linear score of contig set C.
- `d_arm = score(arm) - score(off)` on the same case (descriptive).
- `d_circ = score(on64 + on64) - score(off + off)` (origin-invariant,
  descriptive).
- `truth31(C)` = fraction of canonical truth 31-mers present in C (repo
  `canonical_kmers`).
- `L(arm) = truth31(off) - truth31(arm)` (positive = truth loss); the binding
  content metric.
- A case is **CAP-BOUND** iff the `on128` FASTA differs from the `on64` FASTA.
- A case is **truth-losing** iff `L(on64) > 0`.
- A case is **degenerate** iff `truth31(off) < 0.5`.

## Attribution rule (binding)

For a non-cap-bound, non-degenerate truth-losing case with `l = L(on64)`,
`ls = L(us)`, `le = L(ue)`:

- **SEED** iff `ls >= 0.5*l` and `le < 0.5*l`.
- **EXT** iff `le >= 0.5*l` and `ls < 0.5*l`.
- **BOTH** iff `ls >= 0.5*l` and `le >= 0.5*l`.
- **INTERACTION** iff `ls < 0.5*l` and `le < 0.5*l`.

## Binding GO rule

- **G1 integrity**: all 108 arms exit 0 with output; run records are unique
  with no retry; `SEAL.sha256` verifies; the four sealed binary hashes match
  the table; `trace` FASTA equals `on64` FASTA on all 16 dense cases; the
  no-UMI control is byte-identical between `off` and `on64` (2/2).
- **G2 metric controls**: on one sealed dense OFF contig, doubling with a
  rotation by `len/3` leaves `d_circ` exactly 0 (|value| <= 1e-6), and deleting
  1000 nt at [2000:3000] gives `d_circ <= -900`.
- **G3 power**: at least 8 of 16 dense cases are truth-losing. If not, the
  experiment is **INCONCLUSIVE** (M-UNREPRODUCED) and only descriptive results
  are reported.
- **G4 attribution**: over the non-cap-bound, non-degenerate truth-losing
  cases, at least 75% are classified SEED, EXT or BOTH, AND one of SEED or EXT
  is the primary single gate in at least 75% of those cases. Otherwise the
  result is **NO-GO** (M-MIXED, or M-INTERACTION if INTERACTION is at least
  25% of them).
- **G5 controls**: mean `d_on64` over the clonal seeds is at most -100
  (amplified evidence suppressed), and mean `d_on64` over the independent seeds
  is at least +50 (independent evidence recovered from an empty OFF).

**GO** iff G1, G2, G3, G5 and G4 hold; the mechanism is then **M-SEED** or
**M-EXT** according to the primary gate. This experiment is a mechanism
diagnostic: a GO is not an improvement, integration, enablement, qualification,
Psi, RAM or MiCall claim. The feature stays default-off.

## Stop rule

Run exactly the 108 declared arms once. No extension, no added seeds, no retry,
no threshold change after the hash. If an arm fails (non-zero exit or no
output), stop the matrix, record the exact failure, and report
NO-GO/INCOMPLETE; do not substitute a different arm. If G3 fails, stop after the
declared panel and report INCONCLUSIVE. If the board write still returns HTTP
507, preserve the predeclaration and handoff in the evidence bundle and on the
pushed branch and report the failure verbatim; board reads work.

## Integrity notes

- Base tree clean; no shared checkout edited; frozen MiCall and the frozen
  seven untouched.
- Reference-blind: truth is opened only after all outputs are sealed, for
  scoring and post hoc analysis; it never enters assembly.
- No threshold, cap, gate, default, ranking, composite or qualification policy
  is changed. The only source change is the seed-only compile fix above.
- Regenerable case reads are retired after their manifest digests are recorded
  in `case-manifests.json`.
