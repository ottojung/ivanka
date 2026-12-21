# Predeclaration v19: assigned-denominator repair of blanket-clamp truncations

Written and hashed BEFORE any v19 case is generated and BEFORE any v19
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary builds and
read-only analysis of surviving sealed artifacts ran or may run after this
hash. The cases, seeds, arms, binaries, observables, validity gates, decision
rule and stop rule below may not change after this hash. Any change requires
a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `ZeDoXkMmIkS9LedYexAbLq-granted`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer host-placement
  direction was found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/ZeDoX-x0Ksvf-pcr-jackpot-20261221/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-assigned-repair-v19-20261221`.

## Recovery-first: what is read, not repeated

- v18 is sealed and its verdict is quoted, not reinterpreted:
  `REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR` (48 fresh dense seeds;
  cap-64 exact empty e=4/48 on 25112/25125/25139/25145; clamp restored h=4/4
  with g=0 new catastrophes; mean delta T over the 44 non-empty seeds
  -0.01275 < -0.005 because of the 25131 -0.32037 and 25146 -0.13163
  regressions). Its artifact is
  `/tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221/evidence`
  (SEAL.sha256 sha256 `36a697c4`, REPORT.md `30cd5c63`, case-manifests.json
  `1bc95609`, branch `work/x0Ksvf-reject-clamp-v18-20261221` at `48f7a902`).
  The three reused clamp FASTAs were re-verified against that SEAL before
  this hash (`sha256sum -c` OK for clamp-s25112, clamp-s25131, clamp-s25146).
- Zero v1-v18 cases, lines or arms are rerun. The three reused cases are
  copied READ-ONLY and only a NEW `retain2` arm runs on them.
- v11's `CANDIDATE-FAILS-NO-ATTRIBUTION`, v12's `RELIEF-CAP-INVARIANT`,
  v13/v14's INVALID outcomes, v15/v16's GO, the integrated NO-GO and v17's
  `V6-EMPTY-REPLICATED` are context, not reinterpreted.
- Earlier x0Ksvf coordinate-gate lines (Dec 12-15, recorded only in pushed
  branches during the board outage) established `GO-M-EXT`: the extension
  coordinate gate dominates dense cap-64 truth loss. This experiment does
  not re-ask that gate question; it asks whether the assigned-denominator
  supplementary rule repairs the *output truncation* that the relief family
  produces.

## Why this is not a repeat

- v16 tested `retain2` on the deterministically regenerated 24415 case and
  six fresh dense seeds; it never ran on 25131, 25146 or 25112, the cases
  where v18 measured the blanket-clamp regressions that failed
  non-inferiority.
- v18 tested `clamp` versus `on64` rejection; it did not test
  `umi-independent-assigned-denominator-experiment`.
- v12 tested cap values on 24415; v13 tested the anchored extension gate;
  v14 tested the placed-boundary rule alone; the integrated campaign tested
  assigned-denominator against the champion on the canonical cohort (NO-GO,
  inert on all 16 PCR cases and -43.33 hybrid on equal_strains-s014). None of
  those runs covers this question on these cases.
- No new Rust source is introduced by this experiment. The feature already
  exists at `ca8be3b1` and is default-off.

## Hypothesis

v18's clamp arm emits, on 25131 and 25146, a single contig that is a
truncated subset of the contig the reject arm emits (25131: 6576 nt,
T 0.67912, reverse-complement-contained in the 10148-nt on64 contig; 25146:
8410 nt, T 0.86785, prefix of the 9681-nt on64 contig), while every emitted
contig is fully truth-supported. v12/v15 showed the same shape on 24415: relief
splits the path into two disjoint components, the denser primary is selected
and the supplementary component is dropped; the assigned-denominator rule made
the supplementary path reachable there and appended the missing component.

- **H1 (repair)**: the 25131 and 25146 losses are the same supplementary-
  component truncation, so `retain2` appends the missing truth-supported
  component and raises T to at least 0.9 on both cases.
- **H0 (path exchange)**: they are a different selection exchange with no
  supplementary eligible component, so `retain2` is byte-identical to the
  sealed clamp output and T is unchanged.

H1 and H0 are distinguished by the declared arms; the fresh dense panel
measures whether the rule adds burden when no truncation occurs.

## Mechanism and code delta (default-off, existing)

`umi-independent-assigned-denominator-experiment` (Cargo feature at
`ca8be3b1`, implies `umi-independent-placed-boundary-experiment`, which
implies nothing else) changes exactly two denominators on the supplementary
path:

1. `choice::primary_supported`: the 15% support share of the already emitted
   primary is computed over masks assigned to some component (`mask != 0`)
   instead of over all distinct pair identities.
2. The placed-boundary supplementary boundary uses the same assigned-pair
   denominator, keeping the inherited 100-observation floor and the existing
   near-boundary rule.

Grouping, the two-molecule/two-coordinate pairing requirement, cap value 64,
seed and extension cap tests, ranking order, thresholds, CLI and output
format are unchanged. Feature off is byte-for-byte the ordinary path. The
feature stays default-off; nothing is enabled, merged or integrated.

## Base and the meaning of "current main"

- `origin/main` fetched before this hash: `d3690de3`. AGENTS.md
  `d2e35146` and `docs/intents/021-alignment-ram-qualification.md`
  `9205af50` were read there; intents 024 and 025 were read too.
- The UMI/cap features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf experiment line, which diverged from main at `d3fb50a5`.
- Experiment base: `98035bd8`, the pushed v16 tip
  (`work/x0Ksvf-selfcontained-v16-20261220`) on the v15 feature
  `ca8be3b1`; its assembler source derives from the sealed `84611ff` line.
  Nothing is merged or enabled.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts,
generated under one fresh data root owned by this agent.

- **Fresh dense jackpot**: seeds `25200 25201 25202 25203 25204 25205 25206
  25207 25208 25209 25210 25211`, `("pcr_jackpot", seed, 40000)`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520`.
