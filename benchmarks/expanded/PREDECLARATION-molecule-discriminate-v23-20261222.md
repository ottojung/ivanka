# Predeclaration v23: molecule-multiplicity discrimination, covered control spans

Written and hashed BEFORE any v23 assembler arm runs. Source reading, case
reuse, sealed-artifact recovery, hash verification, unit tests, formatting
and builds may run before or after this hash. The cases, arms, binaries,
classifier, thresholds, validity gates, decision rule and stop rule below
may not change after this hash; any change requires a new predeclaration.

## Why v23 exists

v22 (`PREDECLARATION-molecule-discriminate-v22-20261222.md`, sha256
`c058d482...`) returned `INVALID` because its negative control classified
the whole truth span `[0, truth_length)`: the independent-pool fragments do
not cover the extreme ends of the truth, so `min_molecule_depth` was 0 and
the greedy tiling could not reach the end even though `n=520` and
`share=0.00192`. The v22 target metrics remain descriptive only and are not
rescued here. v23 keeps the same target, classifier and thresholds and
changes only the control span to the span the control's molecules actually
cover.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `1PssTjNHIqChFl17EgvmU8-firing` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`); the issue and delegated
  task place this Ivanka P1 work here.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/workspace/1PssTj-x0Ksvf-pcr-discriminate-20261222/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-amp-discriminate-v22-20261222`, continuing from
  v22; `origin/main` `8c4f32f1a12dde6298f24a1c2f618a91970cb330` was fetched
  and AGENTS.md and Intent 021 read.

## Recovery-first

- The v18/v19/v20/v21 temporary roots are gone, but their pushed branches
  carry the manifests, seals and source. The sealed v18 `dense-25146`
  manifest recipe (pcr_jackpot, seed 25146, 40000 pairs, umi_pool jackpot,
  520 molecules) regenerates the sealed reads and truth exactly (R1
  `b7b77170...`, R2 `2d950c54...`, truth `ccb0524c...`).
- v18 release binaries reproduce their sealed identities (off
  `6c84df3c...`, clamp `f8ec3028...`) and the sealed 25146 outputs (off
  `3d5cf781...`, one 9681-nt contig spanning truth `[5,9686)`; clamp
  `89a1aa72...`, one 8410-nt contig spanning truth `[1268,9678)`). These are
  recovery checks against existing seals, not new results.
- The v22 arm outputs and logs in `runs-v22/` are read as context. v23
  reruns its declared arms after this hash; it does not reuse a v22 arm as a
  v23 result.
- v20's binding `H0-CONFIRMED-46` already accepted 25146 as a path exchange,
  not a repair; the 02:03Z diagnosis is context, not reinterpreted.

## Target component

The target span is truth `[5,1268)`: the left region covered by the sealed
off contig and not by the sealed clamp contig. The off contig's first 1284
nt map to `[5,1289)`, overlapping clamp by 21 nt. This is the c1-style
split-off component.

## Question and hypotheses

Is the target's support amplification bias (few molecules or one dominant)
or independent fragment evidence (many molecules, no dominant one,
multi-molecule tiling)?

- **H-amp**: few molecules or one dominant molecule.
- **H-ind**: many molecules, low share, multi-molecule tiling.

This is a discrimination, not a repair claim; no threshold, gate, cap or
production default changes from the verdict.

## Classifier (bound, identical to v22)

For a component span `[start,end)` and a case:

1. Supporting molecules are the evaluation-only generator molecules whose
   fragment interval `[fragment_start, fragment_start+fragment_insert)`
   overlaps the span by at least 50 nt.
2. `reads(m)` is the number of R1 reads carrying molecule `m`'s exact
   `UB:Z` token.
3. `n` = supporting molecules; `total` = their reads; `max` = largest;
   `share = max/total` (1.0 when total is 0).
4. `tiling` = greedy interval cover from `start`, taking the furthest right
   endpoint among intervals starting at or before the current position and
   stopping when it cannot advance; `tiling_reaches` = it reaches `end`.
5. `min_depth` = minimum number of supporting fragment intervals covering
   any position of the span.

