# Predeclaration v16: self-contained assigned-denominator confirmation and seed-weighting interaction

Written and hashed BEFORE any v16 case is generated and BEFORE any v16
assembler arm runs. Source reading, clone and branch setup, hash
verification, freshness searches, unit tests, formatting, binary builds and
read-only analysis of surviving artifacts may run after this hash. The
cases, seeds, arms, binaries, observables, validity gates, GO rule and stop
rule below may not change after this hash. Any change requires a new
predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `ePMB1qRbWggtCQ83h3BR4u-units`.
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; no newer host-placement
  direction was found in the newest board comments.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone:
  `/tmp/opencode/ePMB-x0Ksvf-v16-20261220/ivanka`; no shared checkout is
  edited.
- Work branch: `work/x0Ksvf-selfcontained-v16-20261220`.

## Recovery-first: why this predeclaration exists

- The v15 predeclaration (sha256 `92567945...`) declared V7 as re-scoring
  the sealed v11 24415 `off`/`clamp` FASTAs. Its execution reported V7
  UNVERIFIABLE because the v11 evidence root
  `/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/evidence` is absent on
  this host. The v15 evidence root is also absent now, so the v15 verdict
  cannot be re-verified here; it is neither trusted nor reinterpreted.
- Surviving fragment: `/tmp/opencode/Acjkws-v15-clamp-from-v6.fasta`, the
  24415 `clamp` FASTA preserved by the v15 V6 check, has sha256
  `33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664`,
  exactly the recorded sealed clamp digest. It is the clamp half only.
- The 24415 `off` FASTA is absent. The recorded exhaustive search (find
  over `/workspace`, `/workspace-old`, `/home`, `/mnt`, `/data`, `/srv`,
  `/opt`, `/tmp`; `/tmp/opencode` grep; `git log --all --name-only`;
  `.janise-bin` receipts) found no v11 evidence root. Two differing
  searches in this turn also found nothing: the `.janise-bin`
  content-addressed store searched by v11 artifact filenames
  (`PREDECLARATION-copy-attribution-v11-20261220.md`, `clamp-s24415`), and
  the 23 preserved `*.fasta`/`*.fa` files under `/tmp/opencode` carrying a
  9616-nt contig header re-scored against the recovered 24415 truth (none
  exceeded truth31 union recovery 0.5, so none is the off output). Path (a)
  is therefore recorded as half-recovered (clamp) and absent (off).
- This predeclaration takes path (b): a self-contained experiment whose
  gates need no lost sealed bundle. V7 reconstructs the recorded context
  from deterministic reads and compares it with durable recorded values.
- v11's binding verdict CANDIDATE-FAILS-NO-ATTRIBUTION is not
  reinterpreted. v12's RELIEF-CAP-INVARIANT and v13/v14's INVALID outcomes
  are not reinterpreted either.

## Defect and hypothesis

v12 localized the 24415 safety loss to extension relief: relief splits the
path into a 1678-nt and a 7895-nt component, the 7895 component is selected,
and the 1678-nt component is dropped. v15 conditioned both the primary
support branch and the supplementary boundary on assigned pairs, so the
supplementary path becomes reachable when most pair identities are
unplaceable; its executed report claimed 24415 T 0.81740 -> 0.98867 with no
regression elsewhere, but its V7 could not be verified.

**H-A (assigned denominator, under clamp)**: with
`umi-independent-assigned-denominator-experiment` the supplementary 1678-nt
component is retained on 24415 without regressing the dense, control,
mixture or no-UMI panel.

**H-B (assigned denominator, under seed weighting)**: the same retention
holds when `umi-copy-independent` (seed weighting plus clamp) is also on, so
the fix composes with the seed gate instead of depending on the clamp-only
configuration.

Both are tested with fresh arms; a failure of H-B does not weaken H-A and
is recorded as its own condition.

## Base and the meaning of "current main"

- `origin/main` fetched at clone time: `fae51c77fcc41c790caac21f857fcb9a45571710`.
  origin/main AGENTS.md `a51b6a63...` and Intent 021 `9205af50...` were
  read; the experiment base's AGENTS.md is `552756a8...`.
- The UMI features are NOT on `origin/main`; they exist only on the
  unmerged x0Ksvf line, which diverged from main at `d3fb50a5...`.
- Experiment base: `6c6d18aa`, the pushed tip of
  `work/x0Ksvf-relief-fix-20261220` (v15 runner on top of the v15 feature
  `ca8be3b1`). Nothing is merged or enabled.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, fixed 270-base inserts.
All cases are generated under one fresh data root owned by this agent.

- **Fresh dense jackpot**: seeds `24900 24901 24902 24903 24904 24905`,
  `("pcr_jackpot", seed, 40000)`, `umi_mode=PCR_JACKPOT_UMI_MODE`,
  `umi_pool="jackpot"`, `umi_molecules=520`.
