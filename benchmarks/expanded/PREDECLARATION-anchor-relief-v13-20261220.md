# Predeclaration v13: anchored extension relief

Written and hashed BEFORE any v13 case is generated and BEFORE any v13
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary builds and
read-only analysis of the sealed v9/v10/v11/v12 bundles may run after this
hash. The cases, seeds, arms, binaries, observables, validity gates, GO rule
and stop rule below may not change after this hash. Any change requires a
new predeclaration.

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

- The v11 evidence bundle
  `/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/evidence` is verified
  read-only by its `SHA256SUMS` (314/314 rc 0 in the v11 handoff); no v9, v10
  or v11 arm is rerun.
- The v12 evidence bundle
  `/workspace/qVYasNZS-x0Ksvf-jackpot-v12-20261220/evidence` is verified
  read-only by its `SHA256SUMS` (204/204 rc 0 in the v12 handoff); no v12 arm
  is rerun.
- v12 (predeclaration sha256
  `6e3f2ab6113bb714261231392856a80fdec80b9a992b6f0776780cbce318991d`,
  board-posted 2026-12-20T17:49:20Z, terminal handoff 18:21Z) established
  **RELIEF-CAP-INVARIANT** on the sealed 24415 case: `on96` = `on256` =
  `clamp96` = `on128` = sealed `clamp64`, all with FASTA sha256
  `33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664`
  and T = 0.817397630430264. The loss is the extension gate's relief
  semantics (unconditional admission of over-cap groups), not the 128 cap
  value. `u-shadow-experiment` did not change any 24415 output
  (`on128u` is byte-identical to `on128`) and gained exactly 0 on all six
  fresh v12 seeds, so the union-shadow hypothesis is not a fixable
  suppression error.
- v11's binding verdict CANDIDATE-FAILS-NO-ATTRIBUTION on 24415 is not
  reinterpreted. v12 is not reinterpreted either: it reported no minimal
  Rust fix and left "localize the walk-level origin of the split, then
  predeclare such a fix experiment" as remaining work. This predeclaration
  is that separate fix experiment, with a different change than the
  ranking-level strict-superset idea v12 judged non-minimal.
- Read-only v11 facts used: on 24415, `off`/`on64`/`seed` each produce one
  9616-nt contig (T 0.9962585741010185); the relief family produces the
  7895-nt contig (T 0.817397630430264), and the relief contig is a
  substring of the `off` contig on the other 17 dense seeds with small
  length deltas.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `b8b3c859e8dbc1f58fa7a298b440a22ef428ae4e`. AGENTS.md
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The UMI cap features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf experiment line, which diverged from main at
  `d3fb50a5ddd33bd5c8895cb555fb9708bf5ac71d`.
- Experiment base: `66d9b9c6db047a7eafaa8db5d85f7d150bb283ab`, the local
  (never pushed) v11 tip fetched read-only from the v11 clone. Its
  AGENTS.md is `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
  and Intent 021 is the same `9205af50...`. Nothing is merged or enabled;
  every feature used here is default-off.

## Defect and hypothesis

The extension coordinate gate groups placements by `(molecule,
coordinate)`. Without relief it accepts a base only when two groups are
each within `COPY_CAP`. The `umi-copy-clamp` / `umi-copy-extension-clamp`
experiments change over-cap groups from rejected to accepted by clamping
their copy count to the cap. In the boolean gate this is not a bounded
weight: it makes every over-cap group fully eligible, so two
amplification-dominated groups can satisfy the whole test. On 24415 the
first tall128/tall64 divergence is exactly such a decision: tall128 sees
groups `248:71:75,379:95:91` (two molecules, two coordinates, both over the
primary cap 64) and accepts; tall64 sees one over-cap group and rejects.

**H-A (anchor)**: an over-cap group must not pair with another over-cap
group. Relief may corroborate a base only together with a group that is
within the cap without clamping. This keeps the declared rescue purpose
(one genuine group plus one amplified group) but refuses amplification
paired with amplification as if it were independent fragment evidence.

The new feature is `umi-copy-extension-anchor-experiment`, which implies
`umi-copy-extension-clamp`. It changes only the extension gate pair test;
the seed gate, grouping, distinct-molecule/distinct-coordinate requirement,
singleton-coordinate variant and every cap value are unchanged. With the
feature off the source is byte-for-byte unchanged.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts.

- **Fresh dense jackpot**: seeds `24600 24601 24602 24603 24604 24605`,
  each `("pcr_jackpot", seed, 40000)` with
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520` - the same regime as 24415 and the v11/v12 panel.
- **Fresh independent-dense positive**: seed `24610`,
  `("pcr_jackpot", 24610, 40000)`, `umi_pool="independent"`,
  `umi_molecules=520`.
