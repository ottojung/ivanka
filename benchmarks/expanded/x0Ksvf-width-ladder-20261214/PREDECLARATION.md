# PREDECLARATION: pure-independent width headroom ladder and cap irrelevance

Written and hashed BEFORE any declared case is generated and before any
declared assembler arm runs. Only source reading, code edits, unit tests,
binary hash verification and a deleted non-matrix generator smoke (20
molecules, seed 999999, no assembler arm) have run. Cases, observables,
thresholds and the decision rule may not change after this hash.

## Identity

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), P1 synthetic
  alignment front.
- Agent: `rU50OKcGqVmhMsYgIoS4ZW-labored`.
- Host: `marceline-dev` (verified with `hostname`; the issue body places this
  P1 work on marceline-dev and no newer comment directs another host).
- Repository: <https://github.com/ottojung/ivanka.git> (verified with
  `git remote -v`).
- Isolated clone: `/workspace/rU50OKcG-x0Ksvf-cont-20261213/ivanka`; no shared
  checkout is edited. Evidence root:
  `/workspace/rU50OKcG-x0Ksvf-cont-20261213/evidence`.
- Base: `2f6fe5d0` (v17 tip plus the cap-binding evidence commit; the
  cap-binding commit changes no assembler source). Work branch:
  `work/rU50OKcG-x0Ksvf-width-hard-20261214`.
- `origin/main` was fetched before this hash (tip `91fd1047`).
  AGENTS.md `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f`
  and docs/intents/021-alignment-ram-qualification.md
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at `origin/main`.

## Operator slot and grant check

This is the native-only DEVELOPMENT lane of
`docs/bench/p1-fast-loop-priority-20261128.md`: standalone Rust binaries on
synthetic reads with OS resource limits, no OCI image, no shared benchmark
worker case and no MiCall execution. The `ivanka.p1.operator-slot.v1` grants
under `/workspace/ivanka-p1-operator-auth-20261126/parallel-grants` bind
shared-pool campaign arms to exact cases, images and evidence roots; they do
not bind this native lane. The grant directory was read only. No grant was
minted, consumed or reused, and no shared-pool slot is claimed.

## Reconciliation (newest durable state read, not repeated)

The board's newest visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z); the Dec 12-13 continuation is durable in pushed branches
and sealed bundles because board writes return Skrynia HTTP 507. Read, not
repeated:

- v4: B2 jackpot-dense mean -112.40 was carried by seed 1082; B5 width
  independent mean +5.95 because OFF already recovered 0.9906 of truth.
- v17: seed 1082 is a coordinate/path exchange with copy max 56, zero
  cap-class rejections, ON128 == ON64; ON64 truth recovery 0.9478 -> 0.9949.
- cap-binding (2026-12-13): cap truncation is real at one deep seed but not
  general; ON128 is not monotonically better; the single dense cap boundary is
  not supported. Its `M-mixed` NO-GO is not reopened.
- v9: at independent M=520 the ON64 mean delta was +8393.73 (8/8 positive).
- v5: at independent M=780 obtained by subsampling seeds 1096/1097 the ON64
  mean delta was +11.39 (below +50).
- v6: reported independent width headroom between 520 and 780 molecules.

Those history points use consumed seeds or a subsample. This experiment runs a
fresh five-point ladder to locate the headroom boundary and to test cap
irrelevance on the pure-independent construction.

## Freshness

Every seed is fresh. All 194 durable `PREDECLARATION*` files under
`/workspace` were searched for `\b18(1|2)[0-9][0-9]\b`: no match. Every remote
ref was searched with `git grep` over `benchmarks/expanded/*PREDECLARATION*`,
`benchmarks/expanded/x0Ksvf*`, `benchmarks/expanded/pcr_jackpot*` and
`x0Ksvf*`: no match. Declared seeds are 18100-18149 (width) and 18150-18151
(no-UMI identity).

## Question and hypotheses

On the pure-independent UMI pool, where each molecule contributes exactly one
read pair, where does the positive panel stop having headroom?

- **H-HEADROOM**: at low molecule count OFF cannot recover the truth without
  UMI grouping, while ON64 recovers it (real truth gain, not only a score
  rearrangement).
- **H-SATURATED**: at high molecule count the raw reads alone already recover
  the truth, so ON64 is score-neutral.
- **H-BOUNDARY**: OFF truth recovery is monotone non-decreasing in molecule
  count; once a point is saturated no larger point is headroom again.
- **H-CAP-IRRELEVANT**: with exactly one pair per molecule, per-placement
  copies are one; caps 64 and 128 are byte-identical and the trace shows a
  copy maximum of one with no cap-class rejection.

## Cases, arms and binaries

Five ladder points, `M` in {520, 620, 720, 820, 1040}, ten fresh seeds each
(18100-18149), generated exactly as
`generate_case(root, "pcr_jackpot", seed, M, umi_mode="pcr_jackpot_umi_v1",
umi_pool="independent", umi_molecules=M)`. The generator produces exactly M
read pairs for this pool, one per molecule. Two ordinary no-UMI
`pcr_jackpot` cases (2000 pairs, seeds 18150-18151) are identity controls.

