# Predeclaration v9: independent-placement seed support under PCR jackpots

Hashed BEFORE any declared v9 case generation or v9 assembler arm. Source
reading, clone/branch setup, hash verification, freshness searches, unit
tests, formatting and builds may run after this hash. The question, cases,
arms, semantics, controls, observables, decision rule and stop rule below may
not change; any change needs a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority.
- Agent: `sSweVPzpDEEfhY71j5NilJ-matrena`.
- Host: `marceline-dev` (verified with `hostname`).
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone:
  `/tmp/opencode/sSweVPzp-x0Ksvf-jackpot-v9-20261220/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-independent-support-v9-20261220`.

## Recovery-first

- The v8 evidence bundle at
  `/tmp/opencode/6gk1lK2A-x0Ksvf-multiseed-20261220/evidence` was verified
  read-only with `sha256sum -c SHA256SUMS`: 126/126 entries OK, rc 0, before
  any v9 work. Its 51 sealed arms were NOT rerun.
- The v7 evidence bundle at
  `/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/evidence` was verified
  read-only with `sha256sum -c SHA256SUMS`: 45/45 entries OK, rc 0. Its nine
  sealed arms were NOT rerun.
- v8 verdict: `V6-EMPTY-REPLICATED` (1/12 exact empty, 2/12 catastrophic at
  cap 64, cap binding 12/12). v8 predeclaration sha256
  `bd2b8a9d127c28f6aa8b19c070b6b83831ee18ecf8bc9f1b95ad8bdadcaccf08`;
  v7 predeclaration sha256
  `34b440e8cf7d2be172676361e2a15a4962282f82345962135bd764cbecb18782`.
- v8 sealed summary `summary.json` sha256
  `734729617b9abf205209dc1bf3332b67562ed1be9da923afebeadd5cf0520001`,
  sealed case manifests `case-manifests.json` sha256
  `66c8bbdd47e3bdd48f56250f0095fcfee18ec9951df375ce81b1fd8e0dc87d96`.
  These digests are verified before any sealed value is reused.

## Base and the meaning of "current main"

