# v24: fresh-seed generalization of the molecule-multiplicity discrimination

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic).
Agent: `B1BoqwklbVx4FZLmjPG95V-tragedy`, host `marceline-dev`
(`hostname` verified; the issue and delegated task place this work here).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/B1Boq-x0Ksvf-v24-20261222/ivanka`; no shared checkout edited.

Branch `work/x0Ksvf-amp-discriminate-v24-20261222` from the reviewed
experimental tip `e925a36f`: `ddaa42d7` predeclared v24, then the runner and
focused tests. `origin/main` `e549f1d3` was fetched and `AGENTS.md`
`d2e35146` and Intent 021 `9205af50` were read.

## Binding predeclaration

`benchmarks/expanded/PREDECLARATION-molecule-discriminate-v24-20261222.md`
sha256 `25f3831cac505f33e93a662b92f82de55afb003da0da7f8832474b91576d3bd8`,
committed `ddaa42d7`, pushed and board-posted 2026-12-22T19:12:25Z BEFORE any
v24 case generation or v24 arm. This report summarizes; the hashed file
governs.

## Recovery-first

- v22 (`c058d482`) was `INVALID` on its whole-truth control span; its target
  metrics stay descriptive.
- v23 (`c056fa5a`) fixed only the control span and returned
  `TARGET-INDEPENDENT`: the 25146 target `[5,1268)` had 51 molecules, share
  0.02478, six-molecule tiling reaching the end and minimum depth 1; the
  native line was 51/975/29; the clonal control was `AMPLIFICATION` and the
  independent control `INDEPENDENT`. It was reviewed and integrated at
  `e925a36f`.
- Zero v1-v23 cases or arms were rerun. V6 re-derived the sealed v23 target
  read-only from the deterministic `dense-25146` recipe: R1 `b7b77170`,
  R2 `2d950c54`, truth `ccb0524c` all match, and the classifier reproduced
  n=51, total=3874, max=96, share=0.0247805885, tiling=6, reaches, depth=1,
  `INDEPENDENT`.
- The failed 18:27Z dispatch left no durable v24 artifact; its uncommitted
  local edits in another agent's clone were not used, counted or altered.

## Question

For every truth-covered differential component between the uncapped
assembly and the cap-64+assigned assembly on a fresh dense-jackpot block,
is the support independent fragment evidence or amplification bias, and
does molecule-implied abundance stay below the existing 15% supplementary
boundary? No gate, cap, threshold, boundary or default changes from the
verdict.

## Execution

27 fresh cases plus the sealed recovery case: dense jackpot
`25700`-`25723` (40000 pairs, 520 molecules), clonal `25724`, independent
`25725` (same), no-UMI `25726` (2000 pairs). All 27 seed numbers were
freshness-searched before the hash with zero hits.

Exactly 54 declared records, all rc 0, no retry:

- 24 dense seeds x {`off`, `molecule`}: 48;
- clonal `off`, independent `off`: 2;
- no-UMI `off`, `molecule`: 2;
- determinism repeats `off-r`, `molecule-r` on `25700`: 2.

Binaries are release builds from the predeclaration tree (no Rust change):
`off` `0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1`
(features none) and
`molecule` `40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b`
(features `umi-copy-clamp`, `umi-independent-assigned-denominator-experiment`).
Empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE`
0, 900 s wall, at most four concurrent arms. All 54 FASTA outputs were sealed
in `SEAL.sha256` (54/54) and verified BEFORE truth was opened.

## Validity (V0-V7)

All pass: binaries match `identity.txt`; exactly the 54 records with a
verified seal; both determinism repeats byte-identical; no-UMI `off` ==
`molecule` (`b0b9479a`); clonal control `AMPLIFICATION` (span
`[7508,7778)`, n=1, share 1.0) and independent control `INDEPENDENT`
(span `[3,9665)`, n=520, share 0.001923, tiling 39); `T(off)` 0.98338 to
0.99979 on all 24 dense seeds; the sealed v23 recovery exact; all case
manifests and read digests match `cases-manifests.json`.

## Results

Span selection: maximal intervals of the truth-mapped symmetric difference
between the `off` and `molecule` contig unions, length >= 50 nt. Across the
24 dense seeds there are **K = 3 eligible spans**, on seeds 25702, 25714 and
25720:

| seed | direction | span | len | n | total | max | share | tiling | reaches | depth | category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 25702 | OFF-ONLY | [9584,9657) | 73 | 1 | 74 | 74 | 1.0 | 1 | no | 0 | AMPLIFICATION |
| 25714 | OFF-ONLY | [2,65) | 63 | 1 | 72 | 72 | 1.0 | 1 | yes | 1 | AMPLIFICATION |
| 25720 | OFF-ONLY | [9532,9600) | 68 | 1 | 63 | 63 | 1.0 | 1 | yes | 1 | AMPLIFICATION |

Every eligible differential component is a single-molecule overhang
(`n=1`, share 1.0), so `kI=0`, `kA=3`, `kX=0`, `A_max=0`.

Descriptive only (not part of the binding rule): without the 50-nt filter
there are 46 differential spans on 23 of the 24 seeds, with lengths 1 to 73
median small; only the three above reach 50 nt. No seed had a large
multi-molecule split-off.

## Binding verdict

`INCONCLUSIVE-NO-COMPONENT`: V0-V7 pass but `K = 3 < 5`, the predeclared
minimum for a discrimination claim. No generalization claim is made. The
descriptive observation is that the fresh dense block produced no
multi-molecule differential component at all: the 25146-type large
split-off did not recur in 24 seeds, and every >= 50 nt differential piece
was a one-molecule overhang.

## Next candidate question

A mixture-pool panel (`umi_pool="mixture"`: 13 molecules at 800 copies, 13
at 80, 13 at 40 and 481 independent) would exercise the classifier where
amplification and independent evidence coexist and where the cap binds hard.
A v25 could predeclare the same differential-span classifier there with a
predeclared stratum-aware interpretation. It needs a NEW predeclaration; no
mixture arm was run here.

## Validation

- `ruff check` on the runner and focused tests: all checks passed.
- `python3 -m unittest benchmarks.expanded.test_molecule_discriminate_v24`:
  15 tests, 0 failures (union, symmetric spans, aggregation, decision order).
- `SEAL.sha256` 54/54 verified; `SHA256SUMS` over this evidence directory
  verifies below.
- No Rust source changed; no gate, threshold, roster, cap, default, MiCall,
  migration, maxloop/next or main change. The feature stays default-off.

## Limits

Native-only HXB2 synthetic, one insert length, one pair depth, one fresh
dense panel and two metric-validation controls. Exact UMI equality is the
declared molecule identity; matching is a structural count, not proof of
fragment truth. Molecule-implied abundance is a support count over the
declared pool, not a calibrated mixture estimate. No MiCall, physical, RAM,
timing, qualification, Psi, admission, promotion or enablement claim.
