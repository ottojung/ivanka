# Predeclaration v7: cap semantics (reject versus clamp) on dense-jackpot starvation

Hashed BEFORE any declared v7 case or assembler arm. Source reading, clone/
branch setup, hash verification, freshness searches, unit tests, formatting
and builds may run after this hash. The question, cases, seeds, arms, feature
semantics, cap values, control, repeat, observables, expected behavior,
decision rule and stop rule below may not change; any change needs a new
predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front.
- Agent: `1CF3eEmoMRvyE30vbZc2fs-acts`.
- Host: `marceline-dev` (verified with `hostname`; the issue and delegated
  task place this Ivanka P1 work on marceline-dev).
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone:
  `/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-cap-semantics-v7-20261220`.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `f91a7cb2d6a2c0178cea6d8566e69d04173a7cfc`. AGENTS.md
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The cap feature is NOT on `origin/main` (no
  `umi-multimolecule-strand-experiment` / `umi-copy-cap-*` features or
  `molecule/admissible` module); it exists only on the unmerged x0Ksvf line,
  diverged from main at `d3fb50a5`.
- Base: `aee37d6d69cc11b3c25e0dbc77da2f1beb84a808`, pushed tip of
  `work/x0Ksvf-cap64-boundary-v6-20261220` = `d51527f` plus v6 document
  commits; `git diff d51527f aee37d6 -- src Cargo.toml` is empty. Nothing is
  merged or enabled.
- This is the next bounded step named by the v6 handoff; the seven sealed v6
  arms (SEAL 7/7, bundle SHA256SUMS rc 0) are context, not rerun. v6
  predeclaration sha256
  `d72b0e6308f19d1ee0f2fe1a6ce5544e65545ce1b187cb1810b93d513cc0148a`.

## Question and hypothesis

On a fresh deep dense-jackpot case where cap 64 binds, rejection semantics
drops each `(molecule, coordinate)` placement copied more than `COPY_CAP`
times; clamp semantics uses `min(copies, COPY_CAP)` instead, keeping it as
bounded evidence. If rejection starves the assembly, clamp must recover truth
the reject arm loses. This is diagnostic for the default-off feature; clamp
is not proposed as a production rule and no enablement, integration or cap
change is proposed.

## Source and binaries

Base source `aee37d6`; feature default-off. Six release binaries from this
tree with `CARGO_TARGET_DIR` outside the repository and
`CARGO_INCREMENTAL=0`:

| arm binary | cargo features |
|---|---|
| `off` | none |
| `on64` | `umi-multimolecule-strand-experiment` |
| `on64clamp` | `umi-multimolecule-strand-experiment`,`umi-copy-clamp` |
| `on128` | `umi-copy-cap-128` |
| `trace` | `umi-decision-trace` |
| `traceclamp` | `umi-copy-clamp`,`umi-decision-trace` |

`umi-copy-clamp` is a new default-off compile-time feature implying
`umi-multimolecule-strand-experiment`. It changes exactly one thing in each
of the two UMI admissibility gates (seed-stage `Coordinates::admissible`,
extension-stage `molecule::admissible`): the per-`(molecule, coordinate)`
count in the cap test becomes `min(copies, COPY_CAP)` instead of raw
`copies`. Grouping, the two-different-molecules-at-two-different-coordinates
pairing requirement, the disabled singleton relaxation, the cap value and
all other code are unchanged.

Digests are recorded after the build in `COMMANDS.txt` and `REPORT.md`; this
document fixes feature sets, not unknown digests. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall,
no retries. The assembler receives no truth, label, seed, molecule count, cap
or gate argument.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts:

- **dense primary**: `("pcr_jackpot", 24002, 40000)`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520` (same deep regime as v6 seed 24000).
- **no-UMI control**: `("pcr_jackpot", 24003, 2000)`, no UMI arguments.

Seeds are fresh: no `PREDECLARATION*` file under `/workspace` or
`/tmp/opencode` (258 files, word-boundary match) contains either number, and
neither occurs anywhere in the experiment-line tree or `origin/main`. Case
manifests are snapshotted and every read digest verified before any arm.
Hidden truth and molecule labels are never assembler inputs.

## Arms (9 unique cells, no retry)

| arm | binary | case |
|---|---|---|
| `off` | `off` | dense |
| `on64` | `on64` | dense |
| `on64clamp` | `on64clamp` | dense |
| `on64clamp-r` | `on64clamp` | dense (determinism repeat) |
| `on128` | `on128` | dense |
| `trace` | `trace` | dense |
| `traceclamp` | `traceclamp` | dense |
| `off-noumi` | `off` | no-UMI |
| `on64clamp-noumi` | `on64clamp` | no-UMI |

`on64clamp-r` is the same binary and case as `on64clamp`, launched again
after it completes. A run record (rc, output sha256, bytes, stderr log
digest, elapsed) is written after each arm. On a host kill only
digest-verified completed records are skipped when the identical command is
relaunched; after three kills the experiment stops as blocked.

## Sealing and scoring

After all nine runs every produced FASTA is hashed into `SEAL.sha256`, and
the seal is verified before any hidden truth is opened. Truth is then opened
post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`: `score_panel` from
`benchmarks/raw_multitruth_alignment.py` plus union truth 31-mer recovery).
Per arm: score `S`, alignment fraction, contig count, longest contig,
`T = truth31_union_recovery`, output sha256.

