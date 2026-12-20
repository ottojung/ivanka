# v10: seed-weighting versus extension-clamp attribution

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `lbJTUo2pptlTzRHQ8EP0mY-oily`.
Host: `marceline-dev` (`hostname` verified).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/lbJTUo2-x0Ksvf-jackpot-v10-20261220/ivanka`; no shared checkout
edited. Evidence root: `/workspace/lbJTUo2-x0Ksvf-jackpot-v10-20261220/evidence`.

## Verdict

**Binding verdict: INVALID, named gate `V3-no-umi-identity`. No binding
attribution claim is made.**

V3 as predeclared required the three no-UMI arms to have the sealed v8
no-UMI digest `398455d0...`. The declared no-UMI case is a FRESH case
(seed 24351), so its assembly is necessarily a different sequence
(`02789932...`) than the sealed v8 case 24132. The three no-UMI arms are
mutually byte-identical, which is the substantive no-UMI identity, but the
cross-case digest comparison in V3 cannot hold for a fresh case. This is a
control-specification error in the predeclaration, not a feature or case
defect; the predeclared gate is not reinterpreted after the fact.

**Descriptive result (does not change the binding rule).** The extension
clamp alone reproduces the candidate exactly in truth recovery on all 18
dense seeds (`T(ext) == T(indep)` 18/18), while the independent seed
weighting alone is catastrophic on 7/18 seeds (`T(seed) < 0.9`, seven at or
near zero) and never equals the candidate (`T(seed) == T(indep)` 0/18). On
the one cap-64 catastrophe both single changes recovered. The evidence
therefore points to the extension clamp, not the matching seed weighting,
as what explains the v9 recovery; this is not a binding v10 claim.

## Recovery-first

- v9 bundle `/tmp/opencode/sSweVPzp-x0Ksvf-jackpot-v9-20261220/evidence`:
  `sha256sum -c SHA256SUMS` 68/68 OK, rc 0, before any v10 work. Its 21
  sealed arms were NOT rerun.
- v9 branch tip `work/x0Ksvf-independent-support-v9-20261220` re-verified as
  `c010b63009bfd8f89c6202e84c998f5e9f035181`.
- v9 sealed context read from the verified bundle: `indep` T equals `on128`
  T on 12/12 dense seeds (mean `0.9904708812` both), mixture `indep` is
  byte-identical to `clamp` (`c2cf8305...`), and the two cap-64 catastrophes
  were 24122 and 24126. The matching weighting was downstream-neutral, so
  v9 left the recovery unattributed between its two simultaneous changes.

## Base, predeclaration and placement

- `origin/main` fetched: `8eec45eef6bdd423749361725221bfae7a36ca99`.
  AGENTS.md at it `a51b6a63...`; Intent 021 `9205af50...`.
- Base: `c010b63009bfd8f89c6202e84c998f5e9f035181` (v9 tip); its AGENTS.md
  is `552756a8...` and Intent 021 is the same `9205af50...`.
- Predeclaration
  `PREDECLARATION-copy-attribution-v10-20261220.md` sha256
  `23684b92ce503308c7e1040fcf0909283357a5e22294cec462660d6efc1916cb`,
  committed `55d86a2f` and board-posted **2026-12-20T15:10:26Z before any
  v10 case generation or v10 arm**.
- Work branch: `work/x0Ksvf-copy-attribution-v10-20261220`.

## Implementation

Two new default-off features on the v9 line:
`umi-copy-seed-independent` enables only the maximum-matching seed support
(`max(min(reads, 64*I), 15*I)`), leaving the extension gate at ordinary raw
cap rejection; `umi-copy-extension-clamp` enables only the extension clamp,
leaving the seed gate at ordinary raw cap rejection. `umi-copy-independent`
now implies `umi-copy-seed-independent` as well as `umi-copy-clamp`, so its
v9 meaning is unchanged. Commit `08d6e6cf` (Otto-signed, agent co-author
trailer, `verify-otto-commit` OK).

## Binaries (release, locked)

| arm | features | sha256 |
|---|---|---|
| off | none | `6c84df3c...` |
| on64 | strand experiment | `ada12604...` |
| on128 | `umi-copy-cap-128` | `cb335bc8...` |
| clamp | `umi-copy-clamp` | `f8ec3028...` |
| indep | `umi-copy-independent` | `2140d7de...` |
| seed | `umi-copy-seed-independent` | `9ece07c4...` |
| ext | `umi-copy-extension-clamp` | `9691da9f...` |
| trace_seed | seed + `umi-decision-trace` | `25954deb...` |
| trace_ext | ext + `umi-decision-trace` | `65c552bf...` |

The four pristine-`84611ff` binaries are byte-identical to their sealed
v7/v8/v9 predecessors (V0). The v10 `indep` digest differs from the v9 build,
but on an undeclared scratch case the v9 sealed `indep` binary and the v10
`indep` binary produce byte-identical FASTA (`046fad65...`), so the refactor
preserves the v9 candidate semantics.

## Cases

- Dense: 18 fresh seeds `24300`-`24317`, 40000 pairs, 520 molecules,
  `jackpot` pool.
- Mixture ladder: fresh seed `24350`, 520 molecules, 12441 pairs
  (481 independent + 13x800 + 13x80 + 13x40), top copies 800.
- No-UMI: fresh seed `24351`, 2000 pairs.
- All 20 seeds freshness-searched before the predeclaration hash (no
  `PREDECLARATION` occurrence, no case directory, no `origin/main`
  occurrence). Every read digest is verified against its manifest.

## Arms

140 declared records, no retry: 18 dense seeds x 7 arms (126), `ext` repeat
on 24300, `trace_seed` and `trace_ext` on 24300, three no-UMI arms, and eight
mixture arms. Every invocation used reads only, an empty child environment,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall.

The host SIGKILLed the first launch after three completed records (the
cgroup was near its memory limit). The identical command was relaunched; the
runner skipped only the three digest-verified records, so no arm ran twice.
`context/runs.pre-kill.jsonl` preserves the three pre-kill records.

## Validity

| gate | result |
|---|---|
| V0 sealed binary digests | **PASS** (off/on64/on128/clamp exact) |
| V1 140/140 rc 0 with logs | **PASS** |
| V2 ext repeat determinism | **PASS** |
| V3 no-UMI identity | **FAIL**: arms are mutually identical `02789932...`, but not the sealed v8 case digest `398455d0...` |
| V4 trace-seed wiring | **PASS**: FASTA == seed, one COPYDIST, 14838 SEEDWEIGHT, zero SEEDDEC-cap |
| V5 trace-ext wiring | **PASS**: FASTA == ext, one COPYDIST, 78828 SEEDDEC-cap |
| V6 dense off baseline | **PASS** (all off T >= 0.99) |
| V7 record completeness | **PASS** (140 unique declared labels) |

## Dense results (T = truth31 union recovery)

| seed | off | on64 | on128 | clamp | indep | seed | ext |
|---|---:|---:|---:|---:|---:|---:|---:|
| 24300 | 0.99015 | 0.99015 | 0.97979 | 0.97979 | 0.97979 | 0.99015 | 0.97979 |
| 24301 | 0.99865 | 0.99865 | 0.99698 | 0.99698 | 0.99698 | 0.99865 | 0.99698 |
| 24302 | 0.98976 | 0.98976 | 0.98810 | 0.98810 | 0.98810 | 0.00000 | 0.98810 |
| 24303 | 0.99781 | 0.99781 | 0.99490 | 0.99490 | 0.99490 | 0.99781 | 0.99490 |
| 24304 | 0.99823 | 0.00000 | 0.99282 | 0.99282 | 0.99282 | 0.99823 | 0.99282 |
| 24305 | 0.99179 | 0.99179 | 0.98733 | 0.98733 | 0.98733 | 0.00000 | 0.98733 |
| 24306 | 0.99771 | 0.99771 | 0.99521 | 0.99521 | 0.99521 | 0.00000 | 0.99521 |
| 24307 | 1.00000 | 1.00000 | 0.99813 | 0.99813 | 0.99813 | 1.00000 | 0.99813 |
| 24308 | 0.99169 | 0.99169 | 0.98763 | 0.98763 | 0.98763 | 0.99169 | 0.98763 |
| 24309 | 0.99303 | 0.99303 | 0.98908 | 0.98908 | 0.98908 | 0.99303 | 0.98908 |
| 24310 | 0.99606 | 0.99606 | 0.99482 | 0.99482 | 0.99482 | 0.99606 | 0.99482 |
| 24311 | 0.94758 | 0.99750 | 0.99636 | 0.99636 | 0.99636 | 0.99750 | 0.99636 |
| 24312 | 0.99917 | 0.99917 | 0.99302 | 0.99302 | 0.99302 | 0.99917 | 0.99302 |
| 24313 | 0.99483 | 0.99483 | 0.99131 | 0.99131 | 0.99131 | 0.00269 | 0.99131 |
| 24314 | 0.99803 | 0.99803 | 0.99503 | 0.99503 | 0.99503 | 0.00922 | 0.99503 |
| 24315 | 0.99865 | 0.99865 | 0.99679 | 0.99679 | 0.99679 | 0.00000 | 0.99679 |
| 24316 | 0.99730 | 0.99730 | 0.99065 | 0.99065 | 0.99065 | 0.00000 | 0.99065 |
| 24317 | 0.99824 | 0.99824 | 0.99576 | 0.99576 | 0.99576 | 0.99824 | 0.99576 |

Means: off `0.993260`, on64 `0.940576`, on128 `0.992428`, clamp
`0.992428`, indep `0.992428`, seed `0.609580`, ext `0.992428`.

Exact-equality counts over the 18 seeds:

| comparison | T equal | digest equal |
|---|---:|---:|
| indep vs on128 | 18/18 | 13/18 |
| ext vs indep | 18/18 | 4/18 |
| clamp vs on128 | 18/18 | 18/18 |
| ext vs on128 | 18/18 | 8/18 |
| seed vs indep | 0/18 | 0/18 |

Catastrophe set (`T(on64) < 0.5`): only seed 24304. Its class, by the
predeclared rule, is `BOTH` (seed 0.99823 and ext 0.99282 both >= 0.9),
which under the fixed rule would map to **BOTH-SUFFICIENT** if V held. The
no-UMI failure means that rule is never applied.

Descriptive necessity table (not a predeclared gate): the candidate is safe
(`T(indep) >= 0.9`) on all 18 seeds. Removing the extension clamp
(seed-only) loses safety on 7 seeds; removing the seed weighting (ext-only)
loses safety on 0 seeds.

## Mixture ladder (seed 24350)

| arm | T | contigs | longest | output sha256 |
|---|---:|---:|---:|---|
| off | 0.52492 | 3 | 2204 | `263cff98...` |
| on64 | 0.99303 | 1 | 9572 | `742b7f9b...` |
| on128 | 0.99303 | 1 | 9572 | `742b7f9b...` |
| clamp | 0.99303 | 1 | 9572 | `d7eac4a7...` |
| indep | 0.99303 | 1 | 9572 | `d7eac4a7...` |
| seed | 0.99303 | 1 | 9572 | `d7eac4a7...` |
| ext | 0.99303 | 1 | 9572 | `d7eac4a7...` |

Gates: M0 baseline informative PASS (`off` T 0.52492, 3 contigs); M1 cap 128
binds PASS; M2 cap 64 harms **FAIL** (cap 64 improves `off` from 0.52492 to
0.99303); M3 not a cap raise PASS. With V invalid no mixture verdict is
bound; descriptively the mixture is `MIXTURE-CAP64-NEUTRAL` and the 800-copy
stratum still separates clamp-like semantics (`d7eac4a7...`) from cap 128
(`742b7f9b...`).

## Interpretation (descriptive; does not change the rule)

- The extension clamp is the only single change that is never catastrophic:
  `ext` equals the candidate's T on every dense seed and on the mixture.
- The matching seed weighting alone is catastrophic on 7/18 dense seeds
  even though the candidate is safe on all of them; it is not what makes the
  v9 recovery safe.
- On the one cap-64 catastrophe both single changes recover, so the exact
  catastrophe alone is over-determined; the all-seed safety comparison is
  what separates them.
- `clamp` is byte-identical to `on128` on 18/18, consistent with every
  placement copy being below 128 on this dense regime.

## Limits

Native-only synthetic evidence on HXB2-derived truth, one insert length, two
pair depths and 20 cases. Exact UMI equality is the declared molecule
identity, bounded by existing collision/error pools. Matching is a
structural independence count, not a statistical proof that a placement is
a true fragment. The mixture has one genome truth and its ladder is a
generator constant. No MiCall, container, physical data, integrated frozen
panel, RAM, timing, qualification, Psi, admission, promotion or
default-enablement claim is made. The feature stays default-off.

## Smallest next experiment

A corrected replication with a NEW predeclaration: V3 becomes mutual no-UMI
identity among the arms on the fresh no-UMI case (the cross-case sealed
digest cannot apply to a fresh case), everything else unchanged, on fresh
dense seeds. If the goal is a sharper rule than the catastrophe-only classes,
predeclare the all-seed necessity comparison (candidate-safe seeds where
each single-change arm loses safety) before the run.

## Validation

- 140/140 arms rc 0, unique labels, no retry; `SEAL.sha256` 140/140 verified
  before truth was opened.
- Rust: default 221, on64 235, clamp 234, independent 235, seed-only 237,
  ext-only 234, both 235 tests, 0 failed; `cargo fmt --all -- --check` rc 0;
  clippy denied categories clean; focused Python 15/15;
  `benchmarks/reference_isolation.py` PASS.
- Bundle `SHA256SUMS`: verified rc 0 after writing.

## Artifacts

`PREDECLARATION-copy-attribution-v10-20261220.md` (commit `55d86a2f`),
`scripts/` runner and focused tests, nine binaries, `context/` v9 check and
excerpt plus the pre-kill records, `out/` 140 sealed FASTA with
`SEAL.sha256`, `runs.jsonl`, `summary.json`, `scoring.json`,
`case-manifests.json`, per-arm logs, `run.out`, this report and
`SHA256SUMS`.
