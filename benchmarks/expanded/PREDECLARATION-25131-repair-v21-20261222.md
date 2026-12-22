# Predeclaration v21: fresh-seed generalization and amplification control for the 25131 clamp-truncation repair

Written and hashed BEFORE any v21 case is generated and BEFORE any v21
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary
verification and read-only analysis of surviving sealed artifacts ran or
may run after this hash. The cases, seeds, arms, binaries, observables,
validity gates, conditions, decision rule and stop rule below may not
change after this hash. Any change requires a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `0ajQxyKH2JcT9R4uhGiGjL-paddle` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; there is no
  exclusive-host restriction and no newer host-placement direction was
  found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/0ajQxy-x0Ksvf-25131-repair-20261221/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-25131-repair-v21-20261222`, started at the
  pushed v20 tip `8c701a65`.

## Recovery-first: what is read, not repeated

- The v20 terminal handoff and progress checkpoint are read. Its sealed
  artifact `/tmp/opencode/DvxkOU-x0Ksvf-canonical-wiring-v20-20261221/evidence`
  was verified read-only BEFORE this hash: `SHA256SUMS` (sha256
  `023c1d3d...`) verifies over all 127 files (`sha256sum -c` rc 0); the
  `out/SEAL.sha256` (`54d06bfb...`) verifies 56/56 entries from `out/`;
  `out/runs.jsonl` is `eab85aa3...` with 56 unique rc 0 records;
  `verify-v20.json` is `f7972b97...`, verdict `H0-CONFIRMED-46`, zero
  problems, decision agrees.
- The v20 predeclaration is exhausted. Zero v1-v20 cases, lines or arms
  are rerun. No v18/v19/v20 sealed FASTA is executed; sealed bytes are
  re-read read-only only.
- The v18 sealed clamp/on64/off outputs for 25131 and the v19 sealed
  `retain2` output for 25131 are read-only context, verified against their
  own seals before this hash. Their values are quoted, not reinterpreted.

## What is wrong on 25131 (read-only analysis before this hash)

The 25131 case is one dense HXB2-derived jackpot case: 40000 read pairs,
520 original molecules of 270-nt inserts, one 9680-nt truth haplotype.
The sealed arms give `T = truth31_union_recovery`:

| arm | T | contigs |
|---|---|---|
| `off` | 0.94761 | 1 |
| `on64` (cap-64 rejection) | 0.99948 | 1 (10148 nt) |
| `clamp` (cap as `min(copies, 64)`) | 0.67912 | 1 (6576 nt) |
| `retain2` (`clamp` + assigned denominator) | 0.98184 | 2 (6576 nt + 2948 nt) |

Mapping the contigs to truth by canonical 31-mer offset:

- the sealed clamp contig spans truth `[3080, 9656)` (6576 nt);
- the sealed `retain2` first contig is the exact reverse complement of that
  same 6576-nt sequence and spans the same interval;
- the sealed `retain2` second contig is 2948 nt and spans truth
  `[159, 3107)`, joining the first at 3080-3107.

So `clamp` loses the 5' 2921 nt even though `on64` and `retain2` recover it.
This is a truncation of a truth-supported component, not a truth-coverage
hole.

Molecule attribution from the sealed case's evaluation-only
`hidden-truth/molecule-labels.json` and the read FASTQ `UB:Z` tags (exact
UMI equality is the declared molecule identity):

- 162 original molecules overlap `[159, 3107)`; their fragments give
  42468 nt of fragment coverage (mean depth 14.41);
- the minimum number of distinct molecules spanning any position of that
  interval is 4 (not 1), and 12 molecules greedily tile the whole 2948 nt;
- reads per molecule over those molecules are 54-110; the single most
  abundant molecule contributes 97 R1 reads of 12454.

Therefore the 2948-nt component that `retain2` appends is supported by
independent fragment evidence, not by one amplified molecule. The
amplification-bias explanation is disfavoured on this case under exact-UMI
identity. This is context for the fresh-seed question; it is not a v21
result and does not rescue any earlier INVALID verdict.

Source-level mechanism (existing default-off feature, no source change in
v21): `umi-independent-assigned-denominator-experiment` (implies
`umi-independent-placed-boundary-experiment`) changes
`choice::primary_supported` to divide exact primary support by masks
assigned to some component (`mask != 0`) instead of all distinct pair
identities, and makes the supplementary boundary use the same assigned
denominator with the inherited 100-observation floor and near-boundary
rule. The all-identities denominator counts never-assigned pair identities
as evidence against a component. The sealed v14 source analysis of the
analogous 24415 truncation documented exactly this unreachable
supplementary path (411 exact copies, 4% of 10156 distinct pair
identities); the 25131 output shape is consistent with it, but the exact
mask counts for 25131 are not recorded in the sealed output, so they are
not claimed here.

## Question

On fresh dense-jackpot cases, does the assigned-denominator rule repair
clamp truncations (a seed with `T(clamp) < 0.9`) by appending truth-supported,
independently molecule-supported contigs without regressing healthy seeds,
and does it avoid treating amplification as independent evidence on
amplification-stratified cases?

## Why this is not a repeat

- v16 tested the diagnostic 24415 plus six fresh dense seeds; v19 tested
  three reused v18 diagnostics; v20 tested 12 fresh dense seeds (all
  healthy) plus new diagnostics. None predeclared a fresh-seed test of the
  25131 repair: v20's fresh block contained no clamp truncation.
- v18's 48-seed clamp panel observed exactly two large truncations
  (25131 0.67912, 25146 0.86785) out of 48, so a 96-seed fresh panel is
  the first panel with a predeclared chance to observe the event more than
  once. The 96 seeds are new and freshness-searched below.
- The mixture pool (amplification ladder 800/80/40 plus independent
  molecules) is used here as a predeclared adversarial control for the
  question in the issue title; no earlier v1-v20 case in this line used a
  fresh mixture seed for an assigned-denominator repair test.

## Hypotheses

- **H1 (generalizes)**: on fresh dense seeds with `T(clamp) < 0.9`,
  `retain2` raises T to at least 0.9 and by at least 0.05, and the appended
  contigs are truth-supported and supported by at least two distinct
  molecules.
- **H0 (case-specific)**: `retain2` equals `clamp` on every fresh dense
  seed, so the 25131 repair does not generalize.
- **H2 (path exchange)**: `retain2` changes a truncated seed without
  meeting the repair margin; this is reported per seed, not counted as a
  repair.
- **A (amplification control)**: on mixture cases, `retain2` does not add a
  contig whose supporting molecules are predominantly the amplified
  strata.

## Base and binaries

- `origin/main` fetched before this hash: `2917807e`. `AGENTS.md`
  `d2e35146` and `docs/intents/021-alignment-ram-qualification.md`
  `9205af50` were read there. Intents 024 and 025 are context.
- Experiment base: the pushed v20 tip `8c701a65`, which carries the
  unmerged x0Ksvf UMI/cap experiment line (it diverged from main at
  `d3fb50a5`) and the existing assigned-denominator feature. No Rust
  source is changed by v21.
- Three release binaries built from `8c701a65`, reused read-only from the
  verified v20 bundle (no rebuild), with the v20-recorded digests
  re-checked:

| binary | cargo features | sha256 |
|---|---|---|
| `off` | none | `565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7` |
| `clamp` | `umi-copy-clamp` | `1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32` |
| `retain2` | `umi-copy-clamp`,`umi-independent-assigned-denominator-experiment` | `678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57` |

Every invocation is exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz
--output OUT` with an empty child environment, `RLIMIT_AS` 4e9,
`RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a 900 s wall timeout and no retry.
The assembler receives no truth, label, seed, molecule count, cap or gate
argument. Native local arms: no benchmark worker, grant or global STOP is
used or minted.

## Cases (fresh, generated after this hash)

`benchmarks/expanded/synthetic.py` `generate_case`, one fresh data root
owned by this agent.

- **Dense jackpot (96)**: seeds `25400`-`25495`, `pairs=40000`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520`.
- **Amplification mixture (6)**: seeds `25496`-`25501`, `pairs=12441`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`,
  `umi_molecules=520` (13 molecules at 800 copies, 13 at 80, 13 at 40,
  and 481 independent molecules at one pair each).
- **No-UMI control (1)**: seed `25502`, `pairs=2000`, no UMI arguments.

Freshness, BEFORE this hash: a digit-bounded search for all 103 seed
numbers found zero hits in the board issue text (all six pages, complete
through 2026-12-21T23:52Z), zero hits in `*.md` files under `/workspace`
and `/tmp/opencode` except incidental hexadecimal/path substrings that are
not seed usages, zero hits in case directory names as a `[-_]s?SEED[-_.]`
token, zero `"seed": SEED` fields in `origin/main`, and no seed-token or
case-name occurrence in `origin/main` (its plain numeric matches are
hash substrings). Case manifests are snapshotted and every read digest is
verified before any arm. Hidden truth and molecule labels are never
assembler inputs.

## Arms (exactly 311 unique records, no retry)

- Dense 25400-25495 x `off`, `clamp`, `retain2`: 288 records.
- Mixture 25496-25501 x `off`, `clamp`, `retain2`: 18 records.
- No-UMI 25502 x `off`, `clamp`, `retain2`: 3 records.
- Determinism repeats: `clamp-r-s25400` and `retain2-r-s25400`: 2 records.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked. At most four arms run concurrently;
each child keeps the declared per-process limits.

## Sealing and scoring

After all 311 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`): `T =
truth31_union_recovery` plus score, alignment fraction, contig count and
longest contig. Per-contig sequence sha256 is recorded in output order.

