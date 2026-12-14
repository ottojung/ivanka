# Source bisection of the seed-18059 ON64 change

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `3pk6FRXtH91v8xmwgAfXDq-gasped` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there).
Repository: <https://github.com/ottojung/ivanka.git>, my own isolated clone
`/workspace/3pk6FRXtH91v8xmwgAfXDq-gasped-x0Ksvf-source-bisect-20261214/ivanka`;
no shared checkout was edited.
Base: `origin/main` `b0acd35edbd213938fa21320c58fe9c71506bac6`;
`AGENTS.md` sha256 `75d6965d...` and Intent 021 sha256 `9205af50...` read.
Predeclaration: `PREDECLARATION-bisect.md`, sha256
`cc896a3c6526260fbaf573341e43132c5821e9e0132476f7a6ea6801abc24e84`,
committed and pushed at `031a4119` on
`work/x0Ksvf-18059-source-bisect-20261214` **before any case was generated or
any assembler binary was built or run for this experiment**. The board POST
failed with Skrynia HTTP 507 (`board-post-prereg.err`), the disclosed board
write outage since 2026-12-11; the pushed predeclaration is the durable
pre-arm record.

## Verdict: BISECTED at `532702ca`

Under the predeclared rule, V0-V3 hold and exactly one adjacent boundary
exists in the ON64 output digest:

| commit | ON64 18059 output sha256 | truth31 | score | d_circ |
| --- | --- | ---: | ---: | ---: |
| `b78b17df` | `4417f356...` | 0.948088 | 6643.9769 | -337.25 |
| `532702ca` | `4619de32...` | 0.993576 | 9922.6485 | +261.96 |
| `e6077b08` | `4619de32...` | 0.993576 | 9922.6485 | +261.96 |
| `02aa0a2e` | `4619de32...` | 0.993576 | 9922.6485 | +261.96 |
| `c8b48215` | `4619de32...` | 0.993576 | 9922.6485 | +261.96 |
| `360fa1e0` | `4619de32...` | 0.993576 | 9922.6485 | +261.96 |

The predeclared V2 anchor reproduced exactly: ON64 at `b78b17df` gives
truth31 `0.9480882810` and `d_circ = -337.2524752475`, matching the sealed
prior `0.948088` / `-337.25`. The `360fa1e0` row reproduces the sealed 18059
bundle values (`0.9935757953`, `d_circ +261.9636963696`). V3 holds: OFF is
byte-identical (`b3fae01a...`) at `b78b17df`, `532702ca` and `360fa1e0`, which
is also the sealed prior OFF digest. All 13 arms exited 0 with output, records
are unique, and `SEAL.sha256` verifies 13/13 before truth was opened.

The predeclared prediction P1 (`532702ca`) is confirmed. P2 (OFF identical)
holds. P3 (both endpoint descriptors equal the sealed priors) holds.

## Mechanism (source reading, consistent with the measured transition)

`532702ca` is "Index molecule labels by pair from read ids in extension
support". Overhang ids are FASTQ read indices (two reads per pair) while UMI
molecule labels are stored once per pair. The old code looked a read id up
directly in the per-pair label array, reading a neighbour pair's label or
none, so the extension half of the UMI copy rule silently fell back to
ordinary consensus. The commit maps each read id to its pair (`read / 2`)
before the lookup. The measured ON64 transition at exactly this commit is
therefore explained by the extension molecule rule becoming active, not by a
copy-cap effect. This is consistent with, but does not re-run, the independent
v5 gate-attribution result that the extension gate carries the dense ON64
change.

## Attempt 1 was invalidated and is not scored

The first matrix used one shared `CARGO_TARGET_DIR` across six git worktrees.
Cargo served at least one worktree a stale artifact from another commit: the
recorded `532702ca`-on64 binary was byte-identical to `b78b17df`-on64
(`420771c3`), while a clean `532702ca` build is `b71f9729` and its 18059 output
is `4619de32`, not `4417f356`. Attempt 1 is preserved under
`out-invalid-attempt1-shared-target/` with a `NOTE.txt`; its sealed files are
disclosed invalidation evidence only and are not used for this verdict.

Attempt 2 rebuilt every declared arm in an isolated per-commit target
directory and is the record in `out/`. Clean rebuilds independently confirmed:
`b78b17df` `420771c3` -> `4417f356`; `532702ca` `b71f9729` -> `4619de32`;
`e6077b08` `2d2a195d` -> `4619de32`; `02aa0a2e` `f95e23b4` -> `4619de32`;
`c8b48215` `07b6ffe9` -> `4619de32`; `360fa1e0` `07b6ffe9` -> `4619de32`.
The case, commit set, arms, metric and decision rule were unchanged.

## Other validity checks

- Determinism: two fresh runs of each of `b78b17df`, `e6077b08` and
  `360fa1e0` ON64 reproduced their sealed digests exactly
  (`evidence/determinism/`). The single `532702ca` clean run and its matrix run
  also agree (`4619de32`).
- Zero control 1083: ON64 equals OFF at `b78b17df`; at `360fa1e0` ON64 is
  lower by 4.13 score (`truth31` 0.987984 -> 0.987570). The bisected change is
  not identity-preserving on this control, but the effect is small compared
  with the 18059 change.
- Pinned case digests: `18059` R1/R2/truth/molecule-labels and `1083`
  R1/R2/truth all match exactly (`logs-generate.json`).

## Limits

- One fixed case (`18059`) plus one control (`1083`); the claim is exactly
  about this case. It does not say `532702ca` is the only commit with an
  effect on other cases.
- Native-only synthetic evidence for a default-off experiment seam. No
  integrated frozen-MiCall panel, no qualification, no promotion and no
  default-enablement proposal. The feature stays default-off.
- `d_circ` has known non-zero rotation origin sensitivity (+91.790 per
  non-zero rotation in the 18059 bundle); it is a descriptor, not a gate.
- No gate, threshold, default policy, MiCall, RAM or Psi rule was changed.

## Reproduction

See `COMMANDS.txt`. The declared runner is `scripts/run_bisect.py`; the fixed
cases are regenerated by `scripts/generate_cases.py` from the pinned
`360fa1e0` generator and verified against the pinned manifest digests.
