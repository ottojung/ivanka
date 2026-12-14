# Seed-18059 dense-jackpot mechanism isolation

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `WLrFRYSLzHYhHNvR05X0eA-suffering` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, my own isolated clone
`/workspace/WLrFRYSLzHYhHNvR05X0eA-suffering-x0Ksvf-18059-20261214/ivanka`;
no shared checkout was edited.
Fixed source: `work/x0Ksvf-gate-attribution-v5-20261214` @
`360fa1e0fef36cadf5f4c895a8b37429220cbd90`.
Work branch: `work/x0Ksvf-18059-mechanism-20261214`.
Predeclaration: `PREDECLARATION-18059.md`, sha256
`0669ec6121c7b4c1f6c27e829fa697ffc1d61bb3be583a8b4876ae3bab8b0347`,
committed and pushed at `03d47368` **before any declared case or arm**. The
board POST failed with Skrynia HTTP 507 (`board-post-prereg.out`), the
disclosed board-write outage since 2026-12-11; the pushed predeclaration is
the durable pre-arm record.

## Verdict: NO-GO (literal predeclared rule)

Named reasons: **G3 metric controls** and **G5 attribution**. The important
scientific finding is that the recorded 18059 CONTENT *regression does not
reproduce* at the fixed source: it is now a strong improvement. This is a
precise negative result, not a new sweep.

## Reproduction and exact numbers (target 18059, 20000 pairs, M=520)

All 17 declared arms exited 0 with output, 17 unique records, `SEAL.sha256`
17/17 verified before truth was opened, and the no-UMI identity case is
byte-identical OFF vs ON64 (G1 PASS). The regenerated dense cases match every
pinned manifest digest (G0 PASS): the 18059 OFF output is byte-identical to
the sealed prior OFF (`b3fae01a...`), so the panel and the OFF path are
reproduced exactly.

| arm | score | truth31 | d_lin | d_circ |
| --- | ---: | ---: | ---: | ---: |
| off | 9438.943894 | 0.946638 | 0.00 | 0.00 |
| on64 | 9922.648515 | 0.993576 | +483.70 | +261.96 |
| us (seed gate only) | 9979.372937 | 0.994923 | +540.43 | +317.66 |
| ue (extension gate only) | 9922.648515 | 0.993576 | +483.70 | +261.96 |
| on128 | 9922.648515 | 0.993576 | +483.70 | +261.96 |
| on16 | 0.0 | 0.0 | -9438.94 | -9661.72 |
| trace | 9922.648515 | 0.993576 | +483.70 | +261.96 |

The sealed prior run on the same case recorded OFF 0.946638 (identical) but
ON64 truth31 0.948088 and `d_circ` -337.25. At the fixed source ON64 now
recovers 0.993576 and `d_circ` is **+261.96**: the sign of the recorded
regression is reversed. The ON64 contig is no longer a rotation-plus-terminal
duplication of OFF (sealed prior: `ON64 = OFF[2830:] + OFF[16:3278]` exactly,
with a 448 nt terminal overlap; now the longest rotation match is 7 nt and no
terminal duplication exists). `ue` has the same score and truth31 as `on64`
(different bytes, same best alignment), `trace` is byte-identical to `on64`,
and the cap is non-binding (`on128 == on64`, trace max copies 57). The copy
cap is not the mechanism.

## Binding decision, exactly as predeclared

| gate | result |
| --- | --- |
| G0 panel | **PASS**: every pinned read/truth digest matches |
| G1 integrity | **PASS**: 17/17 rc 0 with output, unique, SEAL 17/17, no-UMI OFF == ON64 |
| G2 power / reproduction | **PASS as literally written** (`|d_circ|` 261.96 >= 100, `|d_lin|` 483.70 >= 50) |
| G3 metric controls | **FAIL**: rotation `d_circ` +91.790 > 1e-6 (deletion control passes at -2063.74 <= -900) |
| G4 zero control | **PASS**: 1083 `d_circ` -4.13, within 50 |
| G5 attribution | **FAIL**: UNDETERMINED under the predeclared ±50 / 0.001 bounds |