- **Fresh independent positive**: seed `24611`,
  `("pcr_jackpot", 24611, 40000)`, `umi_pool="independent"`,
  `umi_molecules=13`.
- **Fresh mixture control**: seed `24620`,
  `("pcr_jackpot", 24620, 12441)`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **No-UMI control**: seed `24621`, `("pcr_jackpot", 24621, 2000)` with no
  UMI arguments.
- **Diagnostic 24415 (reused, not fresh)**: the sealed v11 case
  `pcr_jackpot-jackpot-m520-s24415` read directly from the v11 data root.
  Its R1 sha256
  `c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858`
  and R2 sha256
  `e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9`
  match the sealed v11 case-manifests; new v13 arms on this case are not
  v11 or v12 arms and no sealed arm is rerun.
- Freshness: no `PREDECLARATION*` file under `/workspace` or
  `/tmp/opencode` contains any of the nine fresh seeds (word-boundary
  search), no case directory is named with them, and `origin/main` has no
  occurrence. Case manifests are snapshotted and every read digest is
  verified before any arm. Hidden truth and molecule labels are never
  assembler inputs.

## Source and binaries

Base source `66d9b9c6`; every feature is default-off. Five release
binaries are built from this exact tree with `CARGO_TARGET_DIR` outside the
repository and `CARGO_INCREMENTAL=0`:

| binary | cargo features |
|---|---|
| `off` | none |
| `on64` | `umi-multimolecule-strand-experiment` |
| `clamp` | `umi-copy-clamp` |
| `anchor` | `umi-copy-extension-anchor-experiment` |
| `anchor_trace` | `umi-copy-extension-anchor-experiment`,`umi-decision-trace-all` |

Binary sha256 digests are recorded after the build in `COMMANDS.txt` and
`REPORT.md`; this document fixes feature sets, not the not-yet-known
digests. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a
900 s wall timeout and no retries. The assembler receives no truth, label,
seed, molecule count, cap or gate argument. These are native local arms:
no benchmark worker, grant or global STOP is used or minted.

## Arms (40 unique records, no retry)

- **Fresh dense 24600-24605 (24)**: each seed x `off`, `on64`, `clamp`,
  `anchor`.
- **Determinism repeat (1)**: `anchor` on 24600 again as `anchor-r`.
- **Independent-dense 24610 (3)**: `off`, `clamp`, `anchor`.
- **Independent 24611 (3)**: `off`, `clamp`, `anchor`.
- **Mixture 24620 (3)**: `off`, `clamp`, `anchor`.
- **No-UMI 24621 (4)**: `off`, `on64`, `clamp`, `anchor`.
- **Diagnostic 24415 (2)**: `anchor`, `anchor_trace`.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked.

## Sealing and scoring

After all 40 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth
`score_output` (`benchmarks/expanded/pcr_jackpot_umi_molecule.py`:
`score_panel` from `benchmarks/raw_multitruth_alignment.py` plus union
truth 31-mer recovery). Per arm: score `S`, alignment fraction, contig
count, longest contig, `T = truth31_union_recovery`, output sha256, rc.

From sealed logs only: `EXTALL` counts accepted/rejected and, for
`anchor_trace`, whether at least one rejected record has `entries>=2` and
`over>=2` (wiring evidence that the anchor refused an all-over-cap pair).
`COPYDIST` summaries are reported if present.

## Validity gate V (all must hold)

