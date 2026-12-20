# Predeclaration v14: placed-boundary supplementary component

Written and hashed BEFORE any v14 case is generated and BEFORE any v14
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary builds and
read-only analysis of the sealed v9/v10/v11/v12/v13 bundles may run after
this hash. The cases, seeds, arms, binaries, observables, validity gates, GO
rule and stop rule below may not change after this hash. Any change requires
a new predeclaration.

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

- v11 evidence `SHA256SUMS` 314/314 rc 0 and v12 evidence 204/204 rc 0 were
  verified read-only in the preceding v13 work; the v13 evidence itself is
  sealed at `SHA256SUMS` sha256
  `98216e8f78c4fea0a42c0afcb2bb119fb251ead2d95494fe79c6830bb63b8f74`
  (97/97 rc 0). Zero v9, v10, v11, v12 or v13 arms are rerun.
- v12 (predeclaration `6e3f2ab6...`) established RELIEF-CAP-INVARIANT: the
  extension relief semantics, not the cap value, split 24415 into a
  1678-nt component at truth `[21,1699)` and a 7895-nt component at truth
  `[1738,9633)`. The union covers 99.24% of the full 9616-nt contig's
  canonical 31-mers, so the full-length candidate is suppressed as
  `kmer_redundant` and the denser 7895-nt component is selected.
- v13 (predeclaration `f909fc54...`) tested an unamplified-anchor
  extension gate and was INVALID under its V4 (the 13-pair independent
  control had `T(off) = 0`). Descriptively the anchor was refuted: 24415
  `T(anchor) = 0.15444` versus `T(clamp) = 0.81740`, with six eligible
  components and a 1516-nt primary; it also collapsed fresh 24602 and
  24603. The anchor hypothesis is not retried here.
- v11's binding verdict CANDIDATE-FAILS-NO-ATTRIBUTION on 24415 is not
  reinterpreted.

## Defect and hypothesis

On 24415 the relief family emits two eligible disjoint components. The
ranking's supplementary path (`single::supplement`) can retain the second
component, but its decision requires an exact-only count of at least 100
pairs and then a majority (2/3) of **every distinct read-pair identity**
assigned to a component. Only 500 of 10156 distinct pair identities are
placeable on these contigs, so the 89 pairs exclusive to the 1678-nt
component (17.8% of the 500 assigned) can never be judged, and the component
is dropped even though `near_boundary(89, 500)` is true.

**H-B (placed boundary)**: abundance of a supplementary component should be
estimated on the pairs actually assigned to one of the two components.
Unplaceable pairs carry no component information. Keep the inherited
absolute sample floor of 100 observations, but count it on assigned pairs,
and apply the existing statistical boundary rule `near_boundary(other,
assigned)` instead of the 2/3-of-all-pairs requirement.

The new feature is `umi-independent-placed-boundary-experiment` (no
implication; a pure ranking experiment). With the feature off the source is
byte-for-byte unchanged. The supplementary path still requires exactly one
other eligible component, 95% read-covered breadth, disjointness from the
primary, and nonzero exact support of at least 10% of placed pairs.

## Base and the meaning of "current main"

- `origin/main` was fetched before the v13 predeclaration and is
  `b8b3c859e8dbc1f58fa7a298b440a22ef428ae4e`. AGENTS.md
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  Intent 021
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it. Re-confirmed with `git ls-remote` in the v13 work.
- The UMI features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf line, which diverged from main at `d3fb50a5...`.
- Experiment base: `5359cdb9`, this branch's commit that adds the
  default-off placed-boundary feature on top of `66d9b9c6` (the local v11
  tip). Its AGENTS.md is
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`.
  Nothing is merged or enabled.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts.

- **Fresh dense jackpot**: seeds `24700 24701 24702 24703 24704 24705`,
  `("pcr_jackpot", seed, 40000)`, `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520`.
- **Fresh independent-dense positive**: seed `24710`,
  `("pcr_jackpot", 24710, 40000)`, `umi_pool="independent"`,
  `umi_molecules=520` (520 read pairs, one per molecule).
- **Fresh independent-2000 positive**: seed `24711`,
  `("pcr_jackpot", 24711, 40000)`, `umi_pool="independent"`,
  `umi_molecules=2000` (2000 read pairs).
- **Fresh mixture control**: seed `24720`,
  `("pcr_jackpot", 24720, 12441)`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **No-UMI control**: seed `24721`, `("pcr_jackpot", 24721, 2000)`.
- **Diagnostic 24415 (reused, not fresh)**: the sealed v11 case
  `pcr_jackpot-jackpot-m520-s24415` read from the v11 data root. R1
  `c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858`,
  R2 `e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9`.
  Only the new `retain` arm runs on it; sealed arms are not rerun.
- Freshness: no `PREDECLARATION*` file under `/workspace` or
  `/tmp/opencode` contains any of the ten fresh seeds (word-boundary
  search), no case directory is named with them, and `origin/main` has no
  occurrence. Case manifests are snapshotted and every read digest is
  verified before any arm. Hidden truth and molecule labels are never
  assembler inputs.

## Source and binaries

Base source `5359cdb9`; every feature is default-off. Three release
binaries are built from this exact tree with `CARGO_TARGET_DIR` outside the
repository and `CARGO_INCREMENTAL=0`:

| binary | cargo features |
|---|---|
| `off` | none |
| `clamp` | `umi-copy-clamp` |
| `retain` | `umi-copy-clamp`,`umi-independent-placed-boundary-experiment` |

Binary sha256 digests are recorded after the build in `COMMANDS.txt` and
`REPORT.md`; this document fixes feature sets, not the not-yet-known
digests. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a
900 s wall timeout and no retries. The assembler receives no truth, label,
seed, molecule count, cap or gate argument. These are native local arms:
no benchmark worker, grant or global STOP is used or minted.

## Arms (32 unique records, no retry)

- **Fresh dense 24700-24705 (18)**: each seed x `off`, `clamp`, `retain`.
- **Determinism repeat (1)**: `retain` on 24700 again as `retain-r`.
- **Independent-dense 24710 (3)**: `off`, `clamp`, `retain`.
- **Independent-2000 24711 (3)**: `off`, `clamp`, `retain`.
- **Mixture 24720 (3)**: `off`, `clamp`, `retain`.
- **No-UMI 24721 (3)**: `off`, `clamp`, `retain`.
- **Diagnostic 24415 (1)**: `retain`.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked.

## Sealing and scoring

After all 32 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`). Per arm: score `S`,
alignment fraction, contig count, longest contig, `T = truth31_union_recovery`,
per-contig sha256, output sha256, rc.

