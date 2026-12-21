# Predeclaration v18: reject versus clamp attribution of the cap-64 empty assembly

Hashed and board-posted BEFORE any v18 case generation or v18 assembler arm.
Source reading, clone/branch setup, hash verification, freshness searches,
unit tests, formatting and builds may run after this hash. The question,
seeds, cases, arms, cap values, controls, observables, decision rule and stop
rule below may not change; any change needs a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `6Mdm95czo8YYwI9z4zNd0K-baron`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the newest board comments
  contain no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone for
  this agent and issue:
  `/tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-reject-clamp-v18-20261221`.

## Recovery-first

- The v17 evidence root exists on this host at
  `/tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221/evidence`. Its
  `out/SEAL.sha256` has 147 entries and `sha256sum -c` verifies 147/147
  before this hash; `out/runs.jsonl` has 147 unique rc 0 records and
  `out/summary.json` reports V PASS, binding 36/36, exact empty 3/36 (seeds
  25011, 25016, 25027), catastrophic 7/36, verdict `V6-EMPTY-REPLICATED`.
  Zero v17 arms are rerun. The sealed `off`, `on64`, `on128` and `trace`
  outputs of the three empty seeds are reused READ-ONLY as diagnostic
  context (never as fresh-panel arms), after their digests are checked
  against the v17 seal and their case reads against the v17 manifests. The
  only new arms on those three seeds are `clamp` (all three) and
  `traceclamp` (25011).
- The v8/v7 panels are not repeated. Their already-sealed results are
  context only and are not reinterpreted here.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `f1a28fc67e806485a1c783a85a68249c883abe69`. AGENTS.md
  `5ff01de0e75562390a06cb3a0b7966b59c7010739f62556832901b695669732c` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The cap feature is NOT on `origin/main`. Experiment base:
  `84611ffcd90fa224ad65136463558d8efefb45c3`, the same source base as the
  sealed v8 and v17 panels (the pushed tip of the v7 cap-semantics line).
  Using the same source keeps the binaries and the sealed v17 diagnostic
  outputs comparable. Nothing is merged or enabled.

## Question and hypothesis

The v17 panel produced exact empty assemblies under cap-64 rejection on
3/36 fresh dense-jackpot seeds, while cap 128 and the off baseline were
non-empty on all three. Is the empty output caused by the cap-64 REJECTION
semantics (discarding every contig whose placement exceeds the copy cap),
rather than by an empty upstream assembly graph or by the numeric cap value
alone?

The paired comparison on the SAME declared inputs is:

| arm | binary semantics |
|---|---|
| (a) `on64` | cap 64, over-cap placements are REJECTED |
| (b) `clamp` | cap 64, over-cap placements stay evidence with effective copies `min(copies, 64)` |
| (c) `on128` | cap 128, over-cap placements above 128 are rejected |
| (d) `off` | no UMI strand experiment (baseline) |

`clamp` makes the cap test true for every group at both gates, so it is the
maximally cap-permissive arm; it still keeps the grouping, the
two-different-molecules-at-two-different-coordinates pairing requirement and
all other code unchanged. If the emptiness is rejection-caused, clamp must
restore a healthy assembly on exactly the seeds where reject was empty. If
clamp still fails, the emptiness is not attributable to the cap-test
rejection (it is upstream in the graph or in the bounded evidence weight).
This is diagnostic for the default-off feature: clamp is not proposed as a
production rule and no enablement, integration or cap change is proposed.

## Source and binaries

Base source `84611ff`; the feature stays default-off. Six release binaries
built from this tree with `CARGO_TARGET_DIR` outside the repository,
`CARGO_INCREMENTAL=0`, `--release --locked`:

| arm binary | cargo features |
|---|---|
| `off` | none |
| `on64` | `umi-multimolecule-strand-experiment` |
| `clamp` | `umi-copy-clamp` (implies the strand experiment) |
| `on128` | `umi-copy-cap-128` |
| `trace` | `umi-decision-trace` |
| `traceclamp` | `umi-copy-clamp`,`umi-decision-trace` |

`on64` uses the primary cap 64; `on128` is the relief cap; `trace` implies cap
64 and records gate decisions on stderr without changing assembled output;
`traceclamp` is the same diagnostic under clamp.

**V0 expected identities.** The v17 sealed identity records the four
84611ff binaries as
`off 6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854`,
`on64 ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9`,
`on128 cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f`,
`trace bf40605f328054c25b3bb0544a77e3ad6f0d45ca6c8d6e1b0766be514ccd6d09`.
The `clamp` and `traceclamp` full digests are unknown before the build and
are recorded in `COMMANDS.txt` and `REPORT.md` after it; if `clamp` starts
with the board-recorded v9 digest prefix `f8ec3028` this is noted as a match,
never as a requirement.

