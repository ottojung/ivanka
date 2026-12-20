# v7: cap semantics (reject versus clamp) on dense-jackpot starvation

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `1CF3eEmoMRvyE30vbZc2fs-acts`.
Host: `marceline-dev` (`hostname` verified).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/ivanka`; no shared
checkout was edited. Evidence root:
`/tmp/opencode/1CF3eEmo-x0Ksvf-pcr-jackpot-20261220/evidence`.

## Verdict

**V6-DEFECT-NOT-REPRODUCED**, named reason `on64-recovers-truth` (the
predeclared literal verdict). On a fresh deep dense-jackpot seed, cap-64
rejection did not starve the assembly: `on64` produced one contig recovering
99.459% of truth 31-mers, identical in score and truth to `off`. The
predeclared semantics comparison therefore makes no claim: clamp cannot be
credited with recovery when the reject arm already recovers. Read as a
GO/NO-GO for the hypothesis "rejecting over-cap placements is what starves the
assembly", this is a **NO-GO on this seed** with the precise blocker that the
v6 catastrophic case did not reproduce. It is not evidence that rejection is
harmless in general, and the semantics question remains open.

## Recovery-first

- The v6 evidence bundle at
  `/tmp/opencode/PNgFSKF-x0Ksvf-cap64-jackpot-20261220/evidence` was verified
  read-only with `sha256sum -c SHA256SUMS`: 42/42 entries OK, rc 0, before
  any v7 work (the predecessor handoff text said 41 at its time; the current
  bundle has 42 entries, all verified). Its seven sealed arms were **not**
  rerun and no v6 output was reused as a v7 arm.
- The v6 branch `work/x0Ksvf-cap64-boundary-v6-20261220` at `aee37d6` was
  the v7 base; its report and predeclaration were read, not recomputed.

## Base, predeclaration and placement

- `origin/main` fetched before the predeclaration: `f91a7cb2d6a2c0178cea6d8566e69d04173a7cfc`.
  AGENTS.md `a51b6a635a8ea1df875e8299648cab22f988d4baba02432802a0ec80cd523bf6`
  and `docs/intents/021-alignment-ram-qualification.md`
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read at it.
- The cap feature is absent from `origin/main`; the experiment is based on the
  unmerged x0Ksvf line tip `aee37d6d69cc11b3c25e0dbc77da2f1beb84a808`
  (`d51527f` plus v6 document commits; `git diff d51527f aee37d6 -- src Cargo.toml`
  empty).
- Predeclaration `PREDECLARATION-cap-semantics-v7-20261220.md` sha256
  `34b440e8cf7d2be172676361e2a15a4962282f82345962135bd764cbecb18782`,
  board-posted 2026-12-20T12:14:46Z **before** any v7 case generation or arm,
  committed as `4b444264ee712c2ac718b08feb7641c7cf549893` (Otto-signed) and
  pushed; remote tip matched at handoff.
- Work branch: `work/x0Ksvf-cap-semantics-v7-20261220`.

## Implementation

`umi-copy-clamp` is a new default-off compile-time feature implying
`umi-multimolecule-strand-experiment`. In both UMI admissibility gates
(seed-stage `Coordinates::admissible`, extension-stage `molecule::admissible`)
the per-`(molecule, coordinate)` count compared with `COPY_CAP` becomes
`min(copies, COPY_CAP)`. Grouping, the two-different-molecules-at-two-
different-coordinates pairing requirement, the disabled singleton relaxation
and the cap value are unchanged. Under clamp no non-empty group is excluded by
the cap.

Tests: `cargo test --bin ivanka` default 221 passed; with
`umi-multimolecule-strand-experiment` 235 passed; with clamp 234 passed (the
two new clamp tests pass and the three tests asserting rejection are
`cfg`-gated off only in the clamp build). `cargo fmt --check` rc 0; the CI
clippy deny set rc 0 with the clamp feature. `benchmarks/reference_isolation.py`
PASS.

## Binaries (release, from `aee37d6`)

| arm | features | sha256 |
|---|---|---|
| off | none | `6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854` |
| on64 | `umi-multimolecule-strand-experiment` | `ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9` |
| on64clamp | `umi-multimolecule-strand-experiment`,`umi-copy-clamp` | `f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086` |
| on128 | `umi-copy-cap-128` | `cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f` |
| trace | `umi-decision-trace` | `bf40605f328054c25b3bb0544a77e3ad6f0d45ca6c8d6e1b0766be514ccd6d09` |
| traceclamp | `umi-copy-clamp`,`umi-decision-trace` | `17c546b47381e5b5a4e9ae340024fbfaaa7139298caa80c99f13ab6cea3925eb` |

Every invocation was exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s
wall and no retries.

## Cases (fresh)

Fixed 270-base inserts, unchanged `generate_case`:

- dense: seed **24002**, 40000 pairs, pool `jackpot`, 520 molecules; R1
  `386b4352...`, R2 `95b66ecc...`, truth `910c9afd...`, labels `d5b13f9d...`.
- no-UMI: seed **24003**, 2000 pairs; R1 `1360253c...`, R2 `41db3d96...`,
  truth `6f0131c2...`.

Both seeds were searched in all 258 `PREDECLARATION*` files under
`/workspace` and `/tmp/opencode` (word-boundary) and in the experiment-line
tree and `origin/main`: no occurrence. Read digests were verified against the
manifests before any arm.

## Arms and sealed results (9 unique records, no retry)

Dense case:

| arm | contigs | longest | score | fraction | truth31 | FASTA sha256 |
|---|---:|---:|---:|---:|---:|---|
| off | 1 | 9587 | 9946.05 | 0.99461 | 0.99459 | `e4f3e7a8...` |
| on64 | 1 | 9587 | 9946.05 | 0.99461 | 0.99459 | `87979d99...` |
| on64clamp | 1 | 9578 | 9936.72 | 0.99367 | 0.99365 | `cf85b9ce...` |
| on64clamp-r | 1 | 9578 | 9936.72 | 0.99367 | 0.99365 | `cf85b9ce...` |
| on128 | 1 | 9578 | 9936.72 | 0.99367 | 0.99365 | `cf85b9ce...` |
| trace | 1 | 9587 | 9946.05 | 0.99461 | 0.99459 | `87979d99...` |
| traceclamp | 1 | 9578 | 9936.72 | 0.99367 | 0.99365 | `cf85b9ce...` |

No-UMI control: `off` and `on64clamp` both `7c2fa825...`, 330 bytes, one
311 nt contig, truth 0.02930 (low, as expected for a 2000-pair no-UMI case).

All nine arms exited 0. `SEAL.sha256` verifies 9/9. `on64clamp` and
`on64clamp-r` are byte-identical; the no-UMI pair is byte-identical;
`trace == on64` and `traceclamp == on64clamp`.

## Trace diagnostics (sealed stderr)

- Reject trace: `COPYDIST entries=20800 cap=64 maxcopies=103 over=19080`, so
  1720 groups are at or below cap 64. Rejection reasons: `cap` 77605,
  `single-molecule` 7599, `single-coordinate` 6; maximum `EXTDEC` maxcopies
  96. Label-derived `pmax` is 103 (median 77), equal to the COPYDIST maximum.
- Clamp trace: `cap` 0, `single-molecule` 75665, `single-coordinate` 200.
  E4 holds: clamp removes every cap-class rejection, while reject has many.

## Binding decision (exactly as predeclared)

| gate / state | result |
|---|---|
| V validity | **PASS**: V1 all rc 0; V2 one COPYDIST each; V3 determinism; V4 no-UMI identity; V5 trace wiring; V6 baseline non-degenerate; V7 E5 applicable and holds |
| B cap binds | **YES**: maxcopies 103 > 64, over 19080 > 0, cap lines 77605 > 0, ON128 digest differs from ON64 |
| clamp equals reject | **NO** (`cf85b9ce...` vs `87979d99...`) |
| `T64 >= 0.5` | **YES** (0.99459) |

**Literal verdict: V6-DEFECT-NOT-REPRODUCED (`on64-recovers-truth`).**

## Predictions

- P1 (V holds): **confirmed**.
- P2 (B holds): **confirmed** (maxcopies 103).
- P3 (`T64 < 0.5`, v6 catastrophic result reproduces): **falsified**
  (`T64 = 0.99459`).
- P4 (`Tc >= 0.9` and verdict REJECTION-CAUSES-STARVATION): the numerical
  part holds (`Tc = 0.99365`) but the verdict clause is **falsified** by P3.
- P5 (`on128 == on64clamp`): **confirmed** (E5 applicable, byte-identical).

## Interpretation (descriptive; does not change the rule)

- Cap 64 was binding and did change the output (`on64 != on128`), yet it did
  not starve this seed: OFF and ON64 have the same score and truth, and
  ON128/CLAMP are slightly lower (truth 0.99365 versus 0.99459). Rejection was
  not harmful here; clamping provides no advantage.
- Because `on128 == on64clamp` exactly, the clamp arm adds no information
  beyond the cap-128 relief arm on this seed. The v6 empty assembly is not a
  general cap-64 dense-jackpot property; it is seed-specific, and one seed
  cannot estimate its frequency.
- The semantics question ("is rejection what starves?") is therefore
  unresolved, not answered negatively: there was no starvation to attribute.

## Next bounded question (not run)

A new predeclaration for a multi-seed replication (several fresh dense seeds)
would first estimate how often the catastrophic cap-64 empty occurs before any
reject-versus-clamp attribution. Not run here: the v7 stop rule forbids seed
shopping or widening after the result.

## Limits

Native-only synthetic evidence: one HXB2-derived truth, one insert length,
one fresh dense seed and one pair depth. Exact UMI equality is the declared
molecule identity, bounded by the existing collision/error pools. `COPYDIST`
bounds seed-stage copies; `EXTDEC` records only rejected extension decisions.
Clamp deliberately admits amplification-dominated placements at bounded
weight, so it is a diagnostic, not a production rule. No MiCall, container,
physical data, integrated frozen panel, RAM, timing, qualification, Psi,
admission, promotion or default-enablement claim is made. The feature stays
default-off and no integration is proposed.

## Validation

- 9/9 arms rc 0, 9 unique records, no retry; `SEAL.sha256` 9/9 OK before
  truth was opened.
- Determinism `on64clamp == on64clamp-r`; no-UMI `off == on64clamp`;
  `trace == on64`; `traceclamp == on64clamp`; E5 `on128 == on64clamp`.
- 9/9 focused Python tests (`benchmarks/test_cap_semantics_v7.py`).
- Rust: default 221, on64 235, clamp 234 tests, 0 failed; `cargo fmt --check`
  rc 0; CI clippy deny set rc 0 with clamp.
- `benchmarks/reference_isolation.py`: PASS.
- Bundle `SHA256SUMS`: verified rc 0 after writing.

## Artifacts

`PREDECLARATION-cap-semantics-v7-20261220.md` (committed at `4b44426`),
`scripts/cap_semantics_v7.py`, `scripts/test_cap_semantics_v7.py`, six
binaries, `out/` nine sealed FASTA with `SEAL.sha256`, `runs.jsonl` (9
records), `summary.json`, `case-manifests.json` and per-arm logs,
`run.out`, `build.log`, `identity.txt`, `COMMANDS.txt`, this report and
`SHA256SUMS`.