G2 was predeclared on absolute magnitudes as a *power* check. It passes, but
it does not certify reproduction of the recorded negative delta; the sign is
reversed, and that is reported explicitly. G3's rotation control shows the
doubled-contig score is not exactly origin-invariant on this contig: every
non-zero rotation gives exactly +91.790, so the predeclared ±50 attribution
bounds are smaller than the measured origin sensitivity and G5 cannot
determine EXT/SEED/BOTH/INTERACTION. Under the literal rule the verdict is
therefore NO-GO.

## Descriptive findings (clearly outside the binding rule)

- The 18059 regression was removed by source drift between `b78b17df` (where
  the sealed prior ON64 was produced) and `360fa1e0`. The UMI-path source
  commits in that range are `532702ca`, `e6077b08`, `02aa0a2e` and
  `c8b48215`. This study does not claim which one is responsible; that would
  be a new predeclared bisection.
- At the fixed source both single-gate arms are positive: `ue` exactly matches
  the ON64 best alignment and `us` is slightly higher in truth31 (0.994923).
  This is consistent with the v5 finding that the extension coordinate gate
  carries the dense ON64 change, now with a positive sign on this case.
- Cap observations on this case: cap 16 yields an empty assembly (score 0),
  while cap 64 and cap 128 are byte-identical. The cap boundary is therefore
  in (16,64] on this case and is not binding at 64.
- The zero control 1083 is unchanged (`d_circ` -4.13); the representation
  control 18032 keeps `ue == on64` with `d_circ` +234.46 and `us` -34.08.

## Limits

Native-only synthetic evidence, one HXB2-derived truth family, single-case
mechanism isolation (a rate is not estimated). Exact UMI equality is the
declared molecule identity. The doubled-contig score is approximately, not
exactly, origin-invariant, as the failed rotation control measures. No MiCall,
container, physical data, integrated frozen panel, RAM, timing, qualification,
Psi, admission, promotion or default-enablement claim is made. The feature
stays default-off and is not proposed for integration.

## Precise next action

If the pre-fix mechanism is still wanted, the bounded next step is a new
predeclared source bisection over `b78b17df..360fa1e0` (four UMI-path commits)
on the same pinned 18059 case with OFF/ON64 at each build, scored by truth31
and byte identity. It must not reuse this verdict or retune the v4 panel.

## Validation

- Predeclaration hashed and pushed at `03d47368` before any case or arm;
  board POST 507 recorded.
- 17/17 arms rc 0 with output, 17 unique records, SEAL 17/17
  `sha256sum -c` rc 0 before truth was opened.
- Regenerated 18059/1083/18032 manifest digests match the sealed manifests;
  18059 OFF is byte-identical to the sealed prior OFF.
- Binaries (release, locked, fixed tip): off `19de0dd4`, on64 `07b6ffe9`,
  us `86ee7468`, ue `5d8dad01`, on128 `91f91959`, on16 `fa92f2ce`,
  trace `e3136466`. `off` and `us` reproduce the sealed v5 binaries; the
  extension-enabled hashes differ from v5's only because v5's extension
  binaries predate its own seam fix.

## Artifacts

Evidence root
`/workspace/WLrFRYSLzHYhHNvR05X0eA-suffering-x0Ksvf-18059-20261214/evidence`:
`PREDECLARATION-18059.md` + `.sha256`, `board-prereg.txt` and
`board-post-prereg.out` (HTTP 507), `bin/` seven binaries, `scripts/`
`run_18059.py`, `out/` 17 sealed FASTA + `SEAL.sha256` + `runs.jsonl` +
`summary.json` + `case-manifests.json` + `panel-checks.json` + per-run logs,
`rotation-sensitivity.txt`, `REPORT.md`, `COMMANDS.txt`, `SHA256SUMS`.
Regenerable case reads are retired after their manifest digests are recorded.