For the burden check, each `retain` contig beyond the `clamp` contig count is
an *added* contig; its truth support is the fraction of its canonical 31-mers
that occur in the case truth (evaluation only, never an assembler input).

## Validity gate V (all must hold)

- **V0** all 32 declared labels present exactly once, every record rc 0
  with a stderr log.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** determinism: `retain-r-s24700` == `retain-s24700`.
- **V3** no-UMI mutual identity: `off-noumi`, `clamp-noumi` and
  `retain-noumi` are pairwise byte-identical; the common digest is the
  fresh case's own and is NEVER compared to a cross-case constant.
- **V4** informative baselines: `T(off) >= 0.5` on all six fresh dense
  seeds and on the mixture; `T(clamp) >= 0.5` on 24710 and 24711. (v13
  failed here by demanding `off` on sparse independent controls, where
  only the UMI-aware arms can recover.)
- **V5** diagnostic reads: the 24415 R1/R2 digests match the sealed v11
  case-manifests.
- **V6** retain wiring: on 24415 `retain` emits exactly two contigs, its
  first contig sha256 equals the sealed `clamp` FASTA sha256
  `33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664`,
  and its second contig is 1678 nt. On every other case where both arms
  are rc 0, the `retain` contigs are a prefix-extension of the `clamp`
  contigs: the first `contig_count(clamp)` digests are equal.
- **V7** sealed-context re-derivation: re-scoring the sealed v11 24415
  `off` and `clamp` FASTAs reproduces 0.9962585741010185 and
  0.817397630430264 within 1e-5.

If V fails the verdict is **INVALID** with the named failing gate and no
fix claim is made.

## Binding GO rule (fixed above)

- **G1 diagnostic recovery**: `T(retain,24415) >= 0.9` AND
  `T(retain,24415) >= T(clamp,24415) + 0.05` (sealed clamp
  0.817397630430264).
- **G2 no dense regression**: for every s in 24700-24705,
  `T(retain,s) >= T(clamp,s) - 0.005`, and if `T(clamp,s) >= 0.9` then
  `T(retain,s) >= 0.9`.
- **G3 positive controls**: on 24710 and 24711,
  `T(retain) >= 0.9` and `T(retain) >= T(clamp) - 0.01`.
- **G4 mixture**: `T(retain,24720) >= T(off,24720) - 0.005`.
- **G5 bounded honest burden**: for every case,
  `contig_count(retain) <= contig_count(clamp) + 1`, and every added
  contig has truth support at least 0.5.

**GO** iff V holds and G1-G5 all hold. Otherwise the verdict is **NO-GO**
with the named failing condition(s). A GO is native-only synthetic evidence
for a default-off experiment; it is not integration, enablement or a MiCall
claim. A NO-GO is recorded, not rescued.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `T(retain,24415) >= 0.9`: the 1678-nt component is appended to the
  sealed 7895-nt primary.
- **P3**: `retain` adds exactly one contig on 24415 and changes no primary.
- **P4**: on the six fresh dense seeds, `retain` adds at most one contig on
  at most two seeds; G2 and G5 hold.
- **P5**: on 24710 and 24711 every group is single-copy, so `retain` and
  `clamp` are byte-identical and G3 holds trivially.

## Stop rule

Exactly the declared cases and 32 records: no early stop, no seed shopping
or replacement, no extra seed, pool, cap value, binary or arm, no retry of a
failed arm, no threshold change. If V fails or the verdict is NO-GO, record
the exact outcome and stop; the experiment is not widened to rescue a
claim. If GO, any combination with `umi-copy-independent`, any production
integration and any MiCall panel need a new predeclaration.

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
