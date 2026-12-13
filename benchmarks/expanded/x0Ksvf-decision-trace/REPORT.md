# v17: per-decision gate structure of the dense cap-64 path exchange

Agent: `vR9ZNCSTnDS4CkDNhl3Uw2-sincerely` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; this issue places the Ivanka P1
work there and no comment directs another host). Repository:
<https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/vR9ZNCSTnDS4CkDNhl3Uw2-sincerely-x0Ksvf-decision-trace-20261213/ivanka`;
no shared checkout was edited.

Base: `c5af403f` (v16 tip). Work branch:
`work/x0Ksvf-decision-trace-20261213`; predeclaration commit `02aa0a2e`. `origin/main`
`5d98ac6f` was fetched and AGENTS.md `75d6965d` and Intent 021 `9205af50`
were read before the work.

Predeclaration: `PREDECLARATION-v17.md` sha256
`413b8474438197f1b2e6ed5c1b255c8d83effbdce3dd6e641a4fbf522e0da823`,
hashed before any v17 case was generated or any v17 arm ran, and committed
and pushed at `02aa0a2e` before the first case. The board post returned
Skrynia HTTP 507 (`board-post-prereg-v17.out`); board reads work. This is the
same disclosed board-write outage as v10-v16, not a claimed post.

## Recovery (read, not repeated)

The newest board-visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z). The Dec 12-13 continuation exists only in pushed branches
and sealed bundles because of the board outage. It was reconciled, not
repeated: v11 (seed 1082 is a path exchange at the extension gate, copy max 56,
mate decidability normal), v12 (at the corrected index every UMI arm removes
the -1798.47 exchange; the extension gate dominates; dense panel
`M-unreproduced`), v13 (molecule-majority inert), v14 (either coordinate gate
suppresses sparse jackpot), v15 (`SPLIT`: the extension gate rejects),
v16 (broadened inserts do not restore `SPLIT`; `M-coordinate`). The 2026-12-13
verification record names the exact missing measurement for the residual
dense path-selection question: per-decision logs from both admissibility gates
(key, molecule/coordinate/copies, cap, decision) on both arms. This experiment
measures exactly that.

## Question and hypotheses

At seed 1082 and on fresh dense controls, when the cap is non-binding, what is
the structure of each gate rejection that makes ON64 diverge from OFF?

- **H_CAP**: at least one divergent rejection has no eligible placement under
  the cap.
- **H_SINGLE**: every divergent rejection has placements under the cap, but
  from one molecule only.
- **H_COORD**: at least one divergent rejection has placements under the cap
  from two or more molecules at one coordinate.
- **H_TRUTH**: ON64 loses truth 31-mers relative to OFF on a case with a
  non-zero score delta.
- **H_NONE**: a case has a non-zero score delta but no divergent gate
  rejection.

## Cases, arms and binaries

Ten cases: seed 1082 (consumed target control, dense jackpot 520 molecules /
20000 pairs), fresh dense jackpot seeds 17000-17005, independent dense seeds
17006-17007 (520/520), and no-UMI identity seed 17008 (2000 pairs). Seeds
17000-17008 match no durable predeclaration (147 searched) and no remote ref.
Seed 1082 was regenerated and its read, truth and label digests matched the
pinned v11 manifest exactly.

Thirty arms: seed 1082 off/on64/trace/on128; every other dense and independent
case off/on64/trace; no-UMI off/on64. Four release binaries were built from
this working tree: off `19de0dd4`, on64 `f95e23b4`, trace `e2075c7d`, on128
`81fc90ef`. Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries.

The default-off `umi-decision-trace` feature records, on stderr only, every
rejected coordinate set of both gates: the full `(molecule, coordinate,
copies)` groups, molecule and coordinate counts, maximum copies, placements
above cap 64 and a structural reason (`cap`, `single-molecule`,
`single-coordinate`). It also dumps the complete per-placement copy map and
each pair's mate-overlap decidability. It changes no count, base or decision:
tracing produced byte-identical FASTA to on64 on all 9 traced cases.

## Results

| case | delta(on64) | truth31 OFF -> ON64 | COPYDIST max | gate rejections seed/ext |
|---|---:|---:|---:|---:|
| dense s1082 | **+1688.00** | 0.947838 -> 0.994919 | 56 | 38351/1898 |
| dense s17000 | -56.02 | 0.999792 -> 0.995413 | **66** (40 over) | 39338/1353 |
| dense s17001 | -179.26 | 0.997712 -> 0.980139 | 63 | 39629/1460 |
| dense s17002 | -27.96 | 0.997092 -> 0.994287 | 58 | 39452/1400 |
| dense s17003 | -34.24 | 0.996665 -> 0.993539 | 56 | 38678/1376 |
| dense s17004 | -22.79 | 0.997710 -> 0.995420 | 61 | 39415/1541 |
| dense s17005 | **+4598.72** | 0.948078 -> 0.995647 | 58 | 39143/1371 |
| independent s17006 | +9926.63 | 0.000000 -> 0.992639 | 1 | 1836/1906 |
| independent s17007 | +9880.93 | 0.000000 -> 0.989389 | 1 | 1686/1851 |
| no-UMI s17008 | 0.00 | 0.048157 -> 0.048157 | n/a | n/a |

At seed 1082 the rejection reason histogram is 38302 seed single-molecule, 49
seed single-coordinate, 1703 extension single-molecule and 195 extension
single-coordinate. **No rejection at 1082 is cap-class**, and on128 is
byte-identical to on64. The OFF output digest `d904e609` and the +1688.00
delta independently match v12's sealed records.

Seed 17000 is the only case where the cap actually binds: 40 placements above
64, a maximum of 66, and 125 seed rejections whose reason is `cap`. Five of the
six fresh dense controls lose truth 31-mer coverage under on64 (17000-17004),
one gains (17005); both independent controls gain from an empty OFF; the
target gains.

## Binding decision (T1-T6, exactly as predeclared)

| gate | result |
|---|---|
| T1 integrity | **PASS** (30 unique rc0 records with output; SEAL 30/30; trace = on64 9/9; no-UMI off = on64; on128 = on64 at 1082) |
| T2 target reproduced | **PASS** (`|1688.00| >= 100`) |
| T3 no cap divergence | **FAIL** (seed 17000 has 125 `reason=cap` seed records) |
| T4 no truth loss | **FAIL** (17000-17004 lose truth 31-mer coverage; 1082 k-mer sets differ) |
| T5 rejection structure | **PASS** (40,249 classified rejections at 1082) |
| T6 control cap bound | **FAIL** (17000 COPYDIST max 66 > 64) |

**Literal verdict: mechanism `CAP`, RESOLVED true** under the predeclared
ordered rule, because T1 and T2 hold and T3 fails first. This is not a tuning
of the rule: it is what the rule returns.

## What the target itself shows (descriptive, does not reopen the verdict)

The v4 seed-1082 regression is **not cap-induced**. At 1082 the internal copy
maximum is 56, zero placements exceed 64, on128 equals on64, and every one of
the 40,249 rejections is below the cap. The rejections are dominated by
single-molecule coordinate sets, with a smaller single-coordinate class. The
score moves +1688.00 and truth 31-mer coverage improves from 0.9478 to 0.9949.
This is a coordinate/path-selection event at the extension and seed gates,
consistent with v11's EXT classification and v12's corrected-index result.

## What the controls show

The literal `CAP` classification is carried entirely by fresh control seed
17000, where the per-placement maximum is 66 and the cap does bind. That is a
real control effect, but it is a different case from the target. Independently,
five fresh dense controls lose truth 31-mer coverage under on64 while their
copy maxima stay at or below 64 (63, 58, 56, 61, 58). So truth-content loss on
dense jackpot panels is not explained by cap binding either; it co-occurs with
the same coordinate path selection. The dense-jackpot response is
heterogeneous across seeds (five mild losses, one large loss, two large
rescues including the target), not a single mechanism.

## Predeclaration defects disclosed

- The prose says "twelve declared cases"; the enumerated list is ten (7 dense
  + 2 independent + 1 no-UMI). The enumerated list governs; the count word was
  an arithmetic slip in the hashed text and is disclosed, not edited.
- T3, T4 and T6 are defined over every trace arm, so a control can set the
  mechanism. That is exactly what happened: the target has no cap divergence
  but control 17000 does. A target-scoped rule would have returned
  `COORD-COLLISION` (1082 has single-coordinate rejections), but that is a
  post-hoc reading, not the predeclared verdict.
- T6 is labelled binding but is not used by the mechanism or RESOLVED rule as
  written.
- `analysis-v17.txt` was regenerated after fixing a reporting-only bug: the
  first aggregation merged seed and extension reason dictionaries, which
  dropped the seed counts. T1-T6 booleans and the mechanism were unchanged.

Predictions P1, P2 and P5 were confirmed. P3 (no cap divergence), P4 (no truth
loss), P6 (`COORD-SINGLE`) and P7 (all fresh dense maxima <= 64) were
falsified. P6 is falsified twice: literally by the control-driven `CAP`, and
descriptively because the target has single-coordinate rejections.

## Recommended next step

The precise remaining question is now narrow: on a dense-jackpot case where
the cap actually binds (seed 17000, max 66), is the truth 31-mer loss caused by
cap truncation or by the same coordinate path exchange? That needs a NEW
predeclaration scoped per case, with a cap-binding target and a target-scoped
mechanism rule; seed 1082 is consumed and seed 17000 would become the target
control. Separately, for the P1 objective, v16's finding stands: the extension
coordinate gate is a conservative filter that also rejects label-independent
evidence, and whether that is acceptable is a product decision. No feature is
enabled, integrated or qualified here.

## Limits

Native-only synthetic evidence on one HXB2-derived truth and fixed 270-base
inserts. Exact UMI equality is the declared molecule identity, bounded by the
existing collision/error pools. The trace observes gate rejections; it does
not prove that a rejection is the only cause of a contig-level score change.
No MiCall, container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is made.
The feature stays default-off and is not proposed for integration.

## Validation

- 30/30 declared arms rc 0 with output, 30 unique run records, no retry, no
  timeout; `sha256sum -c SEAL.sha256` 30/30 rc 0.
- Trace FASTA equals on64 on 9/9 traced cases; no-UMI off equals on64
  byte-exactly; on128 equals on64 at seed 1082.
- Cross-check against consumed sealed evidence: seed-1082 OFF digest equals
  v12's `d904e609...` and the +1688.00 delta equals v12's recorded value.
- `cargo fmt --all -- --check` rc 0; `cargo test --locked --all-targets` and
  the same with `--features umi-decision-trace` pass with zero failures;
  source structural lints 6/6; CI clippy deny set rc 0 for default and trace
  builds (`LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu` workaround for the
  container's `libgcc_s`).

## Artifacts

Evidence root
`/workspace/vR9ZNCSTnDS4CkDNhl3Uw2-sincerely-x0Ksvf-decision-trace-20261213/evidence`:
`PREDECLARATION-v17.md` + `.sha256`; `board-prereg-v17.txt` and
`board-post-prereg-v17.out` (HTTP 507); `pins.json`; `bin/` four sealed
binaries; `scripts/` harness, runner and analyzer; `out/` 30 sealed FASTA +
`SEAL.sha256` + `runs.jsonl` + `summary.json` + `trace.json` +
`case-manifests.json` + `verdict.json` + per-run logs; `analysis-v17.txt`;
`REPORT.md`; `COMMANDS.txt`; `RETIRED.txt`; `SHA256SUMS`.

Source: branch `work/x0Ksvf-decision-trace-20261213`; `02aa0a2e` is the
predeclaration plus default-off trace commit, and the report commit follows on
the same branch. Pushed; remote tip matches.