Category, in this order: `AMPLIFICATION` if `n <= 3` or `share >= 0.50`;
`INDEPENDENT` if `n >= 10` and `share <= 0.10` and `tiling >= 3` and
`tiling_reaches` and `min_depth >= 1`; else `INCONCLUSIVE`. The native
assembler line `IVANKA_COMPONENT_MOLECULE_SUPPORT component=... molecules=N
identities=I max_identities=K` uses the same `n`/`share` bounds without
tiling.

## Controls (the only v23 change)

Controls classify the **molecule-covered span** `[min fragment_start,
max(fragment_start+fragment_insert)]`, clipped to truth, rather than the
whole truth. A split-off component exists only where fragments cover it, so
this is the component analogue; the v22 whole-truth span included uncovered
ends that no component could have.

- **Positive amplification control**: `clonal` pool, seed 25650, 40000
  pairs, 520 declared molecules; the generator assigns every pair to one
  molecule, so `n = 1` and the expected category is `AMPLIFICATION`.
- **Negative independent control**: `independent` pool, seed 25651, 40000
  pairs, 520 molecules; one pair per molecule, so the expected category is
  `INDEPENDENT`.
- Seeds 25650/25651 were freshness-searched for v22: no board message
  contains either as a standalone number and `origin/main` has only
  incidental digit substrings inside unrelated hashes.

## Cases and arms

- Target: the recovered sealed 25146 case.
- Controls: the two v22 cases, whose manifests and read digests are
  re-verified (deterministic generation, no reseeding).
- Exactly three arms, no retry, rerun after this hash:
  1. `molecule` binary (`umi-copy-clamp`,
     `umi-independent-assigned-denominator-experiment`) on 25146;
  2. recovered v18 `off` binary on the clonal control;
  3. recovered v18 `off` binary on the independent control.

Every invocation is `--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT`
with an empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400,
`RLIMIT_CORE` 0, a 900 s wall timeout and no retry. Outputs are written
before truth is opened. The `molecule` binary is built from this branch and
its digest recorded; the `off` binary is the recovered v18 binary
`6c84df3c...`.

## Code increment

`single/molecule.rs` summarizes one supplementary component's molecule
multiplicity and `single/classify.rs` prints it behind the existing
`umi-independent-assigned-denominator-experiment` feature. It changes no
assembled base or contig. Focused unit tests cover copies of one molecule
versus independent molecules; the canonical default and feature suites are
run.

## Validity gates

- **V0** the regenerated 25146 read and truth digests equal the sealed v18
  manifest entries.
- **V1** the recovered off and clamp FASTA digests equal their sealed v18
  entries.
- **V2** each control manifest records the declared family, seed, pairs,
  pool and molecule count, and the read digests match the v22 manifests.
- **V3** the target's native line is present and reports `I > 0`.
- **V4** the classifier returns `AMPLIFICATION` on the clonal control and
  `INDEPENDENT` on the independent control under the covered span.
- **V5** all three arms exit 0 with an output file and a stderr log.

## Binding decision

- `INVALID` if any of V0-V5 fails.
- `TARGET-AMPLIFICATION` if the Python target category or the native target
  category is `AMPLIFICATION`.
- `TARGET-INDEPENDENT` if both are `INDEPENDENT`.
- `TARGET-INCONCLUSIVE` otherwise.

The issue-level answer is `amplification-bias refuted / independent fragment
evidence supported` only for `TARGET-INDEPENDENT`; `amplification supported`
only for `TARGET-AMPLIFICATION`; otherwise it remains open.

## Predictions

V0-V2 and V5 hold from recovery. V4 holds if the covered-span control removes
the uncovered-ends artifact. The target is predicted `INDEPENDENT` by the
02:03Z diagnosis (51 molecules, top share 2.48%, six-molecule tiling) and by
the v22 native line (51 molecules, 29/975 top identity share), but this
predeclaration does not assume it.

## Stop rule

Exactly the three declared arms and declared cases; no early stop, seed
shopping, extra arm, retry, post hoc exclusion or threshold change. A host
kill stops the experiment as `blocked` rather than being silently retried.

## Limits

Native-only HXB2 synthetic, one dense insert length, one target case and two
metric-validation controls; exact UMI equality is the declared molecule
identity; the target span is derived from sealed assemblies. No MiCall, RAM,
timing, Psi, admission, promotion, enablement or qualification claim is
made. The feature stays default-off.
