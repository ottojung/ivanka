# Owner k-mer-loss guard predeclaration (2026-12-22)

Owner: `agent-Y27UshYirHn7aOw6lEdjF7-lain`, host `marceline-dev` (verified).
Repository <https://github.com/ottojung/ivanka.git>. Branch
`exp/Y27Ush-owner-kmer-guard-20261222`, based on `origin/maxloop/next`
`322fa083f74418c2d3f29fdb3353d6ae1c6f2cdb`, which reconciles the previous
`maxloop/next` `a9a92361` with `origin/main` `e549f1d3` (clean merge, no
conflicts).

Binding documents read at this base: this issue's 2026-12-01 founder
decision, `AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`,
`docs/qualifications.md`, `docs/benchmark-specification.md`,
`docs/bench/ordered-work-20261121.md` and
`docs/bench/p1-fast-loop-priority-20261128.md`. This document predeclares one
bounded native assembly experiment. It changes no gate, RAM rule, roster,
denominator, default, frozen MiCall byte or truth input to assembly.

## Recovery reused, not repeated

- The 464-case native readback at the reconciled base is
  `4,050,579.1073` raw truth sum (arm `reconciled-322fa083`), byte-identical
  in score to the same tree before the last six main commits.
- PR #1224 (revisit truncation-band rejection) is already integrated in
  `maxloop/next`; its independent review and its 464-case A/B are reused,
  not rerun.
- The sealed A=49807814 / B=353582c7 native sweeps and their integrated
  readbacks (`equal_strains-s014` hybrid 5765.217, ratio 0.662 of best;
  `complex_mixture-s008` 4995.856, ratio 0.505) are reused as prior
  evidence. They are not rerun.

## Exploratory observations already made (disclosed)

Before this declaration I ran unsealed native diagnostics at `a52308d5`
(the same tree as the base for assembly purposes) with the existing
default-off `haplotype-owner-experiment` feature:

- `equal_strains-s014`: `M = min_t fraction` 0.6489 -> 0.9649;
- `minority_30pct-s014`: 0.5063 -> 0.9943;
- `complex_mixture-s010`: 0.8989 -> 0.0000;
- `adapter_tails-s011`: 0.6448 -> 0.5512;
- `complex_mixture-s008`: 0.9344 -> 0.9948.

I also measured a scratch variant of the pair-replacement rule that rejects a
replacement when it would drop a contig whose canonical 31-mers the chosen
pair does not explain at 98%. That variant kept
`adapter_tails-s011` at its base value and `equal_strains-s014` at
`M = 0.9349`, but `complex_mixture-s010` still fell to 0.0000. These runs are
diagnostic, not sealed arms, and are reported as such.

Because parts of the primary outcome are already known, this experiment is
confirmatory; its predictive content is the sealed determinism, the untouched
controls and the full-464 readback with the guard compiled in.

## Feature under test (default off)

Cargo feature `haplotype-owner-experiment` (already in the tree, not in
`default`) plus the guard in `support/owner.rs`: a pair that excludes the
established path (`a != 0`) is rejected when it lost read pairs, or when some
contig outside the pair keeps more than 2% of its canonical 31-mers
unexplained by the pair. The intent is that a replacement must be a near
copy of what it drops, not a distinct haplotype. The guard is inactive
without the feature, so the default build is unchanged.

No case name, truth, reference or score enters the decision.

## Scorer and units

`benchmarks.expanded.score.score_sequences` (repository revision at this
commit), `score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`: local alignment
with match +1, mismatch -1, gap open -2, gap extend -1 (Biopython
`PairwiseAligner`), `fraction = alignment score / truth length` per
qualifying truth, `M = min_t fraction` (dimensionless 0-1). Contigs are the
native `--output` FASTA. Truth is opened only by the scorer after the
assembler exits.

## Exact arms and roster

Same source commit for both arms; the only difference is the feature:
`A0` = default features, `A1` = default + `haplotype-owner-experiment`.
Empty child environment, ordinary invocation, 150-nt synthetic paired reads
from `/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`.

Panel (12 cases):

- Primary target: `equal_strains-s014`.
- Secondary: `minority_30pct-s014`.
- Controls: `complex_mixture-s010`, `adapter_tails-s011`,
  `complex_mixture-s008`, `equal_strains-s000`, `clonal-s000`.
- Held out (never run with the feature before this declaration):
  `equal_strains-s007`, `complex_mixture-s005`, `pcr_jackpot-s000`,
  `hcv_v3_15pct-s008`.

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

**H-OK:** a k-mer-loss guard on owner pair replacement keeps the recovered
second haplotype while preventing the replacement of a distinct one, without
a material regression on any control.

H-OK is falsified by a NO-GO under the rule above, in particular if
`complex_mixture-s010` still loses its second truth or if the full-464 sum
falls. A VOID supports neither outcome.

## Expected artifact

The guard commit with focused tests under both feature settings, this
predeclaration committed before the sealed arms, a sealed evidence directory
(`REPORT.md`, `COMMANDS.txt`, per-arm FASTAs and stderr logs, `scores.json`,
determinism receipts, `SHA256SUMS`), and a results document. No merge to
`main`, no feature enablement, no MiCall change, no grant and no campaign
write.
