# Predeclaration v8: multi-seed frequency of the cap-64 dense-jackpot empty outcome

Hashed BEFORE any declared v8 case generation or v8 assembler arm. Source
reading, clone/branch setup, hash verification, freshness searches, unit
tests, formatting and builds may run after this hash. The question, seeds,
cases, arms, cap values, controls, observables, decision rule and stop rule
below may not change; any change needs a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `6gk1lK2AZQuITujnMtVEgB-parted`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer host-placement
  direction was found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone for
  this agent and issue:
  `/tmp/opencode/6gk1lK2A-x0Ksvf-multiseed-20261220/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-multiseed-empty-v8-20261220`.

## Recovery-first

The v7 evidence bundle at
`/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/evidence` was verified
read-only with `sha256sum -c SHA256SUMS`: 45/45 entries OK, rc 0, before any
v8 work. Its verdict is V6-DEFECT-NOT-REPRODUCED on fresh dense seed 24002
(`on64` recovered truth 31-mers, so the v6 empty did not recur there). Its
nine sealed arms were NOT rerun, and no v6 or v7 output is reused as a v8
arm. v7 predeclaration sha256
`34b440e8cf7d2be172676361e2a15a4962282f82345962135bd764cbecb18782`; v6
predeclaration sha256
`d72b0e6308f19d1ee0f2fe1a6ce5544e65545ce1b187cb1810b93d513cc0148a`.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `3b80fc66abdc02be672c54390c9fa6666ab7ef5f`. AGENTS.md
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The cap feature is NOT on `origin/main`: its Cargo.toml contains no
  `umi-copy-cap-*` or `umi-multimolecule-strand-experiment` feature. The
  feature exists only on the unmerged x0Ksvf line, diverged from main at
  `d3fb50a5`.
- Base: `84611ffcd90fa224ad65136463558d8efefb45c3`, pushed tip of
  `work/x0Ksvf-cap-semantics-v7-20261220` (source identical to
  `aee37d6`/`d51527f`; the tip commits add documents and evidence only).
  Nothing is merged or enabled.

## Question

Estimate how often the v6 catastrophic-empty outcome recurs: on fresh deep
dense-jackpot cases, does the cap-64 rejection build (`on64`) return an empty
assembly? This is a frequency estimate BEFORE any reject-versus-clamp
attribution. No clamp arm is run and no semantics claim is made. No
integration, enablement or cap change is proposed.

## Source and binaries

Base source `84611ff`; the feature stays default-off. Four release binaries
built from this tree with `CARGO_TARGET_DIR` outside the repository and
`CARGO_INCREMENTAL=0`:

| arm binary | cargo features |
|---|---|
| `off` | none |
| `on64` | `umi-multimolecule-strand-experiment` |
| `on128` | `umi-copy-cap-128` |
| `trace` | `umi-decision-trace` |

`on64` uses the primary cap 64 (the default when no cap variant is
enabled); `on128` is the relief cap; `trace` implies cap 64 and records
gate decisions on stderr without changing assembled output.

Digests are recorded after the build in `COMMANDS.txt` and `REPORT.md`; this
document fixes feature sets, not unknown digests. Every invocation is
exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0,
900 s wall and no retries. The assembler receives no truth, label, seed,
molecule count, cap or gate argument. These runs are native local arms
inside those limits: no benchmark worker is needed, no grant is used or
minted, and no global STOP is written or read.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts:

- **dense primary**: 12 seeds `24120 24121 24122 24123 24124 24125 24126
  24127 24128 24129 24130 24131`, each `("pcr_jackpot", seed, 40000)` with
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520` (the same deep regime as v6 seed 24000 and v7 seed
  24002).
- **no-UMI control**: `("pcr_jackpot", 24132, 2000)`, no UMI arguments.

Seeds are fresh: no `PREDECLARATION*` file under `/workspace` or
`/tmp/opencode` (277 files, word-boundary match) contains any of the 13
numbers, no case directory is named with them, and `origin/main` has no
`seed` field with them. Case manifests are snapshotted and every read digest
is verified before any arm. Hidden truth and molecule labels are never
assembler inputs.

## Arms (51 run records: 50 cells plus one repeat, no retry)

For each of the 12 dense seeds: `off`, `on64`, `on128`, `trace` (48 cells).
Plus `on64-r`, the same binary and case as `on64` on seed 24120, launched
again after it completes (determinism repeat). Plus `off-noumi` and
`on64-noumi` on the no-UMI case. A run record (rc, output sha256, bytes,
stderr log digest, elapsed) is written after each arm. On a host kill only
digest-verified completed records are skipped when the identical command is
relaunched; after three kills the experiment stops as blocked.

## Sealing and scoring

After all 51 runs every produced FASTA is hashed into `SEAL.sha256`, and the
seal is verified before any hidden truth is opened. Truth is then opened
post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`: `score_panel` from
`benchmarks/raw_multitruth_alignment.py` plus union truth 31-mer recovery).
Per arm: score `S`, alignment fraction, contig count, longest contig,
`T = truth31_union_recovery`, output sha256, rc.

