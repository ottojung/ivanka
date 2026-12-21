# QMET! item E: mate placement within the insert window

Owner: `agent-gTrs3fNToMmaIuTyYbMeF6-admitting`
Branch: `qmet/gTrs3fNToMmaIuTyYbMeF6-mate-placement` from `maxloop/next` 0569e0f6
Feature: `mate-phase-extension`, enabled in the default feature set on this
branch (the previous integration head keeps it off)

## Question

The December 21 code review (finding 5) observed that seed extension is a
greedy per-base vote (`extend_forked(seed, reads, 4, 1)`) and that mates are
indexed independently and never used to phase; on a 70/30 mixture at ~0.7%
divergence the phase-preserving alternative switched strain. Item E asks to
use mate placement within the insert window during extension so that close
haplotypes stay phased, with fixtures at 0.5-1% divergence that count strain
switches.

## Mechanism

All overhang IDs are original reads (orientation collapsed), so a read's mate
is `id ^ 1` and both mates of one original molecule always agree in phase.

1. `probe::filter`: a read whose mate is already blocked is hidden with it.
   A blocked read was proven to carry the other allele of the branch at some
   site, and its mate comes from the same molecule, so it belongs to the
   other phase too.
2. `Round::exclude_mates`: after the primary walk, every read it placed
   supported one phase. A branch walk (the phase-preserving alternative and
   the late-fork alternatives) starts with the mates of those placed reads
   blocked, treating the primary path as the opposite haplotype.

Neither rule invents sequence: they only remove reads from the branch's vote,
so coverage and ratio gates still apply to the remaining reads. Every mate
rule is behind `cfg!(feature = "mate-phase-extension")`; the feature-off
column below was measured with the feature absent. This branch enables it in
the default feature set because the native evidence is positive.

## Fixture

`extension::test_fork::{mate, fragments, switches, mixture}`:

- 1500 nt random haplotype h0 and h1 = h0 with one substitution every 143 nt
  (0.67% divergence, 10 heterozygous sites).
- Paired fragments of insert 400 and read 150, every `stride` starts, sampled
  as `copies` per haplotype (h0:h1 = 2:1 up to 7:3), mates from the two ends
  of the same molecule.
- The walk starts at h0[..31]; strain switches and minority calls are counted
  at heterozygous sites along the result, from the first minority call (the
  pre-fork prefix is inherited from the primary walk, not a branch switch).
  The primary walk itself stayed on h0 with 0 switches and 0 minority calls
  in every configuration.

Branch `(switches, minority calls, decided sites)`:

| copies | stride | feature off | feature on |
|---|---|---|---|
| 3:1 | 10 | (1,1,9) | (0,9,9) |
| 3:1 | 20 | (1,1,8) | (0,8,8) |
| 3:2 | 10 | (1,1,10) | (0,10,10) |
| 3:2 | 20 | (1,1,10) | (0,10,10) |
| 3:2 | 40 | (1,1,9) | (0,9,9) |
| 5:2 | 10 | (1,1,9) | (0,9,9) |
| 5:2 | 20 | (1,1,8) | (0,8,8) |
| 5:2 | 40 | (1,1,7) | (0,7,7) |
| 7:3 | 10 | (1,1,9) | (0,9,9) |
| 7:3 | 20 | (1,1,9) | (0,9,9) |
| 7:3 | 40 | (1,1,8) | (0,8,8) |

Every branch that exists is now a single haplotype: no switches and no
majority call across all decided sites (2:1 coverage emits no branch in
either build).

## 464-case native comparison

Ordinary invocation on `/workspace/ivanka-synthetic-abundance15-464-20261117`,
release binaries; `benchmarks/known_truth_eval.py` only after assembly.

- `maxloop/next` 0569e0f6: summed best truth alignment 1,407,554; exact truth
  haplotypes 17.
- this branch: 1,454,602 (+47,048, +3.34%); exact truth haplotypes 17.

Changed outputs (11 of 464; truth-alignment delta, exact delta):

| case | truth alignment | exact |
|---|---|---|
| complex_mixture-s000 | -4079 -> -4140 (-61) | 0 -> 0 |
| complex_mixture-s005 | 32034 -> 33466 (+1432) | 0 -> 0 |
| complex_mixture-s009 | -4108 -> 31457 (+35565) | 0 -> 0 |
| complex_mixture-s014 | -3780 -> -3786 (-6) | 0 -> 0 |
| equal_strains-s005 | 19213 -> 19213 (0) | 0 -> 0 |
| hcv_hiv_30pct-s012 | -1593 -> 8525 (+10118) | 0 -> 0 |
| minority_30pct-s008 | 16175 -> 16175 (0) | 0 -> 0 |
| minority_5pct-s001 | -1942 -> -1942 (0) | 0 -> 0 |
| minority_5pct-s005 | -1880 -> -1880 (0) | 0 -> 0 |
| minority_5pct-s009 | -1952 -> -1952 (0) | 0 -> 0 |
| minority_5pct-s011 | 16580 -> 16580 (0) | 0 -> 0 |

The gain is concentrated in complex_mixture-s009 and hcv_hiv_30pct-s012; the
two regressions total -67. Exact haplotype count is unchanged. The six
zero-delta cases changed bytes only (different but equally scoring contigs).

Physical controls were not run: the physical cohort inputs are not present
on this host. This is a native proxy; QMET! is decided only by the measuring
campaign.

## Reproduction

```
cargo test --release --locked close_mixture -- --nocapture
cargo test --release --locked --no-default-features \
  --features independent-fusion-split,novel-path-append-experiment,terminal-polish-experiment \
  close_mixture -- --nocapture
```

Cohort runs and the evaluator are archived with the evidence bundle
(`cohort-summary.json`, `cohort.sh`, `eval.py`).