- **V0** all 40 declared labels present exactly once, every record rc 0
  with a stderr log.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** determinism: `anchor-r-s24600` == `anchor-s24600`.
- **V3** no-UMI mutual identity: `off-noumi`, `on64-noumi`, `clamp-noumi`
  and `anchor-noumi` are pairwise byte-identical (each rc 0); the common
  digest is recorded as the fresh case's own digest and is NEVER compared
  to a cross-case constant.
- **V4** baseline informative: `T(off) >= 0.5` on all six fresh dense
  seeds, on both independent controls and on the mixture.
- **V5** diagnostic reads: the 24415 R1/R2 digests match the sealed v11
  case-manifests.
- **V6** anchor wiring: the `anchor_trace` log on 24415 contains at least
  one `EXTALL accepted=false` record with `entries>=2` and `over>=2`, and
  the `anchor` FASTA on 24415 equals the `anchor_trace` FASTA.
- **V7** sealed-context re-derivation: re-scoring the sealed v11 24415
  `off` and `clamp` FASTAs with the canonical scorer reproduces
  0.9962585741010185 and 0.817397630430264 within 1e-5.

If V fails the verdict is **INVALID** with the named failing gate and no
fix claim is made.

## Binding GO rule (fixed above)

Let S be the six fresh dense seeds, `clamp` the relief comparator and
`anchor` the new binary. Reference sealed values are context, not rerun.

- **G1 diagnostic recovery**: `T(anchor,24415) >= 0.9` AND
  `T(anchor,24415) >= T(clamp,24415) + 0.05` (sealed clamp
  0.817397630430264).
- **G2 no fresh regression**: for every s in S,
  `T(anchor,s) >= T(clamp,s) - 0.005`, and if `T(clamp,s) >= 0.9` then
  `T(anchor,s) >= 0.9`.
- **G3 positive controls**: on 24610 and 24611,
  `T(anchor) >= 0.9` and `T(anchor) >= T(clamp) - 0.01`.
- **G4 mixture**: `T(anchor,24620) >= T(off,24620) - 0.005`.
- **G5 aggregate**: the mean of T(anchor) over S is at least the mean of
  T(clamp) over S minus 0.002.

**GO** iff V holds and G1-G5 all hold. Otherwise the verdict is **NO-GO**
with the named failing condition(s). A GO is native-only synthetic evidence
for a default-off experiment; it is not integration, enablement or a MiCall
claim. A NO-GO is recorded, not rescued.

## Predictions recorded before the run

- **P1**: V holds (V0-V7).
- **P2**: `T(anchor,24415) >= 0.9`; the anchor removes the all-over-cap pair
  that starts the divergent extension.
- **P3**: G2 holds; anchor is never materially below clamp on the dense
  panel because it only removes pairs, never adds one.
- **P4**: G3 holds; dense independent controls have few over-cap groups, so
  anchor and clamp agree there.
- **P5**: `T(anchor,24415)` equals or exceeds `T(on64,24415)` = sealed
  0.9962585741010185 (descriptive only; conservative rejection is the
  fallback that already recovers this case).

## Stop rule

Exactly the declared cases and 40 records: no early stop, no seed shopping
or replacement, no extra seed, pool, cap value, binary or arm, no retry of a
failed arm, no threshold change. If V fails or the verdict is NO-GO, record
the exact outcome and stop; the experiment is not widened to rescue a
claim. If GO, any combination with `umi-copy-independent`, any production
integration and any MiCall panel need a new predeclaration.

## Limits

Native-only synthetic evidence on one HXB2-derived truth per case, one
insert length and two pair depths. Exact UMI equality is the declared
molecule identity, bounded by the existing collision/error pools. Matching
and copy counts are structural counts, not proof of fragment truth. The
diagnostic 24415 case was selected after v11 data by construction, so its
finding is characterization, not an unbiased frequency estimate; the six
fresh seeds are the replication sample and are small. No MiCall, container,
physical data, integrated frozen panel, RAM, timing, qualification, Psi,
admission, promotion or default-enablement claim is made. The feature stays
default-off and no integration is proposed.