Every invocation is exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz
--output OUT` with empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU`
2400, `RLIMIT_CORE` 0, 900 s wall and no retries. The assembler receives no
truth, label, seed, molecule count, cap or gate argument. These are native
local arms: no benchmark worker, grant or global STOP is used or minted.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts:

- **Fresh dense primary panel**: 48 seeds `25100 25101 ... 25147`, each
  `("pcr_jackpot", seed, 40000)` with `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520` (the same deep regime as v17).
- **Fresh no-UMI control**: `("pcr_jackpot", 25148, 2000)`, no UMI
  arguments.
- **Reused v17 diagnostic cases** (not fresh, not part of the binding
  panel): the three v17 exact-empty seeds 25011, 25016, 25027, copied
  read-only from the v17 data root after each `manifest.json` and both read
  digests are verified. Their v17 sealed outputs are reused read-only as
  described in Recovery-first.

The 49 fresh seed numbers were freshness-searched before this hash: no
`PREDECLARATION*` file under `/workspace` or `/tmp/opencode` (117 files,
word-boundary match) contains any of them; no case directory or file name
matches one as a `[-_]s?SEED[-_.]` token (find over both roots); `origin/main`
has no `"seed": SEED` field; and no board message contains one. Incidental
digit substrings inside unrelated content hashes are not case names or seed
fields. Case manifests are snapshotted and every read digest is verified
before any arm. Hidden truth and molecule labels are never assembler inputs.

## Arms (249 run records, no retry)

- 48 fresh dense seeds x {`off`, `on64`, `clamp`, `on128`, `trace`} = 240.
- Determinism repeats on 25100: `on64-r` and `clamp-r` (same binaries and
  case, launched again after the first runs) = 2.
- Fresh no-UMI 25148: `off-noumi`, `on64-noumi`, `clamp-noumi` = 3.
- Reused v17 diagnostic cases: `clamp-d` on 25011, 25016, 25027 and
  `traceclamp-d` on 25011 = 4.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed records
are skipped when the identical command is relaunched; after three kills the
experiment stops as blocked.

## Sealing and scoring

After all 249 runs every produced FASTA (including empty files) is hashed
into `SEAL.sha256`, and the seal is verified before any hidden truth is
opened. Truth is then opened post hoc with the unchanged canonical
single-truth `score_output` (`benchmarks/expanded/pcr_jackpot_umi_molecule.py`:
`score_panel` from `benchmarks/raw_multitruth_alignment.py` plus union truth
31-mer recovery). Per arm: score `S`, alignment fraction, contig count,
longest contig, `T = truth31_union_recovery`, output sha256, rc.

From sealed trace stderr only, per fresh seed: the `COPYDIST
entries/cap/maxcopies/over` summary (exactly one), counts of `SEEDDEC` /
`EXTDEC` rejection lines by `reason` (`cap`, `single-molecule`,
`single-coordinate`), and the maximum `maxcopies` over `EXTDEC` lines. For
`traceclamp-d` on 25011: the same summary and reason counts.

## Per-seed observables (fixed)

For each fresh dense seed `s`:

- **I_s baseline informative**: `off` contig count >= 1 and `T(off) >= 0.5`.
- **B_s cap 64 binds**: `COPYDIST maxcopies > 64` OR `COPYDIST over > 0` OR
  at least one rejection line with `reason=cap` OR
  `digest(on128) != digest(on64)`.
- **E_s primary event (exact empty)**: `on64` contig count == 0.
- **C_s secondary event (catastrophic)**: `T(on64) < 0.5` (E_s implies C_s).
- **H_s clamp restores**: `clamp` contig count >= 1 AND `T(clamp) >= 0.5`.
- **N_s clamp non-empty but not restored**: `clamp` contig count >= 1 AND
  `T(clamp) < 0.5`.
- **Q_s clamp still empty**: `clamp` contig count == 0.
- **G_s new clamp catastrophe** (evaluated only when not E_s):
  `T(on64) >= 0.5` AND `T(clamp) < 0.5`.
- **dT_s** = `T(clamp) - T(on64)`.

Explicit tie rule requested for this experiment: a seed where clamp and
reject differ in CONTIG COUNT but not in T (notably an E_s seed with a
non-empty clamp FASTA whose `T(clamp)` is still 0) is classified `N_s`, NOT
`H_s`. Recovery requires both a non-empty FASTA and `T >= 0.5`; a non-empty
garbage contig never counts as restoration. A non-E seed where contig counts
differ but T is identical is not a regression by T and is reported
descriptively.

