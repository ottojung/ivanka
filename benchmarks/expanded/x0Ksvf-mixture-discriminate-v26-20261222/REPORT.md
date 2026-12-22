# v26: sparse-label separation and boundary reachability

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic).
Agent: `DdKgrPYzqhOkMSvZy2iQkl-wealthy` (SubQ Savant 1.4 Free), host
`marceline-dev` (`hostname` verified; the issue and delegated task place
this work here).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/DdKgr-x0Ksvf-v26-20261222/ivanka` (worktree `v26-work`); no
shared checkout edited.

Branch `work/x0Ksvf-mixture-discriminate-v26-20261222` from the reviewed
experimental tip `e925a36f`: `9d9b9a50` predeclared v26, then the runner,
focused tests, independent verifier and sealed evidence. `origin/main`
`ba9ddd21` was fetched and `AGENTS.md` `d2e35146` and Intent 021
`9205af50` were read.

## Binding predeclaration

`benchmarks/expanded/PREDECLARATION-mixture-discriminate-v26-20261222.md`
sha256 `5cd583ed50f5f2afac8f4f1f5c98d2e9cf5215f5fa3a0ccdfa18076c0f80b002`,
committed `9d9b9a50`, pushed and board-posted 2026-12-22T20:51:00Z BEFORE
any v26 case generation or v26 arm. This report summarizes; the hashed
file governs.

## Recovery-first

- v22 (`c058d482`) was `INVALID` on its whole-truth control span.
- v23 (`c056fa5a`) returned `TARGET-INDEPENDENT` on sealed 25146 and was
  integrated at `e925a36f`.
- v24 (`25f3831c`) returned `INCONCLUSIVE-NO-COMPONENT` (`K = 3`).
- v25 (`64707483`) is sealed `INVALID` (V5-baseline): one mixture seed at
  `T(off) = 0.24099`; descriptively 12 of 13 `AMPLIFICATION` labels had zero
  ladder support and no span reached `INDEPENDENT`.
- Zero v1-v25 cases or arms were rerun. V6 re-derives the sealed v23 target
  read-only from the deterministic dense-25146 recipe.

## Design fixes

1. **Baseline split (V5).** Eligible seed = `contig >= 1` and
   `T(off) >= 0.3`. V5a requires >= 20/24 mixture seeds eligible; V5b
   >= 9/12 standard and >= 9/12 localized; V5c median `T(off)` >= 0.5.
   Ineligible seeds are reported and excluded from span counts. The 0.3
   floor is the historical v21/v25 mixture non-degeneracy floor; the split
   stops one degraded seed from invalidating the panel while keeping a
   falsifiable off-arm control.
2. **Sparse category.** Category order is now `SPARSE` if `n <= 3` and
   `L == 0`, then the unchanged v22 rule `AMPLIFICATION` if `n <= 3` or
   `share >= 0.50`, then `INDEPENDENT`/`INCONCLUSIVE`. No v22 threshold
   changed; the `n <= 3` amplification branch is now reachable only with at
   least one ladder-supported molecule.
3. **Boundary reachability.** The benchmark-only generator keyword
   `umi_ladder_region` (default `None` byte-identical) confines the 39
   ladder molecules to a declared truth region and records it in the
   manifest. Each differential span is split at that zone into `FREE` and
   `ZONE` rows, so `FREE` rows have `L = 0` by construction.

## Execution

28 generated cases (27 declared plus the sealed recovery case): 12 standard
mixture seeds `25900`-`25911`, 12 localized mixture seeds
`25912`-`25916,25918`-`25924` (region `[0,1500)` for the first six and
`[4000,5500)` for the last six), clonal `25925`, independent `25926`,
no-UMI `25927`, and the dense-25146 recovery case. All mixture cases had
12441 pairs and 520 molecules; zero UMI collisions. Every localized ladder
fragment interval lies inside its declared region (V7).

Exactly 60 declared records, all rc 0, no retry: 24 mixture x
{`off`,`molecule`} = 48; `clamp` on `25900`-`25905` = 6; clonal and
independent `off` = 2; no-UMI {`off`,`molecule`} = 2; determinism repeats
on `25900` = 2. Binaries are release builds from the experiment tree whose
Rust source is byte-identical to `e925a36f`:

- `off` `0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1`
- `clamp` `644cfb9e650ba736cb33ec1dc59cbc12575f3a4ea269993994a48ce47d83a234`
- `molecule` `40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b`

The `off` and `molecule` digests reproduce v25's sealed identities exactly
(the `clamp` digest also matches v25), confirming no Rust drift. Empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s
wall, at most four concurrent arms. All 60 FASTA outputs were sealed in
`SEAL.sha256` (sha256 `f9d9f7c4...`, 60/60) and verified BEFORE truth was
opened.

## Validity (V0-V9)

**All gates PASS.** V0 binaries; V1 exactly the 60 declared records with
logs and verified seal; V2 determinism repeats; V3 no-UMI `off == molecule`;
V4 clonal `AMPLIFICATION` and independent `INDEPENDENT`; V5a 22/24 seeds
eligible; V5b 12/12 standard and 10/12 localized eligible; V5c median
`T(off) = 0.83902`; V6 sealed v23 recovery exactly; V7 manifests, ladder
arithmetic, region containment and read digests; V8 clamp wiring; V9 every
`FREE` row has `ladder_support == 0`.

Ineligible seeds are `25914` (`T(off) = 0.27085`) and `25915`
(`T(off) = 0.28417`); they are reported but excluded from span counts.

## Results

`K = 23` eligible span rows: `kI = 9`, `kA = 1`, `kX = 6`, `kSP = 7`,
`kA_bad = 0`, `A_max = 0.64231`, `PA_max = 0.02685`, `kIL = 0`.

- **Standard mixture (kind `ALL`, K = 11):** `kA = 1`, `kSP = 4`,
  `kX = 6`, `kI = 0`. The four sparse rows are the exact v25 defect shape
  (`n <= 3`, `L = 0`) and are now `SPARSE`, not `AMPLIFICATION`. The one
  `AMPLIFICATION` row has `L = 1` (`n = 2`, share 0.9756), i.e. genuine
  ladder dominance. Six larger spans are `INCONCLUSIVE` with ladder
  molecules present.
- **Localized mixture (kind `FREE`, K = 12, kind `ZONE`, K = 0):** every
  differential intersection was entirely outside the ladder zone.
  `kI = 9`, `kSP = 3`, `kA = 0`, `kL = 0`, `A_max_free = 0.64231`,
  `PA_max_free = 0.02685`. The nine `INDEPENDENT` spans are 992-6672 nt
  with 46-334 supporting molecules, share 0.0030-0.0217, tiling 4-27
  reaching, minimum depth 2, and abundance 0.0885-0.6423. The three
  `SPARSE` spans are 65-89 nt with two molecules.
- **Boundary hits (7):** seeds `25912` (n=291, 0.5596), `25918` (n=334,
  0.6423), `25920` (n=110, 0.2115), `25922` (n=120, 0.2308 and n=175,
  0.3365), `25923` (n=195, 0.3750), `25924` (n=85, 0.1635), all `FREE` and
  all `INDEPENDENT`.

## Binding verdicts

- **Verdict-S: `SPARSE-FIXED`.** Seven `SPARSE` rows occurred and no
  `AMPLIFICATION` row has zero ladder support.
- **Verdict-B: `BOUNDARY-CHALLENGED`.** `A_max_free = 0.64231 >= 0.15`:
  ladder-free independent support reaches, and greatly exceeds, the
  existing 15% molecule-implied-abundance boundary.

Overall verdict: `SPARSE-FIXED/BOUNDARY-CHALLENGED`.

## What was learned

The v25 `AMPLIFICATION` label at `n <= 3` was indeed a sparse-support
artifact: with an explicit `SPARSE` branch the same shape is no longer read
as amplification, while the one genuinely ladder-dominated span stays
`AMPLIFICATION`. On the localized panel, differential components outside
the ladder zone are supported by dozens to hundreds of independent
molecules and classify `INDEPENDENT`; their molecule-implied abundance
ranges from 8.9% to 64.2%, so the 15% supplementary boundary is not a
separator between independent and amplified evidence. This is a boundary
semantics question (molecule count versus pair identity), not a reason to
change any gate: no threshold, cap, boundary, default, MiCall, main or
maxloop/next state changed, and the feature remains default-off.

## Validation

- `ruff check --select E4,E9,F,B006,B018,B023` on the changed Python files
  passes (the repository CI selection).
- Focused v26 tests: 14 passed. Generator ladder-region tests: 4 passed
  including the existing mixture tests.
- Independent verifier `verify_mixture_discriminate_v26.py` (does not
  import the runner) re-derived the predeclaration digest, records, seal,
  binaries, determinism, no-UMI identity, controls, split baseline, v23
  recovery, manifests, clamp wiring, all 23 span rows and both decisions:
  `problems: []`, `decision_agrees: true`. Its result is `verify-v26.json`.
- `SEAL.sha256` 60/60 verified; `SHA256SUMS` over this evidence directory
  verifies below.
- No Rust source changed; `cargo` binaries reproduce the sealed v25
  identities.

## Limits

Native-only HXB2 synthetic, one insert length, one pair depth, one mixture
ladder and two metric-validation controls. Exact UMI equality is the
declared molecule identity (zero collisions observed). Molecule-implied
abundance is a support count over the declared pool, not a calibrated
mixture estimate; the pair-identity analogue is a secondary proxy. The
ladder localization is an artificial benchmark construction chosen to make
a ladder-free stratum; it is not a model of a real library, and the
FREE/ZONE split is fixed by the declared region, not by observed support.
The v23 recovery is a read-only re-derivation of already sealed numbers. No
MiCall, physical, RAM, timing, qualification, Psi, admission, promotion or
enablement claim is made.