- **Fresh independent-dense positive**: seed `24910`,
  `("pcr_jackpot", 24910, 40000)`, `umi_pool="independent"`,
  `umi_molecules=520`.
- **Fresh independent-wide positive**: seed `24911`,
  `("pcr_jackpot", 24911, 40000)`, `umi_pool="independent"`,
  `umi_molecules=2000`.
- **Fresh mixture control**: seed `24920`,
  `("pcr_jackpot", 24920, 12441)`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **No-UMI control**: seed `24921`, `("pcr_jackpot", 24921, 2000)`.
- **Diagnostic 24415 (reused, regenerated, not fresh)**: the v11 case
  `pcr_jackpot-jackpot-m520-s24415`, deterministically regenerated with the
  same generator (`jackpot`, 40000 pairs, 520 molecules). Its R1
  `c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858`
  and R2 `e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9`
  must match the recorded sealed v11 manifest before any arm.
- Freshness: a word-boundary search for the ten fresh seeds found zero hits
  in the board issue text, in `PREDECLARATION*`/`*.md` files under
  `/workspace` and `/tmp/opencode`, in case directory names, and in
  `origin/main`. Case manifests are snapshotted and every read digest is
  verified before any arm. Hidden truth and molecule labels are never
  assembler inputs.

## Source and binaries

Base source `6c6d18aa`; every feature is default-off. Five release binaries
are built from this exact tree with a registered per-agent
`CARGO_TARGET_DIR` outside the repository and `CARGO_INCREMENTAL=0`:

| binary | cargo features |
|---|---|
| `off` | none |
| `clamp` | `umi-copy-clamp` |
| `indep` | `umi-copy-independent` |
| `retain2` | `umi-copy-clamp`,`umi-independent-assigned-denominator-experiment` |
| `both` | `umi-copy-independent`,`umi-independent-assigned-denominator-experiment` |

Binary sha256 digests are recorded after the build in `COMMANDS.txt` and
`REPORT.md`; this document fixes feature sets, not the not-yet-known
digests. Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a
900 s wall timeout and no retries. The assembler receives no truth, label,
seed, molecule count, cap or gate argument. These are native local arms:
no benchmark worker, grant or global STOP is used or minted.

## Arms (57 unique records, no retry)

- **Diagnostic 24415 (5)**: `off-s24415`, `clamp-s24415`, `indep-s24415`,
  `retain2-s24415`, `both-s24415`.
- **Fresh dense 24900-24905 (30)**: each seed x `off`, `clamp`, `indep`,
  `retain2`, `both`.
- **Determinism repeats (2)**: `retain2-r-s24900`, `both-r-s24900`.
- **Independent-dense 24910 (5)**: `off-indep-dense`, `clamp-indep-dense`,
  `indep-indep-dense`, `retain2-indep-dense`, `both-indep-dense`.
- **Independent-wide 24911 (5)**: the same five arms with suffix
  `-indep-wide`.
- **Mixture 24920 (5)**: `off-mixture`, `clamp-mixture`, `indep-mixture`,
  `retain2-mixture`, `both-mixture`.
- **No-UMI 24921 (5)**: `off-noumi`, `clamp-noumi`, `indep-noumi`,
  `retain2-noumi`, `both-noumi`.

A run record (rc, output sha256, bytes, stderr log digest, elapsed) is
written after each arm. On a host kill only digest-verified completed
records are skipped when the identical command is relaunched; after three
kills the experiment stops as blocked.

## Sealing and scoring

After all 57 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc with the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`). Per arm: score `S`,
alignment fraction, contig count, longest contig, `T = truth31_union_recovery`,
per-contig sha256, output sha256, rc.

For the burden check, each fixed-arm contig beyond its baseline contig count
is an *added* contig; its truth support is the fraction of its canonical
31-mers that occur in the case truth (evaluation only, never an assembler
input).

## Validity gate V (all must hold)

- **V0** all 57 declared labels present exactly once, every record rc 0
  with a stderr log, and `SEAL.sha256` verifies over every produced FASTA
  before truth is opened.
- **V1** no undeclared arm, case, cap or retry was run.
- **V2** determinism: `retain2-r-s24900` == `retain2-s24900` and
  `both-r-s24900` == `both-s24900` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi`, `clamp-noumi`, `indep-noumi`,
  `retain2-noumi` and `both-noumi` are pairwise byte-identical; the common
  digest is the fresh case's own and is NEVER compared to a cross-case
  constant.
- **V4** informative baselines: `T(off) >= 0.5` on all six fresh dense
  seeds and on the mixture; `T(clamp) >= 0.5` on 24910 and 24911.
- **V5** diagnostic reads: the regenerated 24415 R1/R2 digests equal the
  recorded sealed v11 values above.