Let `n = 48`, `e = sum(E_s)`, `h = sum(E_s and H_s)`,
`q = sum(E_s and Q_s)`, `nn = sum(E_s and N_s)` (so `h + q + nn = e`),
`g = sum(not E_s and G_s)`, and `mean_dT = mean(dT_s over not E_s)`.

## Validity gate V (all must hold)

- **V0** the four 84611ff binaries match the expected identities above.
- **V1** every one of the 249 run records has rc 0 and a stderr log.
- **V2** determinism: `on64-r == on64` and `clamp-r == clamp` byte-identical
  on 25100.
- **V3** no-UMI identity: `off-noumi`, `on64-noumi` and `clamp-noumi` are
  byte-identical.
- **V4** trace wiring: `trace` FASTA equals `on64` FASTA on every fresh
  seed; `traceclamp-d` FASTA equals `clamp-d` FASTA on 25011.
- **V5** exactly one `COPYDIST` summary in each of the 48 fresh `trace`
  logs; `traceclamp-d` has no `SEEDDEC`/`EXTDEC` line with `reason=cap` and
  `entries>=1`.
- **V6** baseline informative `I_s` on every fresh dense seed.
- **V7** every fresh case read digest matches its manifest, and the three
  reused v17 case read digests match the v17 manifests.
- **V8** diagnostic recovery: the reused v17 FASTA digests match the v17
  `SEAL.sha256`, and the v17 summary records `on64` contig count 0,
  `T(on64) = 0`, `T(off) >= 0.5` and `on128` contig count >= 1 on each of
  25011, 25016, 25027.

If V fails, the verdict is **INVALID** with the named failing gate and no
attribution is made.

## Binding decision rule (fixed above)

Apply the first matching rule:

1. If V fails: **INVALID**.
2. Else if fewer than 40 of 48 seeds have `B_s`: **INCONCLUSIVE-REGIME**;
   no attribution.
3. Else if `e = 0`: **INCONCLUSIVE-NO-EMPTY**; the empty event did not
   occur on the fresh panel, so the reject-versus-clamp question is not
   answered here (Wilson upper bound reported).
4. Else if `h = e` AND `g = 0` AND `mean_dT >= -0.005`:
   **REJECTION-CAUSES-EMPTY**; the predeclared attribution holds: clamp
   restores every seed where reject was empty, without any new catastrophe
   and without a mean T regression beyond 0.005.
5. Else if `h = e`: **REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR**;
   clamp restored every empty seed but regressed elsewhere (`g > 0` or
   `mean_dT < -0.005`), so the empty is rejection-caused but clamp is not an
   acceptable replacement.
6. Else if `h > 0`: **PARTIAL-REJECTION-CONTRIBUTES**; clamp restores only
   `h` of `e` empty seeds, so rejection contributes but is not the whole
   cause.
7. Else (`h = 0`): **EMPTINESS-NOT-ATTRIBUTABLE-TO-REJECTION**; clamp, which
   makes every group pass the cap test, never produces a healthy
   non-empty assembly on any empty seed, so the emptiness is not caused by
   the cap-test rejection; it is upstream of the copy-cap enforcement or in
   the bounded evidence weight.

The reused v17 diagnostic arms are reported descriptively (does clamp restore
T >= 0.5 on the three known-empty seeds?) and do NOT change the fresh-panel
verdict.

## Predictions recorded before the run

- **P1**: V holds (V0-V8).
- **P2**: `B_s` on at least 40 of 48 seeds (cap 64 binds in this regime).
- **P3**: `e >= 1` (the empty event recurs).
- **P4**: `h = e` and `g = 0`, verdict REJECTION-CAUSES-EMPTY (hypothesis).
- **P5**: on the three reused v17 empty seeds, clamp restores `T >= 0.5`
  (descriptive).
- **P6**: clamp is inert without UMIs (V3).

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, 48
fresh seeds resolve a rare event coarsely. Exact UMI equality is the declared
molecule identity, bounded by existing collision/error pools. `COPYDIST`
bounds seed-stage copies; `EXTDEC` records only rejected extension
decisions. Clamp deliberately admits amplification-dominated placements at
bounded weight, so recovery shows what rejection removed, not that clamp is a
good production rule. A fresh panel with zero empty seeds cannot attribute
anything. No MiCall, container, physical data, integrated frozen panel, RAM,
timing, qualification, Psi, admission, promotion or default-enablement claim
is made. The feature stays default-off and no integration is proposed.

## Stop rule

Exactly the 48 fresh dense seeds, one fresh no-UMI seed and the three reused
diagnostic cases; exactly the 249 declared records. No early stop, no seed
shopping or replacement, no extra seed, cap value or arm, no retry of a
failed arm, no threshold change and no post hoc exclusion. If V fails or the
regime is inconclusive, the outcome is recorded and the experiment is not
widened to rescue a claim. A failure is recorded, not rescued.
