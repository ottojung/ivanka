# Predeclaration v20: orientation-canonical wiring gate and separate H0/burden acceptability

Written and hashed BEFORE any v20 case is generated and BEFORE any v20
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary
verification and read-only analysis of surviving sealed artifacts ran or
may run after this hash. The cases, seeds, arms, binaries, observables,
validity gates, decision rule and stop rule below may not change after
this hash. Any change requires a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `DvxkOUgvHig1MDwRsun7v8-shoes` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; there is no
  exclusive-host restriction and no newer host-placement direction was
  found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/DvxkOU-x0Ksvf-canonical-wiring-v20-20261221/ivanka`; no
  shared checkout is edited.
- Work branch: `work/x0Ksvf-canonical-wiring-v20-20261221`, started at the
  pushed v19 tip `09573ef4`.

## Recovery-first: what is read, not repeated

- The preceding v19 terminal handoff is read. Its artifact
  `/tmp/opencode/ZeDoX-x0Ksvf-pcr-jackpot-20261221/evidence` was verified
  read-only BEFORE this hash: the bundle `SHA256SUMS` (sha256
  `8f20fe82...`) verifies over all 128 files (`sha256sum -c` rc 0); the
  `out/SEAL.sha256` (`e47b415f...`) verifies 56/56 entries from `out/`;
  `out/summary.json` is `70c64638...`; `out/runs.jsonl` is `a06f557c...`
  with 56 unique rc 0 records; `verify-v19.json` is `9691d77b...`, verdict
  INVALID with exactly one problem (`diagnostic 25131: retain2 not
  prefix-extension`).
- Zero v1-v19 cases, lines or arms are rerun. The three new diagnostics
  `25125`, `25139`, `25145` run only a NEW `retain2` arm, which never ran
  on them. The sealed v19 diagnostic outputs are re-read READ-ONLY and
  never re-executed.
- The v18 sealed clamp baselines are read from
  `/tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221/evidence`, whose
  `out/SEAL.sha256` (sha256 `36a697c4...`) verifies 249/249 entries from
  `out/` (verified read-only before this hash). Its binding verdict
  `REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR` is quoted, not
  reinterpreted.
- v11-v17, the earlier x0Ksvf coordinate-gate line and the integrated
  campaign are context, not reinterpreted.

## Why this is not a repeat

- v19 was INVALID because its V6 wiring gate compared RAW per-contig
  sequence digests. On 25131 the `retain2` output's first contig is the
  exact reverse complement of the sealed v18 clamp contig (same 6576-nt
  sequence, opposite orientation, raw digests `90ab5049` vs `227f31f4`),
  followed by one 2948-nt truth-supported contig. v20 changes only the
  comparison to an orientation-canonical one and does NOT rerun that case.
- v20 asks questions no earlier experiment predeclared: (1) does the
  corrected canonical gate pass the exact v19 failure? (2) is H0 on 25146
  the accepted mechanism? (3) does `retain2` preserve clamp on the three
  exact-empty diagnostics it never ran on?
- The fresh dense block `25300-25311` and the no-UMI seed `25312` are new:
  no case, arm, line or predeclaration of them exists (freshness below).

## Hypothesis

- **H1 (repair)**: the 25131/25146 losses are supplementary-component
  truncations, so `retain2` appends the missing truth-supported component
  and raises T to at least 0.9. v19 observed this descriptively on 25131
  (T 0.67912 -> 0.98184) but its verdict is INVALID, so v20 makes NO
  repair claim from it; that observation is sealed-descriptive only.
- **H0 (path exchange)**: 25146's truncation is a different selection
  exchange with no supplementary eligible component, so `retain2` equals
  clamp and T is unchanged. v20 tests this exactly on sealed bytes and
  accepts it as the mechanism only under the predeclared equality test.
- **H2 (preservation)**: on the three clamp-restored exact empties
  (25125, 25139, 25145) `retain2` preserves clamp's restoration.

## Mechanism and code delta (default-off, existing)

`umi-independent-assigned-denominator-experiment` (Cargo feature, existing
at `ca8be3b1`, implies `umi-independent-placed-boundary-experiment`) changes
exactly two denominators on the supplementary path:

1. `choice::primary_supported`: the 15% support share of the emitted
   primary is computed over masks assigned to some component (`mask != 0`)
   instead of over all distinct pair identities.
2. The placed-boundary supplementary boundary uses the same assigned-pair
   denominator, keeping the inherited 100-observation floor and the
   existing near-boundary rule.

Grouping, the two-molecule/two-coordinate pairing requirement, cap value
64, seed and extension cap tests, ranking order, thresholds, CLI and output
format are unchanged. Feature off is byte-for-byte the ordinary path. v20
introduces NO Rust source change: the only new code is Python experiment
code (runner, verifier, focused tests). The feature stays default-off;
nothing is enabled, merged or integrated.

## Base and the meaning of "current main"

- `origin/main` fetched before this hash: `26f83eba`. `AGENTS.md`
  `d2e35146` and `docs/intents/021-alignment-ram-qualification.md`
  `9205af50` were read there (unchanged from the v19 reading); intents 024
  and 025 are context.
- The UMI/cap features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf experiment line, which diverged from main at `d3fb50a5`.
- Experiment base: `98035bd8` (the pushed v16 tip), reached through the
  pushed v19 tip `09573ef4` (v19 was based on `98035bd8`).

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts,
generated under one fresh data root owned by this agent.

- **Fresh dense jackpot**: seeds `25300 25301 25302 25303 25304 25305 25306
  25307 25308 25309 25310 25311`, `("pcr_jackpot", seed, 40000)`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`, `umi_molecules=520`.