- `origin/main` was fetched before this hash and is
  `3b80fc66abdc02be672c54390c9fa6666ab7ef5f`. At it, AGENTS.md is
  `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6` and
  `docs/intents/021-alignment-ram-qualification.md` is
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`.
- The cap feature is NOT on `origin/main`; it exists only on the unmerged
  x0Ksvf line.
- Base: `84611ffcd90fa224ad65136463558d8efefb45c3`, the pushed v7 tip
  (`work/x0Ksvf-cap-semantics-v7-20261220`). Its AGENTS.md is
  `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d` and
  its Intent 021 is the same `9205af50...`. Nothing is merged or enabled.

## Prior evidence reused (not repeated)

The v8 panel on 12 fresh deep dense-jackpot seeds (40000 pairs, 520
molecules, `jackpot` pool), sealed before truth was opened:

| seed | COPYDIST maxcopies | T(off) | T(on64) | T(on128) |
|---|---:|---:|---:|---:|
| 24120 | 104 | 0.99637 | 0.99637 | 0.99306 |
| 24121 | 107 | 0.99792 | 0.99792 | 0.98323 |
| 24122 | 109 | 0.99669 | 0.01715 | 0.99649 |
| 24123 | 103 | 0.99719 | 0.99719 | 0.99115 |
| 24124 | 101 | 0.99700 | 0.99700 | 0.98646 |
| 24125 | 100 | 0.99596 | 0.99596 | 0.99462 |
| 24126 | 99 | 0.99418 | 0.00000 | 0.98598 |
| 24127 | 103 | 0.94782 | 0.99896 | 0.99781 |
| 24128 | 103 | 0.99618 | 0.99618 | 0.99462 |
| 24129 | 106 | 0.99979 | 0.99979 | 0.99553 |
| 24130 | 104 | 0.99129 | 0.99129 | 0.97666 |
| 24131 | 103 | 0.99461 | 0.99461 | 0.99005 |

Means: off `0.9920836498`, on64 `0.8318674371`, on128 `0.9904708812`.
Every maxcopies is below 128, so on this panel the existing clamp arm is
provably equivalent to on128; no clamp arm is run on these seeds. The sealed
no-UMI control output sha256 is
`398455d01d46c1a68f2dce9116b02ba07334ea8e6608e66628d5294f2d217c68`.
The sealed trace `COPYDIST` summary for seed 24126 is
`entries=20800 cap=64 maxcopies=99 over=18600`.

## Question and hypothesis

The cap gate treats a `(molecule, coordinate)` placement copied more than
`COPY_CAP` times as no evidence at all. That conflates amplification bias
with presence: the placement is one original fragment even when PCR copied
it hundreds of times. H1: counting placements as independent units, and
bounding each independent unit at `COPY_CAP` reads instead of rejecting it,
recovers the cap-64 catastrophic seeds while still refusing to let
amplification multiply evidence. H2: this is a copy-semantics change, not a
cap increase: at copy counts above any raised cap it keeps independent
placements at bounded weight rather than rejecting them.

## Candidate semantics (`umi-copy-independent`, default off)

New compile-time feature `umi-copy-independent`, implying
`umi-copy-clamp` and hence `umi-multimolecule-strand-experiment`.

1. For a k-mer, let `P` be its distinct `(molecule, coordinate)` placements
   and let `I` be the size of a maximum matching in the bipartite graph
   `P` (molecules against coordinates). `I` counts placements that are
   independent: one molecule and one coordinate each vouch once, so neither
   an amplified molecule nor a coordinate collision multiplies evidence.
2. Seed support becomes
   `max(min(reads, COPY_CAP * I), SOLID * I)` with `SOLID = 15`, instead of
   `max(reads, SOLID * distinct_molecules)` followed by zeroing when the
   ordinary cap gate rejects. `I = 0` gives support 0.
3. The extension gate uses the existing `umi-copy-clamp` pairing rule: two
   groups with different molecules at different coordinates; copies do not
   disqualify a group.

The cap still bounds each independent placement at 64 copies' worth of read
support; it no longer deletes the placement. Grouping, the pairing rule and
every gate/threshold outside this default-off experiment are unchanged.

## Cases

- **Dense primary**: the 12 v8 seeds `24120`-`24131`, each `pcr_jackpot`,
  40000 pairs, `PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520`, copied read-only from the verified v8 data root and
  re-verified against the sealed `case-manifests.json`.
- **No-UMI control**: v8 seed `24132`, 2000 pairs, no UMI arguments.
- **Mixture amplification-ladder**: fresh seed `24200`, `pcr_jackpot`, 12021
  pairs, `PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`, `umi_molecules=100`.
  This is 13 molecules x 800 copies, 13 x 80, 13 x 40 and 61 independent
  molecules, so per-placement copies reach 800: far above cap 64 and cap
  128. Seed 24200 was searched (word-boundary) in every `PREDECLARATION*`
  file under `/workspace` and `/tmp/opencode`, in case directory names and
  in `origin/main`: no occurrence. The dense/no-UMI seeds were declared
  fresh in the v8 predeclaration and are fixed here.

Every case read digest is verified against its manifest before any arm.
Hidden truth and molecule labels are never assembler inputs.

## Binaries

Built with `CARGO_TARGET_DIR` outside the repository, `CARGO_INCREMENTAL=0`,
`cargo build --release --locked --bin ivanka`.

| arm | source tree | features |
|---|---|---|
| `off` | pristine `84611ff` | none |
| `on64` | pristine `84611ff` | `umi-multimolecule-strand-experiment` |
| `on128` | pristine `84611ff` | `umi-copy-cap-128` |
| `trace` | pristine `84611ff` | `umi-decision-trace` |
| `clamp` | pristine `84611ff` | `umi-copy-clamp` |
| `indep` | v9 commit | `umi-copy-independent` |
| `trace-indep` | v9 commit | `umi-copy-independent`,`umi-decision-trace` |

The five pristine binaries are byte-identical to their sealed predecessors:
off `6c84df3c...`, on64 `ada12604...`, on128 `cb335bc8...`, trace
`bf40605f...`, clamp `f8ec3028...`. Exact v9 binary digests are recorded
after the build in `COMMANDS.txt` and `REPORT.md`.

## Arms (21 run records, no retry)

- Dense: `indep` on all 12 seeds (12).
- Dense determinism repeat: `indep-r` on seed 24120 (1).
- No-UMI: `indep-noumi` on seed 24132 (1).
- Dense trace wiring: `trace-indep` on seed 24126 (1).
- Mixture seed 24200: `off`, `on64`, `on128`, `clamp`, `indep`, `indep-r` (6).

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall
and no retries. These are native local arms inside those limits: no
benchmark worker is needed, no grant is used or minted, no global STOP is
written or read.

## Sealing and scoring

Every produced FASTA is hashed into `SEAL.sha256` and the seal is verified
before any hidden truth is opened. Truth is then opened post hoc with the
unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`). Per arm: score,
alignment fraction, contig count, longest contig,
`T = truth31_union_recovery`, output sha256, rc. From sealed `trace-indep`
stderr: the `COPYDIST` summary fields and the count of `SEEDWEIGHT` records.

