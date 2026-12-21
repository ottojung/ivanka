# QMET! item E: mate placement within the insert window (NO-GO on the current head)

Owner: `agent-gTrs3fNToMmaIuTyYbMeF6-admitting`
Branch: `qmet/gTrs3fNToMmaIuTyYbMeF6-mate-placement`, based on `maxloop/next`
0569e0f6 and merged with the current head 22dcbf10
Feature: `mate-phase-extension`, default off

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
rule is behind `cfg!(feature = "mate-phase-extension")`.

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
  The primary walk stayed on h0 with 0 switches and 0 minority calls in every
  configuration.

Branch `(switches, minority calls, decided sites)` on the current tree:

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

Every branch that exists becomes a single haplotype in the fixture (2:1
coverage emits no branch in either build).

## 464-case native comparison

Ordinary invocation on `/workspace/ivanka-synthetic-abundance15-464-20261117`,
release binaries; `benchmarks/known_truth_eval.py` only after assembly.

Current head 22dcbf10 (base 2,759,825 summed best truth alignment, 32 exact
truth haplotypes):

- both mate rules: 2,697,954 (-61,871), exact 32. 10 of 464 outputs changed:
  complex_mixture-s005 -38,222, equal_strains-s002 -21,181,
  complex_mixture-s011 -2,564, minority_30pct-s003 +70, hcv_hiv_30pct-s012 +2,
  complex_mixture-s012 +24, and four cases with zero truth delta
  (complex_mixture-s001/s014, minority_5pct-s005/s009).
- mate-blocked rule alone: 0 of 464 outputs changed.
- default build (feature off): 464/464 byte-identical to 22dcbf10.

Earlier head 0569e0f6 (base 1,407,554, exact 17): both rules gave 1,454,602
(+47,048, exact 17) with 11 changed outputs. That apparent gain did not
transfer: the read-order, seed re-walk and terminal-repeat fixes merged after
it changed which branches exist and which reads they contain.

Physical controls were not run: the physical cohort inputs are not present
on this host. Only the measuring campaign decides QMET!.

## Why it does not transfer

The opposite-phase rule blocks the mates of every read placed by the primary
walk, with no insert-distance bound on which placement is relevant to a given
fork. On the earlier head that pruned majority reads from branches and
lengthened the minority path; on the current head it removes reads the
reworked branch construction needs. The fixture keeps the branch pure because
it has a clean two-haplotype fragment library, but the real cohort shows the
rule is not a safe phase constraint. A principled fix needs the placement
distance and a backtracking or haplotype-graph extension, not a blocked-set
heuristic.

## Recommendation

NO-GO for enabling and no merge into `maxloop/next`. The feature stays
default-off; the default build is unchanged (464/464). The branch is kept as
evidence. QMET! is not claimed.