- **No-UMI control**: seed `25312`, `("pcr_jackpot", 25312, 2000)`, no UMI
  arguments.
- **New diagnostics (new `retain2` arm only)**: v18 cases
  `pcr_jackpot-jackpot-m520-s25125`, `...-s25139`, `...-s25145`, copied
  READ-ONLY from the v18 data root after verifying all four sealed manifest
  digests (R1/R2 reads and hidden truth) per case. Their sealed clamp FASTAs
  are the baselines, verified against the v18 SEAL.
- **Sealed re-evaluation (no arm at all)**: v19 `retain2` FASTAs on 25131,
  25146, 25112 against the v18 sealed clamp FASTAs, verified against the
  v19 `out/SEAL.sha256` and the v18 `out/SEAL.sha256`.

Freshness, BEFORE this hash: a word-boundary search for the thirteen seed
numbers found zero hits in the board issue text (all fetched pages,
newest page first, through 2026-12-21T22:36Z), zero hits in `*.md` files
under `/workspace` and `/tmp/opencode`, zero hits in case directory names
as a `[-_]s?SEED[-_.]` token (all text files, both roots), and zero hits in
`origin/main` (`git grep`). JSON seed fields matched only a 19-digit RNG
seed `2530879151096121791` inside quality-profile metadata of three
unrelated `complex_mixture` manifests, which is not a case seed. Rare bare
numeric occurrences were inspected and are not seed usages (adapter count
25304, lease-journal line count 25305, HXB2 reference coordinate 25312).
Case manifests are snapshotted and every read digest is verified before
any arm. Hidden truth and molecule labels are never assembler inputs.

## Source and binaries (pinned)

Four release binaries built from the exact `98035bd8` source tree (v19's
sealed builds, reused read-only after verifying the v19 bundle; no rebuild
and no source edit), with a registered per-agent `CARGO_TARGET_DIR` outside
the repository, `CARGO_INCREMENTAL=0`, `--locked`:

| binary | cargo features | sha256 |
|---|---|---|
| `off` | none | `565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7` |
| `on64` | `umi-multimolecule-strand-experiment` | `27d0c488a975a579c9f7ab518aff0166c37be2831e94405a51076ec6c71d67b7` |
| `clamp` | `umi-copy-clamp` | `1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32` |
| `retain2` | `umi-copy-clamp`,`umi-independent-assigned-denominator-experiment` | `678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57` |

Every invocation is exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz
--output OUT` with an empty child environment, `RLIMIT_AS` 4e9,
`RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a 900 s wall timeout and no retries.
The assembler receives no truth, label, seed, molecule count, cap or gate
argument. Native local arms: no benchmark worker, grant or global STOP is
used or minted.

## Arms (exactly 56 unique records, no retry)

- **Fresh dense 25300-25311 (48)**: each seed x `off`, `on64`, `clamp`,
  `retain2`.
- **Determinism repeat (1)**: `retain2-r-s25300`.
- **No-UMI 25312 (4)**: `off`, `on64`, `clamp`, `retain2`.
- **New diagnostics (3)**: `retain2` on 25125, 25139 and 25145 only.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked.

## Sealing and scoring

After all 56 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`): `T =
truth31_union_recovery` plus score, alignment fraction, contig count and
longest contig. Per-contig sequence sha256 is recorded in output order.

Diagnostic clamp baselines come from the sealed v18 FASTAs, re-scored with
the same canonical scorer. Their five-decimal anchors are: 25125 0.99627,
25139 0.98373, 25145 0.99106 (they agree with the v18 REPORT). The sealed
v19 re-evaluation anchors are: 25131 clamp 0.67912 / retain2 0.98184;
25146 both 0.86785; 25112 both 0.99646.

For the burden check, each fixed-arm contig beyond its baseline contig
count is an *added* contig; its truth support is the fraction of its
canonical 31-mers that occur in the case truth (evaluation only, never an
assembler input).

## Validity gate V (all must hold)

- **V0** all 56 declared labels present exactly once, every record rc 0
  with a stderr log, and `SEAL.sha256` verifies over every produced FASTA
  before truth is opened; the four binaries match the pinned digests.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** `retain2-r-s25300` == `retain2-s25300` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi`, `on64-noumi`,
  `clamp-noumi` and `retain2-noumi` are pairwise byte-identical; the common
  digest is the fresh case's own and is NEVER compared to a cross-case
  constant.
- **V4** informative baseline: `T(off) >= 0.5` on all twelve fresh dense
  seeds.
