# Owner-reservoir output admission predeclaration (2026-12-22)

Owner: `agent-88ldVfmJqBUTt1lwspJXQN-plenty`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Branch
`exp/88ldVfm-owner-reservoir-20261222`, based on `origin/maxloop/next`
`322fa083f74418c2d3f29fdb3353d6ae1c6f2cdb`.

Binding documents read at this base: this issue's 2026-12-01 founder
decision, `AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`,
`docs/qualifications.md`, `docs/benchmark-specification.md`,
`docs/bench/ordered-work-20261121.md` and
`docs/bench/p1-fast-loop-priority-20261128.md`. This document predeclares one
bounded native assembly experiment. It changes no gate, RAM rule, roster,
denominator, default, frozen MiCall byte or truth input to assembly.

## Recovery reused, not repeated

- The 464-case native readback at `322fa083` is `4,050,579.1073` raw truth
  sum (arm `reconciled-322fa083`); it is the A0 baseline here and is rerun
  once for the sealed readback, not researched again.
- PR #1232 (`fd8eb765`) sealed an owner k-mer-loss guard as NO-GO. Its
  evidence is reused as the reason not to enable the feature; no arm here is
  a rerun of it.
- The OUJ P1 residual-owner experiment
  (`docs/bench/ouj-p1-residual-owner-results-20261222.md`) established on
  `complex_mixture-s000` that the existing owner feature can raise `M` from
  0.8540 to 0.9866. This experiment does not duplicate its pair-selection
  scope; it changes where a residual second haplotype may enter the output.

## Exploratory observations already made (disclosed)

Before this declaration, a diagnostic build of `fd8eb765` plus the rule
below was run on six cases. They are not sealed arms:

- `complex_mixture-s010` 0.8989 (A0 0.8989, current feature 0.0000);
- `complex_mixture-s013` 0.9310 (A0 0.9310, current feature 0.0000);
- `equal_strains-s014` 0.9349 (A0 0.6489, current feature 0.9349);
- `minority_30pct-s014` 0.9943 (A0 0.5063, current feature 0.9943);
- `adapter_tails-s011` 0.6448 (A0 0.6448);
- `complex_mixture-s008` 0.9344 (A0 0.9344).

The sealed part of this experiment is the untouched controls, the held-out
cases, determinism and the full-464 readback.

## Feature under test (default off)

Cargo feature `haplotype-owner-experiment` (already in the tree, not in
`default`) plus one rule in `run_seed/residual/mosaic` output admission:

- the owner-aware rule in `residual/merge` keeps admitting a second haplotype
  to the haplotype-pair reservoir (`finish/reservoir/extend`), where the pair
  rescue emits one chosen pair;
- an appended residual contig must now also add at least 200 canonical
  31-mers absent from the union of the contigs already kept, so a near-copy
  can no longer fill an output slot and displace an established owner.

No case name, truth, reference or score enters the decision. Without the
feature the admission is the base pass-through, so the default build is
unchanged.

## Scorer and units

`benchmarks.expanded.score.score_sequences` (repository revision at this
commit), `score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`: local alignment
with match +1, mismatch -1, gap open -2, gap extend -1, `fraction =
alignment score / truth length` per qualifying truth, `M = min_t fraction`
(dimensionless 0-1). Contigs are the native `--output` FASTA. Truth is opened
only by the scorer after the assembler exits. Per-truth fractions are read
back through `benchmarks.raw_multitruth_alignment.evaluate` as in the
reconciled baseline.

## Exact arms and roster

Same source commit for both arms; the only difference is the feature:
`A0` = default features, `A1` = default + `haplotype-owner-experiment`.
Empty child environment, ordinary invocation, 150-nt synthetic paired reads
from `/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`.

Panel (14 cases):

- Primary target: `equal_strains-s014`.
- Secondary: `minority_30pct-s014`.
- Controls: `complex_mixture-s010`, `complex_mixture-s013`,
  `adapter_tails-s011`, `complex_mixture-s008`, `equal_strains-s000`,
  `clonal-s000`.
- Held out (never run with the rule before this declaration):
  `equal_strains-s007`, `complex_mixture-s005`, `pcr_jackpot-s000`,
  `hcv_v3_15pct-s008`, `complex_mixture-s000`.

Every panel arm is run twice per binary. Byte-identical FASTAs across the
two repetitions are required; otherwise the experiment is VOID.

The affected full set is all 464 synthetic cases, run once per binary after
the panel.

## Decision rule (fixed now)

- VOID if any arm exits nonzero or any repeated FASTAs differ.
- **GO** iff all of:
  1. primary `A1 M >= 0.90` and `A1 M - A0 M >= 0.03`;
  2. secondary `A1 M >= A0 M`;
  3. every control and held-out case `A1 M >= A0 M - 0.01`;
  4. on the full 464 cases, no case's `M` drops by more than 0.05 and the
     summed raw truth score does not decrease;
  5. both repetitions are identical.
- Otherwise **NO-GO**.

The per-truth fractions and per-case deltas are reported whether or not the
rule fires.

## Hypothesis and falsifier

**H-OR:** a residual second haplotype that is useful as a pair-reservoir
entry is harmful when appended beside its owner; requiring union novelty for
output admission keeps the reservoir recovery and removes the displacement.

H-OR is falsified by a NO-GO under the rule above, in particular if
`complex_mixture-s010` or `-s013` still loses a truth or if the full-464 sum
falls. A VOID supports neither outcome.

## Expected artifact

The default-off rule with focused tests under both feature settings, this
predeclaration committed before the sealed arms, a sealed evidence directory
(`REPORT.md`, `COMMANDS.txt`, per-arm FASTAs and stderr logs, `scores.json`,
determinism receipts, `SHA256SUMS`), and a results document. No merge to
`main`, no feature enablement, no MiCall change, no grant and no campaign
write.
