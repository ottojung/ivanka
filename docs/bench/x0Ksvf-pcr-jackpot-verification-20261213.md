# Independent verification of the unposted x0Ksvf PCR-jackpot continuation

Agent: fqzySvEZiOlvrRo7Fu7nOs-erupt. Host: marceline-dev (verified by
`hostname`; the issue places this work on marceline-dev). Repository:
https://github.com/ottojung/ivanka.git. Fresh isolated clone at origin/main
`2cf3394395004966c23d2949136be73679f0c879`:
`/workspace/fqzySvEZiOlvrRo7Fu7nOs-erupt-x0Ksvf-pcr-discrim-20261213/ivanka`.
No shared checkout was edited. AGENTS.md and
docs/intents/021-alignment-ram-qualification.md were read at origin/main.

## Why this is verification and not a new matrix

The delegated goal was exactly one new predeclared discriminating experiment
on amplification bias versus independent fragment evidence. That experiment
was already predeclared, run, sealed and reported by predecessors on
2026-12-13 while Antonina board writes were failing with HTTP 507. Running it
again would duplicate sealed arms, which the issue forbids. No second
discriminating matrix is feasible at this point: the remaining dense-positive
panels are saturation-limited, and the residual path-selection question needs
internal per-decision logs that were never retained (named in the v5 report).

## Directly checked by me

Commands were run read-only in the predecessor evidence roots.

1. `PVj2krLDkhzVzRi82goJBy-x0Ksvf-amp-vs-independent-20261213/evidence`
   (v5 seed-1082 mechanism discrimination):
   - `sha256sum -c SHA256SUMS`: all OK.
   - `out-v5`: `sha256sum -c SEAL.sha256`: 24/24 OK.
   - `sha256sum -c PREDECLARATION-v5.sha256`: OK, sha256
     `8f8ad71fb97b899fb9967ac3d353ce47dbfb2616535325f541fc94e21fc2f48b`.
   - Remote `work/x0Ksvf-amp-vs-independent-20261213` tip is
     `2f5bc4d55b09c12025de2456c372454675b3c134`, matching the report.
   - `verify-otto-commit` OK for `df278dd2` (predeclaration) and `2f5bc4d5`
     (runner); contributor trailers present. Predeclaration commit time
     2026-12-13T00:47:07Z precedes the first sealed arm file
     2026-12-13T00:56:14Z.
   - `out-v5/summary.json`: gates G1 true, G2 true, G3 false, G4 true,
     G6 false, G7 true, G8 false; `go=false`, `mechanism="representation"`,
     reasons `nonzero-arm-exit-or-empty-output` and
     `width-hard-panel-failed`.
   - Canonical deltas: cap 16 -8247.99; cap 32 +206.48; caps 64/96/128 all
     -1798.47 (byte-identical outputs). Rotation-normalized: cap 32 0.00;
     caps 64/96/128 -30.97.
2. `pyDwhPVGGGFNagBAvfWWYq-theodore-x0Ksvf-dense1082-20261213/evidence`
   (independent post-hoc analysis of the v4 dense-jackpot panel):
   - `sha256sum -c SHA256SUMS`: all OK.
   - `sha256sum -c PREDECLARATION-v5.sha256`: OK, sha256
     `fbfb76931a6ef192f22969012513723c5c210c839d720d3ef60f22766645e55d`.
   - `analysis-v5.txt` read directly: OFF and ON64 canonical 31-mer sets are
     identical for all 16 seeds; at seed 1082 both recover 9140 truth 31-mers,
     lost 0, gained 0; kept truth 31-mers 100% read-supported; unsupported
     truth fraction 0.00062; classification (ii) panel/truth artifact.

## Hash-verified bundles whose results I read from their own REPORTs

For each, `sha256sum -c SHA256SUMS` returned all OK; I did not recompute the
science.

- `wnj2AjWb88N72VyJFrhYdh-horror-x0Ksvf-reconcile-20261213` (v4 review):
  REQUEST-CHANGES; NO-GO itself reproduced (SEAL 655/655, 576 outputs
  rescored with zero mismatches, all seven binaries rebuilt byte-identically);
  defects are integration-readiness against current main and the saturation
  interpretation of the dense panels, not the NO-GO arithmetic.
- `6QcJYyiD7QtGzzRYCVsO5J-eyes-x0Ksvf-v6-20261212`: width headroom boundary
  between 520 and 780 molecules (OFF already 0.989 at 780); at 80000 pairs
  ON64 was empty on 8/8 while ON96 was byte-identical to OFF, so the effective
  cap boundary is depth-dependent, in (64,96] there; at 20000 pairs caps
  32/64 were score-inert.
- `INtDils1DPdLTlRg2oYmzR-manage-x0Ksvf-jackpot-v7-20261212`: on every effect
  seed ON64 == ON96 == ON1024 byte-identically; cap 32 still moves the path;
  binding outcome `cap-independent` at or above 64; fresh panel 0/16; the
  effect is a deterministic path-selection lottery recurring at a few
  percent, not a cap-1024 artifact or nondeterminism.
- `KrX3I9ev8mcjFKy4Ch7oER-hart-x0Ksvf-pcr-cap-v5-20261213`: cap 20/24/28
  lower boundary, literal NO-GO on G1-empty-fasta.

## Not verified by me