- **No-UMI control**: seed `25212`, `("pcr_jackpot", 25212, 2000)`, no UMI
  arguments.
- **Diagnostics (reused, read-only, new `retain2` arm only)**: v18 cases
  `pcr_jackpot-jackpot-m520-s25131`, `...-s25146` and `...-s25112`, copied
  from the v18 data root after verifying all four sealed manifest digests
  (R1/R2 reads and hidden truth) per case. Their sealed clamp FASTAs are the
  baselines, verified against the v18 SEAL.

Freshness: a word-boundary search for the thirteen fresh seed numbers found
zero hits in the board issue text, in `PREDECLARATION*`/`*.md` files under
`/workspace` and `/tmp/opencode`, in case directory names (as a
`[-_]s?SEED[-_.]` token), and in `origin/main`. Case manifests are
snapshotted and every read digest is verified before any arm. Hidden truth and
molecule labels are never assembler inputs.

## Source and binaries (pinned)

Four release binaries built from the exact `98035bd8` source tree with a
registered per-agent `CARGO_TARGET_DIR` outside the repository,
`CARGO_INCREMENTAL=0`, `--locked`, and no source edit:

| binary | cargo features | sha256 |
|---|---|---|
| `off` | none | `565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7` |
| `on64` | `umi-multimolecule-strand-experiment` | `27d0c488a975a579c9f7ab518aff0166c37be2831e94405a51076ec6c71d67b7` |
| `clamp` | `umi-copy-clamp` | `1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32` |
| `retain2` | `umi-copy-clamp`,`umi-independent-assigned-denominator-experiment` | `678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57` |

The `off`, `clamp` and `retain2` digests exactly reproduce the v16 handoff's
recorded values (`565e80d2`, `1054dc3d`, `678176c9`), independently
corroborating build reproducibility; `on64` was not recorded by v16. These
binaries are not byte-identical to the v17/v18 `84611ff` builds because the
branch carries additional default-off feature modules; the default path is
covered by the repository's default-off equivalence tests. Every invocation
is exactly `--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an
empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE`
0, a 900 s wall timeout and no retries. The assembler receives no truth,
label, seed, molecule count, cap or gate argument. Native local arms: no
benchmark worker, grant or global STOP is used or minted.

## Arms (exactly 56 unique records, no retry)

- **Fresh dense 25200-25211 (48)**: each seed x `off`, `on64`, `clamp`,
  `retain2`.
- **Determinism repeat (1)**: `retain2-r-s25200`.
- **No-UMI 25212 (4)**: `off`, `on64`, `clamp`, `retain2`.
- **Diagnostics (3)**: `retain2` on 25131, 25146 and 25112 only.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is written
after each arm. On a host kill only digest-verified completed records are
skipped when the identical command is relaunched; after three kills the
experiment stops as blocked.

