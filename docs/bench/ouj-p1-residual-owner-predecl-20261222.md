# OUJ P1 residual-owner haplotype pair predeclaration (2026-12-22)

Owner: `agent-2a64cuUM1G9w8v9EHpqgRk-potent`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Branch
`qmet/2a64cuUM-ouj-p1-assembly-20261222`, started from the sealed predecessor
`qmet/6pnxGbz4-ouj-p1-native-20261222` `775a9fa9`, whose parent is
`origin/maxloop/next` `9fec15c1cece31c8cdbbf4d39b8db7380eb635f2`.

Binding documents read at this base: the 2026-12-01 founder decision on
this issue, `AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`,
`docs/qualifications.md` and `docs/bench/p1-fast-loop-priority-20261128.md`.
This document predeclares one bounded native assembly experiment. It changes
no gate, RAM rule, roster, denominator, default, frozen MiCall byte or truth
input to assembly.

## Recovery reused, not repeated

- The sealed A0 panel (`8b5167f1`, source `49807814`) decided CONFIRM-CAP;
  its optional A1 `3e163faa` was never admitted.
- The predecessor's sealed evidence at
  `/tmp/opencode/6pnxGbz4-ouj-p1-20261222/evidence` and its `/workspace`
  mirror `/workspace/6pnxGbz4-ouj-p1-20261222-evidence` verifies against
  `SHA256SUMS` (13/13 OK). Its decision was OPEN-UPSTREAM-RM with
  `complex_mixture-s000` the only `upstream-loss` primary (assembly
  `M = 0.8735` on `truth_0` at source `49807814`).
- No prior arm is rerun here. This experiment runs the current source only.

## Source drift disclosed

`49807814` is an ancestor of main, not the current line. On the current base
the same `score_sequences` readback of `complex_mixture-s000` gives assembly
`M = 0.8540`, weakest truth `truth_1` instead of `truth_0`. The identity of
the weakest truth is source-dependent; the sealed predicate (`assembly
M < 0.90`) is not. This predeclaration therefore fixes the exact case and
both qualifying truths and uses `M = min_t fraction`, the sealed stage
statistic, so no truth is selected after the result.

## Exploratory observations already made (disclosed)

Before this declaration I diagnosed the base arm's assembly output. These
native diagnostic runs are not sealed and are reported as such:

- base default source: `M = 0.8540` (`truth_0` 0.9888, `truth_1` 0.8540),
  contigs 10138 and 9820;
- the residual pass already generates a 9647-nt candidate scoring
  `truth_0` 0.8858 / `truth_1` 0.9869, but the union-based novelty rule
  rejects it (31 novel 31-mers against the union of the emitted contigs,
  while each single emitted contig leaves hundreds);
- with the three feature parts below the same case measured `M = 0.9866`
  (`truth_0` 0.9996, `truth_1` 0.9866), contigs 10138 and 9644.

Because the primary outcome is already known, this experiment is
confirmatory for `complex_mixture-s000`; its predictive content is the
controls, the held-out related mixture and the determinism requirement,
which were never run with the feature before this declaration.

## Feature under test (default off)

Cargo feature `haplotype-owner-experiment`, not in `default`. One theme:
attribute evidence to one owned path instead of to the union of paths.

1. Residual novelty (`run_seed/residual/merge.rs`): a fresh contig is
   redundant only when one emitted contig explains it (`>= 200` of its
   canonical 31-mers absent from that contig); the default rejects when the
   union of emitted contigs explains it.
2. Residual pool (`run/finish.rs`, `run/finish/reservoir/extend.rs`):
   residual-pass contigs join the haplotype-pair reservoir after the
   count-ranked originals, capped at 15, deduplicated by the existing
   reciprocal-95% rule. Residual support is in residual-read units, so these
   entries never displace an original by a mixed count.
3. Loss-free replacement (`run/read_backed/ranking/rescue/search.rs`): a
   pair that excludes the established selected contig (`a != 0`) is
   admissible only if it loses none of that contig's placed read pairs;
   the default tolerates up to 2% loss.

No case name, truth, reference or score enters any of these decisions.

## Scorer and units

`benchmarks.expanded.score.score_sequences` (repository revision at this
commit), `score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`: local alignment
with match +1, mismatch -1, gap open -2, gap extend -1 (Biopython
`PairwiseAligner`; `parasail` is absent on this host), `fraction = alignment
score / truth length` per qualifying truth, `M = min_t fraction`
(dimensionless 0-1). Contigs are the native `--output` FASTA. Truth is opened
only by the scorer after the assembler exits.

## Exact arms and roster

Same source commit for both arms; the only difference is the feature:
`A0` = default features, `A1` = default + `haplotype-owner-experiment`.
Empty child environment, ordinary invocation, 150-nt synthetic paired reads
from `/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`.

Primary: `complex_mixture_s000` = `complex_mixture-s000`, both qualifying
truths (`truth_0`, `truth_1`), reported separately and as `M`.

Controls (4):
- clonal: `clonal-s000`, `clonal-s011`;
- phase-negative: `discordant_pairs-s000`, `discordant_pairs-s011`.

Held-out generalization guard (never run with the feature before this
declaration): `complex_mixture-s005`, the next `complex_mixture` case in the
sealed roster order.

Every arm is run twice per binary. Byte-identical FASTAs across the two
repetitions are required; otherwise the experiment is VOID.

## Decision rule (fixed now)

- VOID if any arm exits nonzero, any repetition differs, or any control's
  base `M < 0.90`.
- **GO** iff:
  1. primary `A1 M >= 0.90`;
  2. primary `A1 M - A0 M >= 0.03`;
  3. every control `A1 M >= A0 M - 0.01`;
  4. held-out `A1 M >= A0 M - 0.01`.
- Otherwise **NO-GO**.

The per-truth fractions are reported whether or not the rule fires. A
control improvement is recorded descriptively; it is not required.

## Hypothesis and falsifier

**H-OP:** single-owner residual evidence plus loss-free pair replacement
recovers the second qualifying haplotype of a related mixture at the
assembly stage without disturbing clonal or phase-negative controls.
H-OP is falsified by a NO-GO under the rule above, in particular if the
primary stays below 0.90 or any guard regresses by more than 0.01. A VOID
supports neither outcome.

## Expected artifact

A feature commit (default-off, with focused tests under both feature
settings), this predeclaration committed before the sealed arms, a sealed
evidence directory (`REPORT.md`, `predecl.md`, per-arm FASTAs and stderr
logs, `scores.json`, determinism receipts, `SHA256SUMS`) with a `/workspace`
mirror, and a results document. No merge, no feature enablement, no MiCall,
no grant, no campaign write.
