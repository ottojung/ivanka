# Predeclaration v17: independent multi-seed replication of the cap-64 dense-jackpot empty frequency

Hashed BEFORE any declared v17 case generation or v17 assembler arm. Source
reading, clone/branch setup, hash verification, freshness searches, unit
tests, formatting and builds may run after this hash. The question, seeds,
cases, arms, cap values, controls, observables, decision rule and stop rule
below may not change; any change needs a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `Pcy67QWGTJxEb9U8vANhak-standard`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer host-placement
  direction was found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone for
  this agent and issue:
  `/tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-multiseed-empty-rep-v17-20261221`.

## Recovery-first

The v8 result is the prior experiment on the same regime. Its evidence root
is absent on this host, but its pushed branch
`work/x0Ksvf-multiseed-empty-v8-20261220` at
`e570c496b4b08b007f869579d012dd7b4507e6b9` contains the sealed records. They
were verified read-only before this hash: `out/SEAL.sha256` has 51 entries,
each matching the 51 `out/runs.jsonl` output digests, and `out/summary.json`
reports V PASS, `binding_seeds=12`, `empty_count=1` (seed 24126),
`catastrophic_count=2` (seeds 24122, 24126), verdict
`V6-EMPTY-REPLICATED`. Zero v8 arms were rerun, and no v8 output is reused as
a v17 arm. The v8 panel is used only for the predeclared descriptive pooled
estimate below. The v7 panel is not repeated either: its evidence is absent
here and its verdict `V6-DEFECT-NOT-REPRODUCED` on seed 24002 is already
sealed on the board.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `be7adba73a3144d26e4f70184a7c191d5ba54a83`. AGENTS.md
  `5ff01de0e75562390a06cb3a0b7966b59c7010739f62556832901b695669732c` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The cap feature is NOT on `origin/main`. Base for this experiment:
  `84611ffcd90fa224ad65136463558d8efefb45c3`, the same source base used by
  the sealed v8 panel (pushed tip of the v7 branch; source identical to
  `aee37d6`/`d51527f`). Using the same source keeps the binaries comparable
  to the v8 panel. Nothing is merged or enabled.

## Question

Estimate, independently of v8, how often the v6 catastrophic-empty outcome
recurs: on fresh deep dense-jackpot cases, does the cap-64 rejection build
(`on64`) return an empty assembly? This is a frequency estimate BEFORE any
reject-versus-clamp attribution. No clamp arm is run and no semantics claim
is made. No integration, enablement or cap change is proposed.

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
enabled); `on128` is the relief cap; `trace` implies cap 64 and records gate
decisions on stderr without changing assembled output.

Digests are recorded after the build in `COMMANDS.txt` and `REPORT.md`; this
document fixes feature sets, not unknown digests. Every invocation is
exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s
wall and no retries. The assembler receives no truth, label, seed, molecule
count, cap or gate argument. These runs are native local arms inside those
limits: no benchmark worker is needed, no grant is used or minted, and no
global STOP is written or read.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts:

- **dense primary**: 36 seeds `25000 25001 ... 25035`, each
  `("pcr_jackpot", seed, 40000)` with `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520` (the same deep regime as v6 seed
  24000, v7 seed 24002 and the 12 v8 seeds 24120-24131).
- **no-UMI control**: `("pcr_jackpot", 25036, 2000)`, no UMI arguments.

Seeds are fresh. Before this hash: no `PREDECLARATION*` file under
`/workspace` or `/tmp/opencode` (115 files, word-boundary match) contains any
of the 37 numbers; no case directory or file name matches a seed as a
`[-_]s?SEED[-_.]` token; `origin/main` has no `"seed": SEED` field; and no
board message contains one. Incidental digit substrings inside unrelated
content hashes are not case names or seed fields. Case manifests are
snapshotted and every read digest is verified before any arm. Hidden truth
and molecule labels are never assembler inputs.

## Arms (147 run records: 146 cells plus one repeat, no retry)