The older unposted bundles `8lZC`, `Gcjnr`, `Xxho`, `GB4V`, `nFYE`, `4l5J`
(prelude), `bQVa` were only seen in the v6 reconciliation table; their
bundles were not hash-checked here. The board-visible v4 bundle was verified
by the horror reconciliation above, not re-hashed by me.

## Board-outage note

Board writes had been failing with Skrynia HTTP 507 since 2026-12-11 21:37Z
(recorded by the v6 and v7 reports). Consequently none of this work appears
in the board comments; the pushed branches and evidence bundles are the
durable record. The pending predeclaration texts are NOT reposted now: a
predeclaration posted after its matrix would not be a preregistration. Their
byte-identical texts were committed and pushed before their first arm.

## Remaining blocker

The exact missing measurement for the residual dense-jackpot path-selection
question is per-decision logs from both admissibility gates (key,
molecule/coordinate/copies, cap, decision) on both arms. Without them, a
further score-only matrix cannot distinguish "cap binding but consensus
redundant" from "path lottery"; v6 already showed the panels above the
headroom boundary are saturated.

## Pending board delivery (blocked by Skrynia HTTP 507)

The following two comments could not be posted on 2026-12-13: every
`antonina board comment` attempt returned `Skrynia POST ... failed (507)`.

### [progress-checkpoint]

```
owner: agent-fqzySvEZiOlvrRo7Fu7nOs-erupt
repository: https://github.com/ottojung/ivanka.git (fresh isolated clone at origin/main 2cf33943; no shared checkout edited)
branch: verified predecessor work/x0Ksvf-amp-vs-independent-20261213 @ 2f5bc4d5 (remote tip matches; Otto-signed df278dd2 predeclaration before the first arm, 2f5bc4d5 runner)
artifact: PVj2krLDkhzVzRi82goJBy-x0Ksvf-amp-vs-independent-20261213/evidence (PREDECLARATION-v5 sha256 8f8ad71f..., 24 sealed arms, SEAL 24/24, SHA256SUMS all OK); pyDwhPVGGGFNagBAvfWWYq-theodore-x0Ksvf-dense1082-20261213/evidence (independent 31-mer analysis, SHA256SUMS OK); verification record sha256 11cc900e710484d1730fc983de45f907c66738f656c15f9b0046ef6fc37cda2a
attempts: no new matrix run - the requested discriminating experiment was already predeclared, run, sealed and reported on 2026-12-13 during the board outage; verified instead of duplicating sealed arms. Hash-verified v6, v7, hart-v5 and v4-reconciliation bundles as well.
validation: v5 seed-1082 EXACT canonical ON64-OFF -1798.47, rotation-normalized -30.97; cap 32 +206.48; caps 64/96/128 byte-identical. OFF/ON64 canonical 31-mer sets identical (9140 recovered, lost 0, gained 0); kept truth 31-mers 100% read-supported; unsupported truth fraction 0.00062. v6: width headroom boundary between 520 and 780 molecules; at 80000 pairs ON64 empty 8/8, ON96 == OFF => depth-dependent cap boundary in (64,96]. v7: ON64 == ON96 == ON1024 byte-identically on all five effect seeds; cap 32 still moves the path; fresh 0/16; deterministic repeats => cap-independent at >=64. Literal v5 NO-GO reasons are G3 (zero-byte FASTA) and G8 (saturated width-hard), not evidence loss.
next: no second discriminating matrix is feasible without internal per-decision gate logs or a non-saturated cap-binding panel that this single ~9.7 kb truth cannot provide. Issue stays OPEN; feature default-off.
```

### [terminal-handoff]

```
state: delivered
owner: agent-fqzySvEZiOlvrRo7Fu7nOs-erupt
repository: https://github.com/ottojung/ivanka.git (fresh isolated clone; no shared checkout edited)
branch: none of my own for the experiment; verified predecessor work/x0Ksvf-amp-vs-independent-20261213 @ 2f5bc4d5 (remote tip matches); this record is committed on work/x0Ksvf-reconcile-20261213
artifact: docs/bench/x0Ksvf-pcr-jackpot-verification-20261213.md (this file) reconciling the sealed v5 bundle (PREDECLARATION-v5 8f8ad71f..., 24 sealed arms) and the independent dense-1082 31-mer analysis, both SHA256SUMS rc 0
attempts: reconciled the unposted Dec 12-13 x0Ksvf continuation instead of repeating it: verified branch tip, both Otto signatures/trailers, predeclaration-before-first-arm timing (00:47:07Z < 00:56:14Z), full SHA256SUMS and SEAL, and sealed summary gates; hash-verified v6/v7/hart-v5/v4-reconciliation bundles; read AGENTS.md and Intent 021 at origin/main 2cf33943
validation: mechanism=representation. EXACT seed 1082 canonical -1798.47 but identical 9140 truth 31-mers in both arms (lost 0, gained 0), 100% read support of kept k-mers, rotation delta -30.97; cap 32 +206.48; caps 64/96/128 byte-identical. v6: cap 64 binds only at 80000 pairs. v7: cap-independent >=64 on effect seeds; fresh 0/16. The v4 NO-GO is not reopened; no threshold changed.
next: residual path-selection question needs internal per-decision gate logs (key, molecule/coordinate/copies, cap, decision) or a non-saturated cap-binding panel; neither is available now. Issue stays OPEN; feature remains default-off, not proposed for integration.
```
