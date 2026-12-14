# PREDECLARATION v2: coordinate-sum amplification model versus UMI-level molecule model

Written and hashed BEFORE any declared case of this experiment is generated and
BEFORE any declared assembler arm runs. Only source reading, hash verification,
clone/branch setup, unit tests, binary builds, and a deleted non-matrix smoke run
before this hash. Cases, seeds, variants, arms, observables, thresholds,
decision rule and stop rule may not change after this hash.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1 synthetic
  alignment front.
- Agent: `8lBvfy2bpZJRXKZ3uF4RB0-wage` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`; the issue places this Ivanka
  P1 work on marceline-dev and no comment directs another host).
- Repository: <https://github.com/ottojung/ivanka.git> (`git remote -v`).
  Isolated clone:
  `/workspace/8lBvfy2bpZJRXKZ3uF4RB0-wage-x0Ksvf-pcr-jackpot-20261214/ivanka`;
  no shared checkout is edited. Evidence root:
  `/workspace/8lBvfy2bpZJRXKZ3uF4RB0-wage-x0Ksvf-pcr-jackpot-20261214/evidence`.
- Base: `640c5780` (newest tip of the x0Ksvf experiment line, the
  pair-identity NO-GO). Work branch: `work/x0Ksvf-coordinate-sum-20261214`
  at the source commit `3279e520` (the runner fix after the source commit `b9dc3045`).
- `origin/main` was fetched before this hash and is `7b980678`. AGENTS.md
  `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at `origin/main` in this clone.

## Recovery (read and verified, not repeated)

The newest durable state is the pushed experiment line, because board writes
have returned Skrynia HTTP 507 since 2026-12-11. Read, not repeated:

- v4 cap boundary: NO-GO. Its named B2 dense-jackpot loss was carried by seed
  1082, later resolved as a contig-linearization representation effect with
  identical canonical 31-mer content, and its width panel was saturated.
- v5 gate attribution (`360fa1e0`, GO-M-EXT): on fresh dense cases the
  extension coordinate gate alone reproduces every ON64 truth loss (15/15)
  and the seed gate alone is truth-neutral (16/16).
- Extension singleton (`656ea3af`, GO) and low-copy specificity
  (`1fd77dad`, INCONCLUSIVE, descriptive M-AMPLIFICATION 0.872): under 10%
  independent UMI errors, 212 of 243 would-be singleton admissions at mean
  copies 1.15-2.31 are pairs from one original molecule; the clonal control
  reached no extension decision because the seed gate rejected it first.
- Pair identity (`640c5780`, NO-GO): exact read-pair identity over-merges
  independent colliding fragments and under-merges error-split copies; its
  precise next action is copy-scale-aware admissibility under UMI errors.

This experiment tests a different rule: amplification is modelled per
placement coordinate, and independence is modelled as distinct coordinates,
regardless of UMI token. It reruns no prior matrix and reuses no prior seed.

## Invalidated first attempt (v1)

The v1 predeclaration `5cb02cf7...` was pushed at `fd1c19bc` and its 60 arms
were sealed and scored, but the runner armed every label variant on its source
case: the exact and error10 arms had identical read digests, so the 10% UMI
error transform was never assembled. The sealed v1 bundle is retained under
`invalid-attempt-1/` with this defect recorded; none of its results are used as
evidence, and its seeds 27100-27107 are retired. This v2 uses fresh seeds
27200-27207, keeps the same rule and thresholds, and fixes only the runner and
the trace parser. No result was inspected to choose the rule: the v1 defect
was found from identical arm read digests, not from its outcome.

## Freshness

Every durable `PREDECLARATION*`, `REPORT*`, `COMMANDS.txt` and `board-*.txt`
file under `/workspace` was searched for `27200`-`27207`; the only hit was a
hexadecimal substring inside a SHA256 digest in an unrelated report. Every
`origin` ref was searched over `benchmarks/expanded/*PREDECL*`,
`docs/bench/*prereg*` and `benchmarks/expanded/x0Ksvf*`; the only hits were
hexadecimal substrings inside sealed summary digests. No record claims these
seeds. Declared seeds are 27200-27207.