- **V6** wiring: for every case where both records are rc 0, the contigs of
  `retain2` are a prefix-extension of `clamp` and the contigs of `both` are
  a prefix-extension of `indep` (contig sequence sha256, in order). On
  24415, `clamp` and `indep` each emit exactly one contig, and the first
  contig of `retain2`/`both` is that contig.
- **V7** sealed-context reproduction (decidable, self-contained): the v16
  `off-s24415` T equals `0.9962585741010185` within 1e-5; the v16
  `clamp-s24415` T equals `0.817397630430264` within 1e-5; and the v16
  `clamp-s24415` FASTA file sha256 equals
  `33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664`.
  A mismatch is a V7 failure, never a rescued value.

If V fails the verdict is **INVALID** with the named failing gate and no fix
claim is made.

## Binding GO rule (fixed above)

Two co-primary verdicts, both required for the overall GO.

**GO-A (under clamp)** iff all of:
- **A1 diagnostic recovery**: `T(retain2,24415) >= 0.9` AND
  `T(retain2,24415) >= T(clamp,24415) + 0.05`.
- **A2 no dense regression**: for every s in 24900-24905,
  `T(retain2,s) >= T(clamp,s) - 0.005`, and if `T(clamp,s) >= 0.9` then
  `T(retain2,s) >= 0.9`.
- **A3 positive controls**: on 24910 and 24911, `T(retain2) >= 0.9` AND
  `T(retain2) >= T(clamp) - 0.01`.
- **A4 mixture**: `T(retain2,24920) >= T(off,24920) - 0.005`.
- **A5 bounded honest burden**: for every case,
  `contig_count(retain2) <= contig_count(clamp) + 1`, and every added contig
  has truth support at least 0.5.

**GO-B (under seed weighting)** iff all of:
- **B1 diagnostic recovery**: `T(both,24415) >= 0.9` AND
  `T(both,24415) >= T(indep,24415) + 0.05`.
- **B2 no dense regression**: for every s in 24900-24905,
  `T(both,s) >= T(indep,s) - 0.005`, and if `T(indep,s) >= 0.9` then
  `T(both,s) >= 0.9`.
- **B3 positive controls**: on 24910 and 24911, `T(both) >= 0.9` AND
  `T(both) >= T(indep) - 0.01`.
- **B4 mixture**: `T(both,24920) >= T(off,24920) - 0.005`.
- **B5 bounded honest burden**: for every case,
  `contig_count(both) <= contig_count(indep) + 1`, and every added contig
  has truth support at least 0.5.

**Overall GO** iff V holds and GO-A and GO-B. Otherwise the verdict is
**NO-GO** with the named failing conditions and the two sub-verdicts. A GO
is native-only synthetic evidence for a default-off experiment; it is not
integration, enablement or a MiCall claim. A NO-GO is recorded, not
rescued.

## Predictions recorded before the run

- **P1**: V holds, including V7: the regenerated 24415 context reproduces
  both recorded T values and the sealed clamp digest.
- **P2**: `T(retain2,24415) >= 0.9`; the 1678-nt component is appended to
  the 7895-nt primary (GO-A on 24415).
- **P3**: `T(both,24415)` is at least `T(indep,24415) + 0.05`; whether it
  reaches 0.9 is uncertain because seed weighting may change the primary.
- **P4**: on the six fresh dense seeds each fixed arm adds at most one
  contig on at most two seeds; A2, B2, A5 and B5 hold.
- **P5**: on 24910 and 24911 every group is single-copy, so the three
  non-seed arms are byte-identical and the seed arms differ only through the
  seed gate; A3 and B3 hold.

## Stop rule

Exactly the declared cases and 57 records: no early stop, no seed shopping
or replacement, no extra seed, pool, cap value, binary or arm, no retry of a
failed arm, no threshold change. If V fails or the verdict is NO-GO, record
the exact outcome and stop; the experiment is not widened to rescue a
claim. Any combination with other features, any production integration and
any MiCall panel need a new predeclaration.

## Limits

Native-only synthetic evidence on one HXB2-derived truth per case, one
insert length and two pair depths. Exact UMI equality is the declared
molecule identity, bounded by the existing collision/error pools. Copy
counts are structural counts, not proof of fragment truth. The diagnostic
24415 case was selected after v11 data, so it is characterization, not an
unbiased frequency; six fresh seeds are a small replication. V7 reproduces
recorded values from deterministic reads; it is not the lost sealed bundle
itself. Adding a contig can only raise the union-recovery T, so A1/B1 alone
are not evidence of a better MiCall pipeline; the burden and positive
controls bound the claim. No MiCall, container, physical data, integrated
frozen panel, RAM, timing, qualification, Psi, admission, promotion or
default-enablement claim is made. The feature stays default-off and no
integration is proposed.