From sealed trace stderr only, per dense seed: the `COPYDIST
entries/cap/maxcopies/over` summary (exactly one), counts of `SEEDDEC` /
`EXTDEC` rejection lines by `reason`, and the maximum `maxcopies` over
`EXTDEC` lines.

## Per-seed observables (fixed)

For dense seed `s`:

- **I_s baseline informative**: `off` contig count >= 1 and `T(off) >= 0.5`.
- **B_s cap 64 binds**: `COPYDIST maxcopies > 64` OR `COPYDIST over > 0` OR
  at least one rejection line with `reason=cap` OR
  `digest(on128) != digest(on64)`.
- **E_s primary event (exact v6 empty)**: `on64` contig count == 0
  (the empty FASTA, sha256 `e3b0c442...` when zero bytes).
- **C_s secondary event (catastrophic)**: `T(on64) < 0.5` (E_s implies
  C_s).

Let `k = sum(E_s)`, `c = sum(C_s)`, `b = sum(B_s)` over the 12 seeds.
Frequencies are `k/12` and `c/12` with Wilson score 95% intervals
(`z = 1.959963984540054`, `p = k/12`, center
`(p + z^2/24)/(1 + z^2/12)`, half-width
`z/(1 + z^2/12) * sqrt(p(1-p)/12 + z^2/(4*144))`, clipped to `[0, 1]`).

## Validity gate V (all must hold)

- **V1** every one of the 51 run records has rc 0 and a stderr log;
- **V2** exactly one `COPYDIST` summary in each of the 12 `trace` logs;
- **V3** determinism: `on64-r` and `on64` are byte-identical on seed 24120;
- **V4** no-UMI identity: `off-noumi` and `on64-noumi` are byte-identical;
- **V5** trace wiring: `trace` FASTA equals `on64` FASTA for every dense
  seed;
- **V6** baseline informative `I_s` for every dense seed.

If V fails, the verdict is **INVALID** with the named failing gate and no
frequency claim is made.

## Binding decision rule (fixed above)

Report `k`, `c`, `b`, the per-seed table and both Wilson intervals. Verdict:

- If V fails: **INVALID**.
- Else if `b < 10` (fewer than 10 of 12 seeds have cap 64 binding): 
  **INCONCLUSIVE-REGIME**; no frequency claim.
- Else if `k = 0`: **V6-EMPTY-NOT-OBSERVED** (point estimate `0/12`; the
  Wilson upper bound is reported).
- Else if `0 < k < 12`: **V6-EMPTY-REPLICATED** at frequency `k/12`.
- Else (`k = 12`): **V6-EMPTY-UNIVERSAL**.

The secondary count `c` and the relief observation "number of seeds with
`E_s` true and `on128` non-empty" are reported descriptively; they do not
change the verdict. No reject-versus-clamp attribution is drawn.

## Stop rule

Exactly 12 dense seeds and one no-UMI seed, exactly the 51 declared records:
no early stop (even if the first seeds are empty), no seed shopping or
replacement, no extra seed, cap value or arm, no clamp arm, no
reject-versus-clamp attribution, no threshold change and no retry of a
failed arm. If V fails or `b < 10`, record the outcome and stop; the
experiment is not widened to rescue a claim.

## Predictions recorded before the run

- **P1**: V holds (V1-V6).
- **P2**: `b >= 10` (cap 64 binds on this deep regime, as it did at seeds
  24000 and 24002 where maxcopies exceeded 64).
- **P3**: `k >= 1` (the v6 empty recurs at least once in 12 seeds; one of
  the two previously observed deep seeds, 24000, was empty).
- **P4**: no-UMI identity holds.
- **P5**: for every seed with `E_s`, `on128` is non-empty (relief arm;
  descriptive, not a gate).

## Limits

Native-only synthetic evidence on one HXB2-derived truth, one insert
length, one pair depth and 12 seeds. Exact UMI equality is the declared
molecule identity, bounded by existing collision/error pools. The frequency
estimate applies only to this exact regime and is too small to resolve rare
events precisely. No MiCall, container, physical data, integrated frozen
panel, RAM, timing, qualification, Psi, admission, promotion or
default-enablement claim is made. The feature stays default-off and no
integration is proposed.