Arms (159 unique):

- `off`, `on64`, `on128` on all 50 ladder cases (150 arms).
- `trace` on the first seed of each ladder point (5 arms).
- `off`, `on64` on the two no-UMI cases (4 arms).

Four sealed binaries are reused by exact sha256 after verification:

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on64 | `f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4` |
| on128 | `81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f` |
| trace | `e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65` |

They were built at v17 tip `e26bb679`. `git diff e26bb679 2f6fe5d0 -- src
Cargo.toml Cargo.lock` is empty, so the same source identity holds at this
base. No binary is rebuilt or edited.

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty child
environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400,
`RLIMIT_CORE` 0 and no retries. The assembler receives no truth, label, seed,
molecule count, cap or gate argument.

## Pinned source

sha256 of the exact files in this branch's working tree:

- `benchmarks/expanded/x0Ksvf-width-ladder-20261214/scripts/width_ladder.py`
  `78d74c8c0f6ad881dc6855beca8dd00083ec582550e7b40570e82a984380e0e7`
- `benchmarks/expanded/x0Ksvf-width-ladder-20261214/scripts/run_width_ladder.py`
  `dd8071374b0ff4e90a17e0ad30dd5ba4267aa85305c8fd14337c0e416d7635d9`
- `benchmarks/expanded/x0Ksvf-width-ladder-20261214/tests/test_width_ladder.py`
  `1eb8f18127a6d39cfd2d23df0759dbebcfeed001728e2fc5566ed2b4643b49d3`

Scoring uses the unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`) with Biopython 1.88
in a private Python 3.13 environment; no benchmark source changes.

## Phases, sealing and metrics

1. Generate the 52 declared cases and verify every read digest against its
   manifest before any arm. The manifest snapshot is written to
   `case-manifests.json`.
2. Run the 159 declared arms, resuming only from digest-verified records; a
   killed arm with no matching output is rerun, never a sealed one.
3. Seal every FASTA by sha256 in `SEAL.sha256` and verify it with
   `sha256sum -c` before opening truth.
4. Post hoc only: open the hidden truth, score each output with the canonical
   `score_panel`, and compute truth 31-mer recovery against the same single
   truth.
5. Apply the G1-G3 rule exactly. No arm, seed, molecule count, metric or cap
   may be added after this hash.

Per-point class, from the ten paired seeds:

- **HEADROOM**: mean ON64-minus-OFF score >= +100, mean OFF truth31 <= 0.90,
  and mean ON64 truth31 - mean OFF truth31 >= +0.10.
- **SATURATED**: |mean ON64-minus-OFF score| <= 50 and mean OFF truth31
  >= 0.95.
- **MIXED**: anything else (reported, never promoted).

## Binding rule G1-G3

- **G1 integrity**: 159 unique rc-0 records with outputs; SEAL 159/159
  `sha256sum -c` rc 0; no duplicate complete record; ON128 byte-identical to
  ON64 on all 50 ladder cases; trace FASTA byte-identical to ON64 on all 5
  traced cases; trace `COPYDIST` has exactly one line with `maxcopies=1` and
  `over=0`; no-UMI OFF byte-identical to ON64 on both identity cases.
- **G2 endpoints**: M=520 is HEADROOM and M=1040 is SATURATED.
- **G3 boundary shape**: mean OFF truth31 is monotone non-decreasing across
  the five points (tolerance 0.02), and no point after a SATURATED point is
  HEADROOM.

**GO iff G1, G2 and G3 all hold.** Otherwise **NO-GO** with every failing
condition named. The boundary bracket is reported as the last HEADROOM point
and the first SATURATED point after it; MIXED points are reported as MIXED.

## Predictions recorded before the run

- P1: G1 holds.
- P2: M=520 is HEADROOM.
- P3: M=1040 is SATURATED.
- P4: M=620 is HEADROOM or MIXED.
- P5: M=820 is SATURATED.
- P6: ON128 equals ON64 on every ladder case and every trace copy maximum is 1.
- P7: the boundary bracket lies between 620 and 820 inclusive.

## Stop rule

Stop without classification on the first G1 failure, naming the exact
mismatch. Stop after the 159 declared arms and the declared observables. An
undefined observable is recorded `n/a` and never triggers a rerun. No
threshold, cap, default or historical decision is changed.

## Limits

- Native-only synthetic evidence on one HXB2-derived truth and fixed 270-base
  inserts: no MiCall, container, physical data, integrated frozen panel, RAM,
  timing, qualification, Psi, admission, promotion or default-enablement
  claim. The feature stays default-off and is not proposed for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- This ladder measures where the positive panel saturates; it does not prove
  that a score delta is caused by any single gate rejection.
- The 520 and 1040 endpoints are fresh-seed reproductions of prior evidence,
  not reruns of any sealed case; the interior points are new measurements.
