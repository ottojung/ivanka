# v27: the referent of the 15% supplementary boundary and its gate consumption

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic).
Agent: `tGpXFb7NFeoNCCYArR5jRp-arteritis` (SubQ Savant 1.4 Free), host
`marceline-dev` (`hostname` verified; the issue and delegated task place
this work here).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/tGpXFb7-x0Ksvf-v27-20261222/ivanka`; no shared checkout
edited.

Branch `work/x0Ksvf-boundary-semantics-v27-20261222` from the sealed v26
tip `4c25ccce`: `2516fa63` predeclared v27, then the runner, focused tests,
independent verifier and sealed evidence. `origin/main` `78b6d420` was
fetched and `AGENTS.md` `d2e35146` and Intent 021 `9205af50` were read
(both byte-identical to the v26 main `ba9ddd21`).

## Binding predeclaration

`benchmarks/expanded/PREDECLARATION-boundary-semantics-v27-20261222.md`
sha256 `22bbbd013ff6ec92c83b265adafa38491956440c7e69eed15db16dd45a32e734`,
committed `2516fa63`, pushed and board-posted 2026-12-22T21:22:46Z BEFORE
any v27 case generation or v27 arm. This report summarizes; the hashed
file governs.

## Recovery-first

- v26 (`5cd583ed`) is sealed `SPARSE-FIXED/BOUNDARY-CHALLENGED`. Its
  evidence `SHA256SUMS` 131/131 and `SEAL.sha256` 60/60 were verified
  read-only before the predeclaration hash; zero v26 cases or arms were
  rerun.
- v25 and earlier lines are context, not reinterpreted.
- The sealed v26 binaries were reused read-only because the Rust source
  is byte-identical to `e925a36f` (`git diff e925a36f HEAD -- src
  Cargo.toml Cargo.lock build.rs source_lints tests` empty).

## Design

The 15% supplementary boundary is implemented on distinct pair
identities (`choice::additional(..., 15)` and `threshold::near_boundary`).
v26 showed a ladder-free `INDEPENDENT` span can reach 64% in molecule
count (`A = n/520`) while staying at 2.7% in pair abundance
(`PA = copies_support/total_pairs`). v27 asks which quantity is the
boundary's referent and whether any gate may consume the molecule reading,
using two probe classes on a fresh block:

- **F probes** (`K_F = 7`): `FREE` differential spans classified
  `INDEPENDENT`; ladder-free by construction (`V8`), so genuinely
  independent fragment evidence.
- **Z probes** (`K_Z = 10`): the declared ladder region itself classified
  directly; all 39 ladder molecules lie inside it (`V9`), and 11960 of
  12441 pair copies are the amplification ladder.

A currency separates the classes if its 15% threshold is met more often on
F than on Z.

## Execution

12 localized mixture cases (`26007`-`26018`, 12441 pairs, 520 molecules,
ladder confined to `[0,1500)` on `26007`-`26012` and `[4000,5500)` on
`26013`-`26018`), clonal `26019`, independent `26020`, no-UMI `26021`, and
the dense-25146 recovery case. All 15 declared seeds were freshness-
searched with zero hits before the hash. Zero UMI collisions in every
case.

Exactly 30 declared records, all rc 0, no retry: 12 mixture x
{`off`,`molecule`} = 24; clonal and independent `off` = 2; no-UMI
{`off`,`molecule`} = 2; determinism repeats on `26007` = 2. Binaries
(sealed v26):

- `off` `0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1`
- `molecule` `40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b`

Empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400,
`RLIMIT_CORE` 0, 900 s wall, at most four concurrent arms. All 30 FASTA
outputs were sealed in `SEAL.sha256` (sha256
`a7d1b496b36565e716d6183de116eaf7a6e9cf0049d16708cbeed7091fb7583d`,
30/30) and verified BEFORE truth was opened.

## Validity (V0-V9)

**All gates PASS.** V0 binaries; V1 exactly the 30 declared records with
logs and verified seal; V2 determinism repeats; V3 no-UMI
`off == molecule`; V4 clonal `AMPLIFICATION` and independent
`INDEPENDENT`; V5a 10/12 localized seeds eligible; V5b median
`T(off) = 0.84362`; V6 sealed v23 recovery exactly; V7 manifests, ladder
arithmetic, region containment and read digests; V8 every `FREE` row has
`ladder_support == 0`; V9 every Z probe has `ladder_support == 39` and
`copies_support >= 11960`.

Ineligible seeds are `26011` and `26017`; they are reported and excluded
from probe counts.

## Results

- `FREE` rows `K_free = 11`: `kI = 7`, `kSP = 4`, `kA = 0`, `kX = 0`,
  `kL = 0`. `A_max_free = 0.40577`, `PA_max_free = 0.01696`.
- Three `INDEPENDENT` F probes cross the 15% molecule boundary
  (`n = 211`, `183`, `153`; `A = 0.4058`, `0.3519`, `0.2942`), each at
  `PA = 0.0170`, `0.0147`, `0.0123`. Four others do not cross in `A`
  (`n = 29`, `42`, `68`, `19`; `A = 0.0558`, `0.0808`, `0.1308`, `0.0365`).
- Every F probe has `PA < 0.15` (indeed `< 0.02`): a ladder-free span has
  at most 481 independent molecules, so `PA <= 0.03866` by construction.
- Every Z probe crosses both boundaries: `n = 98`-`134` (39 ladder plus
  59-95 independent molecules), `A = 0.1885`-`0.2577`,
  `PA = 0.9661`-`0.9690`.

Aggregates: `fA = 3/7 = 0.42857`, `fP = 0`, `zA = 10/10 = 1.0`,
`zP = 10/10 = 1.0`, `sepA = -0.57143`, `sepP = -1.0`.

## Binding verdict

**`NEITHER-SEPARATES`**: neither currency separates known-independent from
ladder-dominated evidence at 15%. The molecule count calls the ladder
region "large" because 39 amplified molecules plus dozens of independent
ones overlap it, and the pair count calls it "large" because the ladder
carries 96% of pair mass; meanwhile most ladder-free independent spans are
"small" in pair count. No gate may therefore consume either reading as an
independence or abundance test, and the existing pair-identity boundary
remains a historical size heuristic only.

## What the evidence supports and does not

Supports, on this fresh block: the boundary's two candidate referents
disagree in both directions; molecule count does not isolate independent
evidence (the amplification-dominated zone exceeds 15% in molecule count on
10/10 probes); pair identity does not isolate independent evidence either
(all 10 ladder probes exceed 15% while 7/7 independent spans stay below).
It does not support any gate, cap, threshold, boundary, default, MiCall,
main or maxloop/next change; none was made. It does not claim that
`n/520` is a calibrated abundance, that the classifier's `INDEPENDENT`
label on a zone probe means independent evidence, or that the mixture
panel models a real library.

## Predictions versus outcome

- P1 (V holds): confirmed.
- P2 (`K_F >= 5`): confirmed (`K_F = 7`).
- P3 (`fA >= 0.5`): falsified (`fA = 0.4286`, 3/7).
- P4 (`fP == 0`): confirmed.
- P5 (`zA >= 0.5`, `zP == 1.0`): confirmed (`1.0`, `1.0`).
- P6 (`NEITHER-SEPARATES`): confirmed.
- P7 (`A_max_free >= 0.15`, `PA_max_free < 0.05`): confirmed
  (`0.40577`, `0.01696`).

## Validation

- Focused v27 tests: 11 passed.
- Canonical Python suite (`PYTHONPATH=benchmarks python -m unittest
  discover -s benchmarks -p 'test_*.py'`): 2501 tests OK under the pinned
  dependencies. `ruff` CI selection on the changed Python files passes.
- Independent verifier `verify_boundary_v27.py` (does not import the v27
  runner) re-derived records, seal, binaries, determinism, no-UMI
  identity, controls, baseline split, v23 recovery, manifests, all
  `FREE`/`ZONE` rows, all Z probes and the decision: `problems: []`,
  `decision_agrees: true`. Its result is `verify-v27.json`.
- `SEAL.sha256` 30/30 verified; `SHA256SUMS` over this evidence directory
  verifies below.
- No Rust source changed; no Rust build was made.

## Limits

Native-only HXB2 synthetic, one insert length, one pair depth, one mixture
ladder and two metric-validation controls. Exact UMI equality is the
declared molecule identity (zero collisions observed). Molecule-implied
abundance is a support count over the declared pool, not a calibrated
mixture estimate. The Z probe is a declared interval, not a selected
component; its classifier fields are descriptive. The ladder localization
is an artificial construction, not a real library model, and the FREE/ZONE
split is fixed by the declared region, not by observed support. No MiCall,
physical, RAM, timing, qualification, Psi, admission, promotion or
enablement claim is made. The feature stays default-off.