## Sealing and scoring

After all 56 records every produced FASTA is hashed into `SEAL.sha256`, and
the seal is verified before any hidden truth is opened. Truth is then opened
post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`): `T = truth31_union_recovery`
plus score, alignment fraction, contig count and longest contig. Per-contig
sha256 is recorded in output order. Diagnostic clamp baselines come from the
sealed v18 FASTAs, re-scored with the same canonical scorer; their recorded T
values are 25131 0.67912, 25146 0.86785, 25112 0.99646 (v18 REPORT, five
decimals).

For the burden check, each fixed-arm contig beyond its baseline contig count
is an *added* contig; its truth support is the fraction of its canonical
31-mers that occur in the case truth (evaluation only, never an assembler
input).

## Validity gate V (all must hold)

- **V0** all 56 declared labels present exactly once, every record rc 0 with
  a stderr log, and `SEAL.sha256` verifies over every produced FASTA before
  truth is opened; the four binaries match the pinned digests above.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** `retain2-r-s25200` == `retain2-s25200` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi`, `on64-noumi`, `clamp-noumi`
  and `retain2-noumi` are pairwise byte-identical; the common digest is the
  fresh case's own and is NEVER compared to a cross-case constant.
- **V4** informative baseline: `T(off) >= 0.5` on all twelve fresh dense
  seeds.
- **V5** reused sealed context: every copied diagnostic case matches the
  four sealed v18 manifest digests, and each sealed clamp FASTA matches its
  v18 SEAL entry and re-scores to the recorded T within 1e-4.
- **V6** wiring: on every fresh dense seed the `retain2` contigs are a
  prefix-extension of the `clamp` contigs (per-contig sequence sha256, in
  order). On each diagnostic, `retain2` is a prefix-extension of the sealed
  clamp contig list.
- **V7** bounded honest burden: for every case, `contig_count(retain2) <=
  contig_count(baseline) + 1`, and every added contig has truth support at
  least 0.5.

If V fails the verdict is **INVALID** with the named failing gate and no
repair claim is made.

## Binding decision rule (fixed above)

- **R1 (repair 25131)**: `T(retain2,25131) >= 0.9` AND
  `T(retain2,25131) >= T(clamp,25131) + 0.05`.
- **R2 (repair 25146)**: the same two conditions on 25146.
- **S (fresh safety)**: for every fresh dense seed,
  `T(retain2) >= T(clamp) - 0.005`; and if `T(clamp) >= 0.9` then
  `T(retain2) >= 0.9`.
- **B (burden)**: V7 holds.

Verdict, first applicable: **INVALID**; **REGRESSION-FAILS** if not
(S and B); **REPAIR-GO** if R1 and R2; **REPAIR-PARTIAL** if exactly one of
R1, R2; **REPAIR-NOT-SUPPORTED** if neither. A REPAIR-GO is native-only
synthetic evidence for a default-off experiment; it is not integration,
enablement or a MiCall claim. A failure is recorded, not rescued.

## Predictions recorded before the run

- **P1**: V holds, including V5.
- **P2**: `retain2` is byte-identical to `clamp` on all twelve fresh dense
  seeds (as v16 saw on six), so S and B hold trivially there.
- **P3**: at least one of R1/R2 holds; whether the appended component reaches
  T >= 0.9 is uncertain. H0 is a real possibility.
- **P4**: on 25112 (formerly empty) `retain2` adds no contig or one
  truth-supported contig.

## Stop rule

Exactly the 56 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, cap, binary, arm or retry, no
second determinism repeat, no post hoc exclusion, no threshold change. A host
kill is resumed only by the declared rule; three kills stop the experiment as
blocked. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth and a
small diagnostic set. Exact UMI equality is the declared molecule identity;
matching is a structural count, not proof of fragment truth. The v18 clamp
baseline was built from the `84611ff` tree while this experiment's binaries
come from `98035bd8`; that source drift is default-off feature code, and the
fresh-seed wiring is same-source, but a diagnostic recovery cannot by itself
exclude a source-drift contribution (disclosed, not claimed away). This
experiment makes no MiCall, physical, RAM, timing, qualification, Psi,
admission, promotion or enablement claim. The feature stays default-off;
nothing is enabled or integrated.
