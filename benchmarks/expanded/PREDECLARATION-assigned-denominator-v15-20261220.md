# Predeclaration v15: assigned-pair denominators on the supplementary path

Written and hashed BEFORE any v15 case is generated and BEFORE any v15
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary builds and
read-only analysis of the sealed v9-v14 bundles may run after this hash. The
cases, seeds, arms, binaries, observables, validity gates, GO rule and stop
rule below may not change after this hash. Any change requires a new
predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `SYYVlJr22YVwtDVLtKagyk-undertook`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer host-placement
  direction was found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone:
  `/workspace/SYYVlJr22-x0Ksvf-relief-fix-20261220/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-relief-fix-20261220`.

## Recovery-first (sealed context, not rerun)

- v13 evidence `SHA256SUMS` sha256 `98216e8f...` (97/97 rc 0) and v14
  evidence `SHA256SUMS` sha256 `e7ca076c...` (77/77 rc 0) are sealed. v11
  (314/314) and v12 (204/204) were verified read-only earlier. Zero v9-v14
  arms are rerun.
- v12 established RELIEF-CAP-INVARIANT: relief splits 24415 into the
  1678-nt component at truth `[21,1699)` and the 7895-nt component at
  `[1738,9633)`; their union covers 99.24% of the full contig's 31-mers.
- v13 (anchor) was INVALID under its V4 and descriptively refuted
  (24415 T 0.15444, six components, 1516-nt primary).
- v14 (placed boundary alone) was INVALID under its V6: `retain` was
  byte-identical to `clamp` on all 32 arms. The sealed 24415 log shows why:
  `choice::primary_supported` still divides by every distinct pair identity
  (411/10156 = 4% < 15%), so `single::choose` and `single::supplement` are
  never reached, and `choice::replace` needs three eligible components while
  exactly two exist. v14's predeclaration and rule are not reinterpreted.
- v11's binding verdict CANDIDATE-FAILS-NO-ATTRIBUTION on 24415 is not
  reinterpreted.

## Defect and hypothesis

The supplementary-component path is guarded by two independent uses of the
all-identities denominator: the primary-support branch and the boundary test
for the supplementary component. On 24415 only 500 of 10156 distinct pair
identities are placeable, so both decisions are dominated by unplaceable
pairs even though 89/500 (17.8%) of the assigned pairs are exclusive to the
1678-nt component and `near_boundary(89, 500)` is true.

**H-C (assigned denominators)**: both decisions should be conditioned on the
pairs actually assigned to a component. Keep the inherited absolute sample
floor of 100 observations and the existing 15% primary and `near_boundary`
supplementary criteria. Unplaceable pairs carry no component information.

New feature `umi-independent-assigned-denominator-experiment`, which implies
`umi-independent-placed-boundary-experiment` (v14's feature, unchanged):
`primary_supported` divides by the nonzero masks instead of all masks, and
the supplementary boundary uses assigned pairs. With the feature off the
source is byte-for-byte unchanged. No other ranking rule changes.

## Base and the meaning of "current main"

- `origin/main` is `b8b3c859e8dbc1f58fa7a298b440a22ef428ae4e` (re-confirmed
  with `git ls-remote` in the v14 work). AGENTS.md
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  Intent 021
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The UMI features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf line, which diverged from main at `d3fb50a5...`.
- Experiment base: `ca8be3b1`, this branch's commit adding the default-off
  assigned-denominator feature on top of `5359cdb9`. Its AGENTS.md is
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`.
  Nothing is merged or enabled.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts.

- **Fresh dense jackpot**: seeds `24800 24801 24802 24803 24804 24805`,
  `("pcr_jackpot", seed, 40000)`, `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520`.
- **Fresh independent-dense positive**: seed `24810`,
  `("pcr_jackpot", 24810, 40000)`, `umi_pool="independent"`,
  `umi_molecules=520`.
- **Fresh independent-wide positive**: seed `24811`,
  `("pcr_jackpot", 24811, 40000)`, `umi_pool="independent"`,
  `umi_molecules=2000`.
- **Fresh mixture control**: seed `24820`,
  `("pcr_jackpot", 24820, 12441)`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **No-UMI control**: seed `24821`, `("pcr_jackpot", 24821, 2000)`.
- **Diagnostic 24415 (reused, not fresh)**: the sealed v11 case
  `pcr_jackpot-jackpot-m520-s24415` read from the v11 data root. R1
  `c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858`,
  R2 `e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9`.
  Only the new `retain2` arm runs on it; sealed arms are not rerun.
- Freshness: no `PREDECLARATION*` file under `/workspace` or
  `/tmp/opencode` contains any of the ten fresh seeds (word-boundary
  search), no case directory is named with them, and `origin/main` has no
  occurrence. Case manifests are snapshotted and every read digest is
  verified before any arm. Hidden truth and molecule labels are never
  assembler inputs.

## Source and binaries

Base source `ca8be3b1`; every feature is default-off. Three release
binaries are built from this exact tree with `CARGO_TARGET_DIR` outside the
repository and `CARGO_INCREMENTAL=0`:

| binary | cargo features |
|---|---|
| `off` | none |
| `clamp` | `umi-copy-clamp` |
| `retain2` | `umi-copy-clamp`,`umi-independent-assigned-denominator-experiment` |

Binary sha256 digests are recorded after the build in `COMMANDS.txt` and
`REPORT.md`; this document fixes feature sets, not the not-yet-known
digests. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a
900 s wall timeout and no retries. The assembler receives no truth, label,
seed, molecule count, cap or gate argument. These are native local arms:
no benchmark worker, grant or global STOP is used or minted.

## Arms (32 unique records, no retry)

- **Fresh dense 24800-24805 (18)**: each seed x `off`, `clamp`, `retain2`.
- **Determinism repeat (1)**: `retain2` on 24800 again as `retain2-r`.
- **Independent-dense 24810 (3)**: `off`, `clamp`, `retain2`.
- **Independent-wide 24811 (3)**: `off`, `clamp`, `retain2`.
- **Mixture 24820 (3)**: `off`, `clamp`, `retain2`.
- **No-UMI 24821 (3)**: `off`, `clamp`, `retain2`.
- **Diagnostic 24415 (1)**: `retain2`.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked.

## Sealing and scoring

After all 32 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`). Per arm: score `S`,
alignment fraction, contig count, longest contig,
`T = truth31_union_recovery`, per-contig sha256, output sha256, rc.