For each of the 36 dense seeds: `off`, `on64`, `on128`, `trace` (144 cells).
Plus `on64-r`, the same binary and case as `on64` on seed 25000, launched
again after it completes (determinism repeat). Plus `off-noumi` and
`on64-noumi` on the no-UMI case. A run record (rc, output sha256, bytes,
stderr log digest, elapsed) is written after each arm. On a host kill only
digest-verified completed records are skipped when the identical command is
relaunched; after three kills the experiment stops as blocked.

## Sealing and scoring

After all 147 runs every produced FASTA is hashed into `SEAL.sha256`, and
the seal is verified before any hidden truth is opened. Truth is then opened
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

Let `k = sum(E_s)`, `c = sum(C_s)`, `b = sum(B_s)` over the 36 seeds.
Frequencies are `k/36` and `c/36` with Wilson score 95% intervals
(`z = 1.959963984540054`, `p = k/36`, center
`(p + z^2/72)/(1 + z^2/36)`, half-width
`z/(1 + z^2/36) * sqrt(p(1-p)/36 + z^2/(4*1296))`, clipped to `[0, 1]`).

## Validity gate V (all must hold)

- **V1** every one of the 147 run records has rc 0 and a stderr log;
- **V2** exactly one `COPYDIST` summary in each of the 36 `trace` logs;
- **V3** determinism: `on64-r` and `on64` are byte-identical on seed 25000;
- **V4** no-UMI identity: `off-noumi` and `on64-noumi` are byte-identical;
- **V5** trace wiring: `trace` FASTA equals `on64` FASTA for every dense
  seed;
- **V6** baseline informative `I_s` for every dense seed.

If V fails, the verdict is **INVALID** with the named failing gate and no
frequency claim is made.

## Binding decision rule (fixed above)

Report `k`, `c`, `b`, the per-seed table and both Wilson intervals. Verdict:

- If V fails: **INVALID**.
- Else if `b < 30` (fewer than 30 of 36 seeds have cap 64 binding):
  **INCONCLUSIVE-REGIME**; no frequency claim.
- Else if `k = 0`: **V6-EMPTY-NOT-OBSERVED** (point estimate `0/36`; the
  Wilson upper bound is reported).
- Else if `0 < k < 36`: **V6-EMPTY-REPLICATED** at frequency `k/36`.
- Else (`k = 36`): **V6-EMPTY-UNIVERSAL**.

The secondary count `c` and the relief observation "number of seeds with
`E_s` true and `on128` non-empty" are reported descriptively; they do not
change the verdict. No reject-versus-clamp attribution is drawn.

**Descriptive pooled estimate (does not change the verdict):** if V passes,
also report `(k + 1)/(36 + 12)` and its Wilson interval, combining this panel
with the verified sealed v8 panel (`k=1`, `n=12`). It assumes the two panels
are exchangeable draws from the same regime and is not a binding claim; the
binding frequency is `k/36` alone.

## Stop rule

Exactly 36 dense seeds and one no-UMI seed, exactly the 147 declared
records: no early stop (even if the first seeds are empty), no seed
shopping or replacement, no extra seed, cap value or arm, no clamp arm, no
reject-versus-clamp attribution, no threshold change and no retry of a
failed arm. If V fails or `b < 30`, record the outcome and stop; the
experiment is not widened to rescue a claim.

## Predictions recorded before the run

- **P1**: V holds (V1-V6).
- **P2**: `b = 36` (cap 64 binds on this deep regime, as it did on all 12
  v8 seeds where maxcopies was 99-109).
- **P3**: `k >= 1` (the v6 empty recurred once in the 12 v8 seeds; one of
  the two earlier deep seeds, 24000, was empty).
- **P4**: no-UMI identity holds.
- **P5**: for every seed with `E_s`, `on128` is non-empty (relief arm;
  descriptive, not a gate).

## Limits

Native-only synthetic evidence on one HXB2-derived truth, one insert
length, one pair depth and 36 seeds. Exact UMI equality is the declared
molecule identity, bounded by existing collision/error pools. The frequency
estimate applies only to this exact regime and N=36 still resolves a rare
event coarsely. No MiCall, container, physical data, integrated frozen
panel, RAM, timing, qualification, Psi, admission, promotion or
default-enablement claim is made. The feature stays default-off and no
integration is proposed.