From sealed trace stderr only: for `trace` and `traceclamp`, `COPYDIST
entries/maxcopies/over` (exactly one summary each), counts of `SEEDDEC`/
`EXTDEC` rejection lines by `reason` (`cap`, `single-molecule`,
`single-coordinate`), and the maximum `maxcopies` over `EXTDEC` lines.
`pmax = max(copy_scale)` from post hoc labels is an upper bound on
per-placement copies.

## Expected behavior declared before the run

- **E1 determinism**: `on64clamp` and `on64clamp-r` byte-identical.
- **E2 no-UMI control**: `off-noumi` and `on64clamp-noumi` byte-identical
  (clamp is UMI-specific and inert without UMIs).
- **E3 trace wiring**: `trace` FASTA equals `on64`; `traceclamp` FASTA
  equals `on64clamp`.
- **E4 clamp semantics active**: `traceclamp` has zero rejection lines with
  `reason=cap` (every non-empty group eligible under clamp), while `trace`
  has at least one whenever cap 64 binds.
- **E5 cap-128 equivalence**: if `COPYDIST` maxcopies and every `EXTDEC`
  maxcopies are at most 128, then `on128` and `on64clamp` are byte-identical
  (with no group above 128 both gates retain every group). If either exceeds
  128 this check is not applicable.
## Binding decision rule (fixed above)

**Validity gate V** (all must hold): V1 every arm rc 0 with a log; V2 exactly
one `COPYDIST` summary in each of the `trace` and `traceclamp` logs; V3 E1;
V4 E2; V5 E3; V6 baseline non-degenerate (`off` dense contig count >= 1 and
`T(off dense) >= 0.5`); V7 E5 whenever applicable. If V fails the verdict is
**INVALID** with the named failing gate and no semantics claim is made.

**Cap-binding state B**: cap 64 binds iff `COPYDIST maxcopies > 64` OR
`COPYDIST over > 0` OR `trace` has at least one rejection line with
`reason=cap` OR `digest(on128) != digest(on64)`.

Let `T64 = T(on64)` and `Tc = T(on64clamp)` on the dense case.

- If **not B**: **EXPECTED-NONBINDING**; no semantics claim.
- If `digest(on64clamp) == digest(on64)`: **SEMANTICS-INERT** (clamp changed
  nothing despite binding; question not resolved).
- If `T64 >= 0.5`: **V6-DEFECT-NOT-REPRODUCED**; no semantics claim (the v6
  catastrophic empty did not recur on the fresh seed).
- If `T64 < 0.5` and `Tc >= 0.9`: **REJECTION-CAUSES-STARVATION** (**GO**).
- If `T64 < 0.5` and `0.5 <= Tc < 0.9`: **PARTIAL-RECOVERY** (**NO-GO** for
  the strong claim; rejection contributes but is not the whole cause).
- If `T64 < 0.5` and `Tc < 0.5`: **CLAMP-DOES-NOT-RECOVER** (**NO-GO**;
  rejection is not sufficient to explain the starvation).

The experiment stops after these nine arms: no seed shopping, no arm retry
under a changed rule, no threshold tuning.

## Predictions recorded before the run

- **P1**: V holds (E1-E3, E5 if applicable, all rc 0).
- **P2**: B holds (cap 64 binds on this deep dense case).
- **P3**: `T64 < 0.5` (the v6 catastrophic cap-64 result reproduces).
- **P4**: `Tc >= 0.9`, verdict REJECTION-CAUSES-STARVATION (hypothesis).
- **P5**: `on128` and `on64clamp` byte-identical (maxcopies at most 128).

## Limits

Native-only synthetic evidence on one HXB2-derived truth, one insert length
and one pair depth. Exact UMI equality is the declared molecule identity,
bounded by existing collision/error pools. `COPYDIST` bounds seed-stage
copies; `EXTDEC` records only rejected extension decisions, exactly the set
where the cap can change a decision. Clamp deliberately admits
amplification-dominated placements at bounded weight, so recovery shows what
rejection removed, not that clamp is a good production rule. No MiCall,
container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is
made. The feature stays default-off and no integration is proposed.