For molecule attribution of an added contig (evaluation only, never an
assembler input): map the contig to truth by the plurality canonical
31-mer offset; count original molecules whose 270-nt fragment overlaps the
mapped span by at least 50 nt; read counts per molecule come from the R1
`UB:Z` tags. On dense cases a contig is *independently supported* iff at
least 2 distinct molecules overlap it and the largest single-molecule read
share is at most 0.9. On mixture cases molecule indices 0-38 are the
amplified strata and 39-519 are independent; a contig is *independently
supported* iff at least 2 independent-stratum molecules overlap it and the
independent-stratum molecule count is at least the amplified-stratum
molecule count.

## Validity gate V (all must hold)

- **V0** all 311 declared labels present exactly once, every record rc 0
  with a stderr log, and `SEAL.sha256` verifies over every produced FASTA
  before truth is opened; the three binaries match the pinned digests.
- **V1** no undeclared arm, case, pool, retry or cap was run; every case
  manifest matches its declared `synthetic_mode`, `umi_pool`, `seed`,
  `pairs` and `umi_molecule_count`, and its read digests.
- **V2** `clamp-r-s25400` == `clamp-s25400` and `retain2-r-s25400` ==
  `retain2-s25400` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi`, `clamp-noumi` and
  `retain2-noumi` are pairwise byte-identical; the common digest is the
  fresh case's own and is never compared to a cross-case constant.
- **V4** informative baseline: `T(off) >= 0.5` on all 96 dense seeds and
  `T(off) >= 0.3` on all 6 mixture seeds.
- **V5** `case-manifests.json` is written and verified before any arm;
  all 103 case R1/R2 read digests and hidden-truth digests match it.

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Conditions (separately predeclared)

- **S (fresh safety)**: for every dense seed,
  `T(retain2) >= T(clamp) - 0.005`; and if `T(clamp) >= 0.9` then
  `T(retain2) >= 0.9`.
- **B (honest burden)**: on every dense seed with `T(clamp) >= 0.9`,
  `retain2` has no added contig beyond the clamp multiset; and every added
  contig on any dense or mixture case has truth support at least 0.5 and
  is independently supported as defined above.
- **R (repair)**: let `Rset` be the dense seeds with `T(clamp) < 0.9`. A
  seed in `Rset` is *repaired* iff `T(retain2) >= 0.9`,
  `T(retain2) >= T(clamp) + 0.05`, and its added contigs satisfy B.
- **A (amplification control)**: on the six mixture seeds, every added
  contig versus clamp is independently supported by the mixture definition
  (independent-stratum molecules dominate). If `retain2` adds no contig on
  mixture, A holds and is recorded as inert.

An *added contig* is a contig in the fixed arm whose canonical sequence is
not present in the baseline arm multiset.

## Binding verdict (first applicable)

- **INVALID** if any V fails.
- **REGRESSION-FAILS** if S fails.
- **BURDEN-FAILS** if B fails.
- **AMPLIFICATION-FAILS** if A fails.
- **INCONCLUSIVE-NO-TRUNCATION** if `Rset` is empty.
- **REPAIR-OBSERVED** if at least one seed in `Rset` is repaired (report
  `k/|Rset|`).
- **REPAIR-NOT-OBSERVED** otherwise.

A verdict is native-only synthetic evidence for a default-off
experiment; it is not integration, enablement or a MiCall claim. A
failure is recorded, not rescued.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `retain2` is byte-identical to `clamp` on most dense seeds (the
  prior is 36/36 fresh dense seeds across v16/v19/v20), so H0 has a strong
  prior; the 96-seed panel is sized to observe the rare truncation event.
- **P3**: if clamp truncations occur, at least one is repaired (the 25131
  mechanism is real), but not necessarily all (25146 was not).
- **P4**: mixture `retain2` equals `clamp` or any added contig passes A.

## Stop rule

Exactly the 311 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, pool, cap, binary or arm, no
retry, no second determinism repeat, no post hoc exclusion, no threshold
change. A host kill is resumed only by the declared rule; three kills stop
the experiment as blocked. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length for dense cases, one
pair depth, a single fresh dense panel and six mixture cases. Exact UMI
equality is the declared molecule identity; matching is a structural
count, not proof of fragment truth. The 25131 analysis is a read-only re-read
of sealed v18/v19 bytes (v19 is INVALID for a gate defect v20 corrected)
and cannot establish fresh performance. The clamp/off/on64 baselines involve
the disclosed source drift from `84611ff`; v21's own arms have no source
drift because all three binaries come from `8c701a65`. This experiment
makes no MiCall, physical, RAM, timing, qualification, Psi, admission,
promotion or enablement claim. The feature stays default-off; nothing is
enabled or integrated.