- **V5** reused sealed context: (i) every copied diagnostic case
  (25125/25139/25145) matches the four sealed v18 manifest digests;
  (ii) each sealed v18 clamp FASTA matches its v18 SEAL entry and
  re-scores to the anchor above within 1e-4; (iii) each sealed v19
  `retain2` FASTA matches the v19 `out/SEAL.sha256` AND the v19 bundle
  `SHA256SUMS`, its case matches the sealed v18 manifest, and the paired
  v18 clamp FASTA matches the v18 SEAL and re-scores to its anchor within
  1e-4.
- **V6 (wiring, orientation-canonical)**: for a baseline contig list `B`
  and a fixed contig list `F` in output order, contig `i` passes iff
  `len(F) > i` and (`B[i]` is a prefix of `F[i]` or `B[i]` is a prefix of
  `revcomp(F[i])`). V6 holds iff every baseline contig passes in order.
  Applied to every fresh dense seed (`clamp` vs `retain2`), every new
  diagnostic (sealed v18 clamp vs `retain2`) and every sealed v19
  re-evaluation (sealed v18 clamp vs sealed v19 `retain2`). This is the
  ONLY change from v19's V6, which required raw sequence equality of the
  fixed prefix; the v19 failure on 25131 is exactly the orientation case.
- **V7** bounded honest burden: for every case with a fixed arm (fresh
  dense, new diagnostics, sealed re-evaluation), `contig_count(fixed) <=
  contig_count(baseline) + 1`, and every added contig has truth support at
  least 0.5.

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Conditions (separately predeclared)

Each condition is declared BEFORE the run; none may be reinterpreted
after it.

- **S (fresh safety)**: for every fresh dense seed,
  `T(retain2) >= T(clamp) - 0.005`; and if `T(clamp) >= 0.9` then
  `T(retain2) >= 0.9`.
- **B (fresh-seed burden is ACCEPTABLE)**: V7 holds on all fresh seeds,
  AND at most 2 of the 12 fresh seeds show an added contig, AND
  `mean(T(retain2) - T(clamp)) >= -0.001`. I declare B ACCEPTABLE for a
  default-off experiment only under all three; more than two burdened
  seeds or a larger mean loss is NOT acceptable even if each individual
  seed stays inside S.
- **D (new diagnostics preserved)**: for each of 25125/25139/25145,
  `T(retain2) >= T(clamp) - 0.005`; and if `T(clamp) >= 0.9` then
  `T(retain2) >= 0.9`.
- **H0-46 (H0 on 25146 is ACCEPTABLE)**: I declare H0 ACCEPTABLE as the
  mechanism for 25146 iff, from sealed bytes only, the v19 `retain2`
  contig list is canonically identical to the v18 clamp contig list
  (same count, pairwise equal up to reverse complement) AND
  `|T(retain2) - T(clamp)| <= 1e-9`. If the output changed but the repair
  threshold R2 is not reached, H0 is NOT accepted and the case is
  reported UNEXPLAINED; it is not rescued.

## Binding verdict (first applicable)

- **INVALID** if any V fails.
- **REGRESSION-FAILS** if not (S and B and D).
- **H0-CONFIRMED-46** if H0-46 holds.
- **H0-REJECTED-46** otherwise.

The sealed v19 repair observation on 25131 (T 0.98184 >= 0.9 and
>= 0.67912 + 0.05) is reported DESCRIPTIVE ONLY and is never part of the
verdict: v19 is INVALID and its rule says it is not rescued. A verdict is
native-only synthetic evidence for a default-off experiment; it is not
integration, enablement or a MiCall claim. A failure is recorded, not
rescued.

## Predictions recorded before the run

- **P1**: V holds, including V5 and canonical V6; the v19 25131 raw-
  orientation failure is a false positive of the old gate.
- **P2**: `retain2` is byte-identical to `clamp` on all twelve fresh dense
  seeds (as v19 saw 12/12 and v16 6/6), so S and B hold trivially.
- **P3**: H0-46 is confirmed from sealed data (v19 reported no change on
  25146); it must still pass the predeclared canonical equality test.
- **P4**: on 25125/25139/25145 `retain2` equals clamp (clamp already
  restored them), so D holds.

## Stop rule

Exactly the 56 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, cap, binary or arm, no retry,
no second determinism repeat, no post hoc exclusion, no threshold change.
A host kill is resumed only by the declared rule; three kills stop the
experiment as blocked. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, a
small diagnostic set and a single fresh panel. Exact UMI equality is the
declared molecule identity; matching is a structural count, not proof of
fragment truth. The v18 clamp baselines were built from the `84611ff`
tree while this experiment's binaries come from `98035bd8`; that source
drift is default-off feature code, disclosed and NOT claimed away. The
H0-46 and 25131 re-evaluations are read-only re-reads of sealed v19 bytes
(an INVALID bundle whose invalidity was the gate defect v20 corrects) and
cannot establish fresh performance. This experiment makes no MiCall,
physical, RAM, timing, qualification, Psi, admission, promotion or
enablement claim. The feature stays default-off; nothing is enabled or
integrated.