For the burden check, each `retain2` contig beyond the `clamp` contig count
is an *added* contig; its truth support is the fraction of its canonical
31-mers that occur in the case truth (evaluation only, never an assembler
input).

## Validity gate V (all must hold)

- **V0** all 32 declared labels present exactly once, every record rc 0
  with a stderr log.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** determinism: `retain2-r-s24800` == `retain2-s24800`.
- **V3** no-UMI mutual identity: `off-noumi`, `clamp-noumi` and
  `retain2-noumi` are pairwise byte-identical; the common digest is the
  fresh case's own and is NEVER compared to a cross-case constant.
- **V4** informative baselines: `T(off) >= 0.5` on all six fresh dense
  seeds and on the mixture; `T(clamp) >= 0.5` on 24810 and 24811.
- **V5** diagnostic reads: the 24415 R1/R2 digests match the sealed v11
  case-manifests.
- **V6** retain2 wiring: on 24415 `retain2` emits exactly two contigs, its
  first contig sha256 equals the sealed `clamp` FASTA sha256
  `33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664`,
  and its second contig has truth support at least 0.5. On every other case
  where both arms are rc 0, the `retain2` contigs are a prefix-extension of
  the `clamp` contigs.
- **V7** sealed-context re-derivation: re-scoring the sealed v11 24415
  `off` and `clamp` FASTAs reproduces 0.9962585741010185 and
  0.817397630430264 within 1e-5.

If V fails the verdict is **INVALID** with the named failing gate and no
fix claim is made.

## Binding GO rule (fixed above)

- **G1 diagnostic recovery**: `T(retain2,24415) >= 0.9` AND
  `T(retain2,24415) >= T(clamp,24415) + 0.05` (sealed clamp
  0.817397630430264).
- **G2 no dense regression**: for every s in 24800-24805,
  `T(retain2,s) >= T(clamp,s) - 0.005`, and if `T(clamp,s) >= 0.9` then
  `T(retain2,s) >= 0.9`.
- **G3 positive controls**: on 24810 and 24811,
  `T(retain2) >= 0.9` and `T(retain2) >= T(clamp) - 0.01`.
- **G4 mixture**: `T(retain2,24820) >= T(off,24820) - 0.005`.
- **G5 bounded honest burden**: for every case,
  `contig_count(retain2) <= contig_count(clamp) + 1`, and every added
  contig has truth support at least 0.5.

**GO** iff V holds and G1-G5 all hold. Otherwise the verdict is **NO-GO**
with the named failing condition(s). A GO is native-only synthetic evidence
for a default-off experiment; it is not integration, enablement or a MiCall
claim. A NO-GO is recorded, not rescued.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `T(retain2,24415) >= 0.9`; the 1678-nt component is appended to
  the sealed 7895-nt primary.
- **P3**: `retain2` adds exactly one contig on 24415 and changes no primary.
- **P4**: on the six fresh dense seeds `retain2` adds at most one contig on
  at most two seeds; G2 and G5 hold.
- **P5**: on 24810 and 24811 every group is single-copy, so `retain2` and
  `clamp` are byte-identical and G3 holds trivially.

## Stop rule

Exactly the declared cases and 32 records: no early stop, no seed shopping
or replacement, no extra seed, pool, cap value, binary or arm, no retry of a
failed arm, no threshold change. If V fails or the verdict is NO-GO, record
the exact outcome and stop; the experiment is not widened to rescue a
claim, and no fourth attempt on this line is predeclared. If GO, any
combination with `umi-copy-independent`, any production integration and any
MiCall panel need a new predeclaration.

## Limits

Native-only synthetic evidence on one HXB2-derived truth per case, one
insert length and two pair depths. Exact UMI equality is the declared
molecule identity, bounded by the existing collision/error pools. Copy
counts are structural counts, not proof of fragment truth. The diagnostic
24415 case was selected after v11 data, so it is characterization, not an
unbiased frequency; six fresh seeds are a small replication. Adding a contig
can only raise the union-recovery T, so G1 is not evidence of a better MiCall
pipeline by itself; the burden and positive-control rules bound the claim.
No MiCall, container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is
made. The feature stays default-off and no integration is proposed.