## Question and hypotheses

When copies of one amplified molecule carry several UMI tokens (UMI sequencing
errors), should amplification be measured per UMI-molecule group, as the
current extension gate does, or per placement coordinate, summing every copy
observed there?

- **H-AMPCOORD**: amplification is a property of the placement coordinate.
  Error-split UMI variants of one amplified molecule sit at one coordinate, so
  summing copies there makes that coordinate ineligible, while genuinely
  independent fragments remain distinct eligible coordinates. The rule then
  suppresses amplification without discarding independent evidence.
- **H-UMI**: the exact-UMI molecule group is the right unit. Summing copies
  would either discard independent evidence that shares a coordinate or admit
  amplified copies of one molecule that happen to differ in coordinate.
- **H-UNEXERCISED**: the adversarial panel produces too few coordinate-pair
  classifications to decide.

The candidate rule is: group placements by coordinate alone, sum their copies,
call a coordinate eligible when its sum is at most `COPY_CAP` (64 in every
declared arm), and admit a base iff at least two distinct coordinates are
eligible.

## Cases and variants

Fresh sources from the active HXB2-derived generator, fixed 270-base inserts:

| source | pool | molecules | pairs | seed |
|---|---|---:|---:|---:|
| jackpot-dense | jackpot | 520 | 20000 | 27200 |
| jackpot-low1200 | jackpot | 520 | 1200 | 27201 |
| jackpot-low600 | jackpot | 520 | 600 | 27202 |
| independent | independent | 520 | 520 | 27203 |
| clonal | clonal | 1 | 2000 | 27204 |
| coordinate-collision | coordinate-collision | 2 | 2000 | 27205 |
| umi-collision | umi-collision | 2 | 2000 | 27206 |
| no-umi identity | ordinary | - | 2000 | 27207 |

Each of the first seven sources has two label variants: `exact` (identity) and
`error10` (each pair's UB:Z token independently one-base mutated with
probability 0.10; a mutation colliding with another origin's emitted UMI is
retried over all 36 one-base variants and the fallback count is recorded).
The no-UMI source has one `raw` variant. Label variants change only the UB:Z
header token; read names, sequences, qualities and hidden truth are copied
byte-identically and verified. Fifteen declared variants in total.

## Arms

Sixty declared arms, no retry: `off`, `current`, `coordsum` and `trace-all` on
every variant. Compile-time features, no runtime switch:

| arm | features | sha256 |
|---|---|---|
| off | none | `5f12627cb1d221ad0de8d4d545119d36fa0f5259511f92824016c8d44c331b9d` |
| current | `umi-multimolecule-strand-experiment` | `fa3e170f6a7653032d85b4b3e05d9e4c1b9fc02dec4f398dc021a878b09aa0b9` |
| coordsum | `umi-extension-coordinate-sum-experiment` | `7def6534ef523d4a180f56e0dacf1a03cb577d338f1e57ca768c33a39dbc4f5e` |
| trace-all | `umi-decision-trace-all` | `948e919fe86e1da06361fca3491cb85d0baa8a15ffc8cffb1c45fb55f03d0b6b` |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, 900 s wall, `RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400. The
assembler receives no truth, label, seed, molecule count, cap, coordinate or
gate argument. Release binaries are built with `--release --locked`,
`CARGO_INCREMENTAL=0` and a target directory outside the repository.
`trace-all` prints one `EXTALL` stderr line per extension decision, accepted or
rejected, and changes no decision; its FASTA must equal `current` on 15/15.

## Metrics

Truth is opened only after every output is sealed. Canonical single-truth
`score_panel` from `benchmarks/raw_multitruth_alignment.py` gives `score` and
`truth31` (canonical truth 31-mer recovery). Deltas are descriptive.

The trace analysis reproduces the assembler's dense molecule ids from the
transformed FASTQ in first-appearance order and joins them through the emitted
UMI to the generator's original-fragment labels. For every `EXTALL` record with
groups `molecule:coordinate:copies`:

- `current` is the recorded `accepted` flag.
- `coordsum` is true iff at least two coordinates have summed copies
  `<= COPY_CAP`.
- A **new** record is `not current and coordsum`; a **lost** record is
  `current and not coordsum`.
- For a new record, each pair of eligible coordinates is classified
  **same-origin** when the origin sets of their molecules intersect,
  **cross-origin** when they are disjoint and non-empty, else **ambiguous**.
- For a lost record, each pair of eligible groups that the current rule uses
  (distinct molecule, distinct coordinate, copies `<= COPY_CAP`) is classified
  the same way.

## Binding GO rule

- **G1 integrity**: 60/60 arms exit 0 with an output file present; records are
  unique with no retry; `SEAL.sha256` verifies; the four binary hashes match the
  table; `trace-all` FASTA equals `current` FASTA on 15/15; the no-UMI identity
  is byte-identical across `off`, `current` and `coordsum`.
- **G2 controls**: on the independent variants (exact and error10), no new
  coordinate pair is same-origin and none is ambiguous (a zero-pair result
  passes only vacuously and is reported with its count); on exact-UMI jackpot
  variants the same-origin fraction of new coordinate pairs is `<= 0.10` when
  any pair exists; the umi-collision variants yield at least one new admission
  and no `truth31` regression for `coordsum` against `current` (their shared
  UMI makes the origin of a coordinate-pair ambiguous, so the assembly result
  is the control); clonal `current` and `coordsum` outputs are both empty (the
  extension gate is separately reported as exercised or not).
- **G3 power**: at least 20 classified coordinate pairs among new admissions
  on the error10 low-copy sources (jackpot-low600 and jackpot-low1200). If
  not, the experiment is **INCONCLUSIVE** (H-UNEXERCISED).
- **G4 specificity**: the same-origin fraction of those pairs is `<= 0.25`.
- **G5 retention**: on the independent variants, lost coordinate pairs are at
  most 10% of the current admission pairs; on the error10 low-copy sources,
  the same-origin fraction of lost pairs is `>= 0.75`.
- **G6 truth**: no declared variant has `truth31(coordsum)` below
  `truth31(current) - 0.01`; the mean over the dense and low-copy error10
  variants is at least `truth31(current) - 0.002`; and the dense mean
  `truth31(coordsum)` is at least `truth31(off) - 0.002`.

**GO** iff G1-G6 hold. A GO names M-AMPCOORD and may justify a generic
reference-blind improvement. Otherwise the verdict is **NO-GO** with each
failing gate named, or **INCONCLUSIVE** if G3 fails. The coordinate-collision
variants are a declared tradeoff reported descriptively and excluded from the
binding aggregates. This is a mechanism diagnostic, not an integration,
enablement, qualification, Psi, RAM or MiCall claim; the feature stays
default-off.

## Predictions (recorded before the run)

- P1: error10 low-copy new admissions are predominantly cross-origin
  (same-origin fraction `<= 0.25`).
- P2: umi-collision produces at least one new admission and no `truth31`
  regression for `coordsum` against `current`, while the current rule rejects
  the shared-UMI evidence.
- P3: independent variants produce zero same-origin new admissions.
- P4: exact-UMI jackpot new admissions are predominantly cross-origin.
- P5: dense `truth31(coordsum)` is at least `truth31(current)`.
- P6: clonal output stays empty for both rules.

## Stop rule

Run exactly the 60 declared arms once. No extension, added seed, retry or
threshold change after the hash. If an arm fails (non-zero exit or no output
file), stop, record the exact failure and report NO-GO/INCOMPLETE; do not
substitute an arm. If G3 fails, stop after the declared panel and report
INCONCLUSIVE. Regenerable case reads are retired after their manifest digests
are recorded.

## Integrity notes

Reference-blind: truth never enters assembly and is opened only after sealing.
No frozen MiCall, container, physical data, shared checkout, default,
qualification or ranking policy is touched. The only source changes are the
default-off coordinate-sum experiment, the default-off full trace and their
unit tests at the source commits `b9dc3045` and `3279e520`.