## Validity gate V (all must hold)

- **V0** each pristine binary digest equals its sealed digest above.
- **V1** every one of the 21 run records has rc 0 and a stderr log.
- **V2** determinism: `indep-r-s24120 == indep-s24120` and
  `indep-r-mixture == indep-mixture` byte-identically.
- **V3** no-UMI identity: `indep-noumi` output sha256 is
  `398455d01d46c1a68f2dce9116b02ba07334ea8e6608e66628d5294f2d217c68`.
- **V4** trace wiring: `trace-indep-s24126` FASTA equals `indep-s24126`;
  exactly one `COPYDIST` with `entries=20800 cap=64 maxcopies=99 over=18600`;
  at least one `SEEDWEIGHT` record.
- **V5** baseline informative: every sealed off T is at least 0.5.
- **V6** the 13 copied dense/no-UMI cases match the sealed manifests, and
  the mixture case's read digests match its freshly written manifest.

If V fails the verdict is **INVALID** with the named failing gate.

## Binding decision rule (fixed above)

Let `T(s)` be the candidate truth31 recovery on dense seed `s`, `T_off(s)`
its sealed off value, and `T_on64`, `T_on128` the sealed cap arms; let
`T_mix` be the mixture values.

- **P1 catastrophe-free**: `T(s) >= 0.9` for every one of the 12 seeds.
- **P2 non-inferior mean**: `mean(T) >= mean(T_off) - 0.002`
  (i.e. at least `0.9900836498`).
- **P3 mixture not worse than either cap arm**:
  `T_mix(indep) >= max(T_mix(on64), T_mix(on128)) - 0.001`.
- **P4 not a cap raise**: mixture output sha256 of `indep` differs from
  `on128`.
- **P5 mechanism observed**: for at least one dense seed, the `indep`
  output sha256 differs from sealed `off-s<seed>` or
  `T(indep) > T_off + 0.001`.

Verdict: **GO** only if V holds and P1-P5 all hold. Otherwise **NO-GO** with
the exact named failing gates. No post hoc exclusion, no seed shopping, no
margin change.

## Stop rule

Exactly the 21 declared records on the declared cases: no extra seed, cap,
arm or retry, no replacement of a failed arm, no second mixture seed, no
attribution beyond H1/H2, no threshold change. If V fails or any P gate
fails, record the outcome and stop; the experiment is not widened to rescue
the claim.

## Predictions recorded before the run

- **P1a**: V holds (V0-V6).
- **P2a**: `indep` is catastrophe-free on all 12 dense seeds.
- **P3a**: on the mixture ladder, `indep` beats at least one of `on64` /
  `on128`, and differs from `on128`.
- **P4a**: `SEEDWEIGHT` records show amplification-bound support on dense
  seeds (some k-mers with raw support above the bounded value).
- **P5a**: mean dense T of `indep` is within 0.002 of off.

## Limits

Native-only synthetic evidence on HXB2-derived truth, one insert length,
two pair depths and 14 cases. Exact UMI equality is the declared molecule
identity, bounded by existing collision/error pools. Maximum matching is a
structural independence count, not a statistical proof that a placement is a
true fragment. The mixture ladder's 800-copy strata exercise H2 but its one
genome truth limits how much quality difference can be visible. No MiCall,
container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is
made. The feature stays default-off and no integration is proposed.
