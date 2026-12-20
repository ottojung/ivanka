# v9: independent-placement seed support under PCR jackpots

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `sSweVPzpDEEfhY71j5NilJ-matrena`.
Host: `marceline-dev` (`hostname` verified).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/sSweVPzp-x0Ksvf-jackpot-v9-20261220/ivanka`; no shared
checkout was edited. Evidence root:
`/tmp/opencode/sSweVPzp-x0Ksvf-jackpot-v9-20261220/evidence`.

## Verdict

**Literal verdict: GO.** Validity V passed and all five predeclared primary
gates P1-P5 passed (`reasons = []`): the candidate is catastrophe-free on all
12 dense seeds, its mean dense truth recovery is within the predeclared 0.002
of the sealed off mean, it is not worse than either cap arm on the mixture
ladder, its mixture output is not the cap-128 output, and an observable
mechanism fired.

**Integration recommendation: NO-GO for enablement.** The candidate's truth
recovery equals the cap-128 relief arm exactly on all 12 dense seeds
(0.9904708812 mean, identical to on128), and its mixture FASTA is
byte-identical to the clamp arm. The matching-based seed weighting therefore
adds no measured quality over simply not rejecting over-cap placements;
recovering the two cap-64 catastrophes is attributable to the extension-stage
clamp/relief, not to the new seed weighting. The feature stays default-off and
is not proposed for integration or enablement.

## Recovery-first

- v8 bundle `/tmp/opencode/6gk1lK2A-x0Ksvf-multiseed-20261220/evidence`:
  `sha256sum -c SHA256SUMS` 126/126 OK, rc 0, before any v9 work.
- v7 bundle `/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/evidence`:
  45/45 OK, rc 0. Zero v6, v7 or v8 arms were rerun.

## Base, predeclaration and placement

- `origin/main` fetched: `3b80fc66abdc02be672c54390c9fa6666ab7ef5f`.
  AGENTS.md at it `a51b6a63...`; Intent 021 `9205af50...`. Base
  `84611ffcd90fa224ad65136463558d8efefb45c3` (v7 tip) has AGENTS.md
  `552756a8...` and the same Intent 021. The cap feature is unmerged.
- Predeclaration `PREDECLARATION-independent-support-v9-20261220.md` sha256
  `ccb9dcf1cd3dc3f5ca7842ce55ef2bcdcfc8e5228d7b69912f9d4818205d38cb`,
  board-posted **2026-12-20T14:12:40Z before any v9 arm**, committed
  `b82db581ad35` (Otto-signed) and pushed.
- Work branch: `work/x0Ksvf-independent-support-v9-20261220`.

## Prior sealed evidence reused (not repeated)

The v8 panel, 12 deep dense-jackpot seeds 24120-24131 (40000 pairs, 520
molecules): cap 64 bound 12/12 (COPYDIST maxcopies 99-109), on64 was empty on
24126 and catastrophic on 24122, off was informative on all 12 (mean T
`0.9920836498`), and on128 recovered both failures (mean T `0.9904708812`).
Every maxcopies is below 128, so the existing clamp arm is provably equivalent
to on128 on that panel, and no clamp arm was run there. Sealed inputs:
`summary.json` `73472961...`, `case-manifests.json` `66c8bbdd...`, both
digest-verified and copied to `context/`.

## Implementation

Default-off feature `umi-copy-independent`, implying `umi-copy-clamp` and
hence `umi-multimolecule-strand-experiment`. For each k-mer, `I` is the size
of a maximum bipartite matching between its distinct molecules and its
distinct fragment coordinates, so one molecule and one coordinate each vouch
once. Seed support is `max(min(reads, 64*I), 15*I)` instead of
`max(reads, 15*distinct)` followed by zeroing on cap rejection. The extension
gate keeps the clamp pairing rule (two groups, different molecules, different
coordinates). No gate, threshold, registry or receipt outside the experiment
changed; assembly receives no truth.

Commits: `020cd14af49e` (implementation, runner and focused tests),
`6979f5db3ae6` (post-truth scoring dump). Both Otto-signed with the agent
co-author trailer and verified by `verify-otto-commit`.

## Binaries (release, locked)

Five pristine-`84611ff` binaries are byte-identical to their sealed
predecessors, which is reproducibility evidence for reusing sealed arms:

| arm | features | sha256 |
|---|---|---|
| off | none | `6c84df3c...` (v8) |
| on64 | strand experiment | `ada12604...` (v8) |
| on128 | `umi-copy-cap-128` | `cb335bc8...` (v8) |
| trace | `umi-decision-trace` | `bf40605f...` (v8) |
| clamp | `umi-copy-clamp` | `f8ec3028...` (v7) |
| indep | `umi-copy-independent` | `c9552c5dd73f4866444ea2b18b3185935b5fb6015bf733d2f7885ded2a9617f8` |
| trace-indep | `umi-copy-independent`,`umi-decision-trace` | `7918684c0fbb600ba152bd8bc419dfd5c9b391d3220cdf03e705468ccd2d890e` |

All invocations were exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s
wall and no retries. Native local arms: no worker, grant or global STOP.

## Cases

- Dense 24120-24131 and no-UMI 24132 copied from the verified v8 data root;
  all read digests match the sealed case manifests.
- Mixture ladder seed **24200** (fresh): 12021 pairs, `PCR_JACKPOT_UMI_MODE`,
  `umi_pool="mixture"`, 100 molecules = 13x800 + 13x80 + 13x40 copies plus 61
  independent molecules, so per-placement copies reach 800, far above cap 64
  and cap 128.

## Arms (21 records, no retry)

`indep` on the 12 dense seeds; `indep-r` repeat on 24120; `indep-noumi` on
24132; `trace-indep` on 24126; and on mixture 24200: `off`, `on64`, `on128`,
`clamp`, `indep`, `indep-r`. All 21 records are unique with rc 0 and their
outputs were sealed (`SEAL.sha256` 21/21 verified) before truth was opened.

## Dense results (T = truth31 union recovery)

| seed | maxcopies | T(off) | T(on64) | T(on128) | T(indep) | indep-off | indep-on128 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 24120 | 104 | 0.99637 | 0.99637 | 0.99306 | 0.99306 | -0.00332 | 0.00000 |
| 24121 | 107 | 0.99792 | 0.99792 | 0.98323 | 0.98323 | -0.01469 | 0.00000 |
| 24122 | 109 | 0.99669 | 0.01715 | 0.99649 | 0.99649 | -0.00021 | 0.00000 |
| 24123 | 103 | 0.99719 | 0.99719 | 0.99115 | 0.99115 | -0.00604 | 0.00000 |
| 24124 | 101 | 0.99700 | 0.99700 | 0.98646 | 0.98646 | -0.01054 | 0.00000 |
| 24125 | 100 | 0.99596 | 0.99596 | 0.99462 | 0.99462 | -0.00135 | 0.00000 |
| 24126 | 99 | 0.99418 | 0.00000 | 0.98598 | 0.98598 | -0.00821 | 0.00000 |
| 24127 | 103 | 0.94782 | 0.99896 | 0.99781 | 0.99781 | +0.04999 | 0.00000 |
| 24128 | 103 | 0.99618 | 0.99618 | 0.99462 | 0.99462 | -0.00155 | 0.00000 |
| 24129 | 106 | 0.99979 | 0.99979 | 0.99553 | 0.99553 | -0.00426 | 0.00000 |
| 24130 | 104 | 0.99129 | 0.99129 | 0.97666 | 0.97666 | -0.01463 | 0.00000 |
| 24131 | 103 | 0.99461 | 0.99461 | 0.99005 | 0.99005 | -0.00456 | 0.00000 |

Means: off `0.9920836498`, indep `0.9904708812`, on64 `0.8318674371`,
on128 `0.9904708812`. The candidate equals on128 in T on 12/12 and in output
bytes on 9/12; the three byte differences (24120, 24125, 24127) have the same
T. Against on64 it is better on 24122 and 24126, worse on 24127 and equal on
the other nine.

## Mixture ladder (seed 24200, 800-copy top stratum)

| arm | T | score | contigs | longest | output sha256 |
|---|---:|---:|---:|---:|---|
| off | 0.06590 | 688.01 | 1 | 664 | `8b131465...` |
| on64 | 0.04812 | 510.83 | 1 | 493 | `a4726451...` |
| on128 | 0.04812 | 510.83 | 1 | 493 | `a4726451...` |
| clamp | 0.06590 | 688.01 | 1 | 664 | `c2cf8305...` |
| indep | 0.06590 | 688.01 | 1 | 664 | `c2cf8305...` |
| indep-r | 0.06590 | 688.01 | 1 | 664 | `c2cf8305...` |

The candidate is byte-identical to clamp, and equal in T to off with a
different FASTA. Both caps (64 and 128) reject the 800-copy placements and
score lower. This is the only arm where the semantics is distinguishable from
a cap raise, and it confirms H2 mechanically; the absolute T is low for every
arm, so it is weak quality evidence.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| V | **PASS**: V0 sealed binary digests; V1 21/21 rc 0; V2 determinism dense and mixture; V3 no-UMI identity `398455d0...`; V4 trace-indep == indep, one COPYDIST `entries=20800 cap=64 maxcopies=99 over=18600`, 14960 SEEDWEIGHT records; V5 all off T >= 0.5; V6 case manifests |
| P1 catastrophe-free | **PASS**: minimum indep T 0.97666 >= 0.9 |
| P2 mean non-inferior | **PASS**: 0.9904708812 >= 0.9900836498 |
| P3 mixture | **PASS**: 0.06590 >= 0.04812 - 0.001 |
| P4 not a cap raise | **PASS**: indep `c2cf8305...` != on128 `a4726451...` |
| P5 mechanism | **PASS**: seed 24127 improves over off by +0.04999 |

**Literal verdict: GO (`reasons = []`).**

## Interpretation (descriptive; does not change the rule)

- The extension-stage clamp alone explains the recovery: with maxcopies below
  128 the clamp and on128 extension decisions are identical, and on128
  recovered both cap-64 failures in the sealed v8 panel. The independent
  seed weighting did not move T on any of the 12 dense seeds relative to
  on128, and did not move bytes on the mixture case relative to clamp.
- The 14960 SEEDWEIGHT records on seed 24126 show the weighting is active,
  but it is downstream-neutral on this panel.
- P2 passes only by `0.000387`: the candidate is slightly worse than off on
  eleven seeds and much better on 24127, whose benefit is already present in
  on128.
- P3 compares arms that all recover under 7% of truth on the mixture ladder;
  it separates the cap arms but is not a high-quality assembly comparison.

## Limits

Native-only synthetic evidence on HXB2-derived truth, one insert length,
two pair depths and 14 cases. Exact UMI equality is the declared molecule
identity, bounded by existing collision/error pools. Matching is a structural
independence count, not a statistical proof that a placement is a true
fragment. The mixture ladder's one genome truth and low absolute recovery
limit how much quality difference is visible. No MiCall, container, physical
data, integrated frozen panel, RAM, timing, qualification, Psi, admission,
promotion or default-enablement claim is made. The feature stays default-off.

## Validation

- 21/21 arms rc 0, unique records, no retry; `SEAL.sha256` 21/21 OK before
  truth was opened.
- Determinism `indep-r == indep` on 24120 and on the mixture; no-UMI
  `indep-noumi` equals the sealed off-noumi digest; `trace-indep` equals
  `indep` on 24126.
- Rust: default 221, on64 235, clamp 234, independent 235 tests, 0 failed;
  `cargo fmt --all -- --check` rc 0.
- Focused Python tests `benchmarks.test_independent_support_v9`: 7/7 OK.
- `benchmarks/reference_isolation.py`: PASS.
- Bundle `SHA256SUMS`: verified rc 0 after writing.

## Artifacts

`PREDECLARATION-independent-support-v9-20261220.md` (commit `b82db581`),
`scripts/` runner, focused tests and scoring dump, seven binaries, `context/`
sealed v8 summary and case manifests with their verification logs, `out/` 21
sealed FASTA with `SEAL.sha256`, `runs.jsonl`, `summary.json`, `scoring.json`,
`case-manifests.json`, per-arm logs, `run.out`, this report and `SHA256SUMS`.
