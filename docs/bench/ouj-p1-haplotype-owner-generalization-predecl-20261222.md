# OUJ P1 haplotype-owner generalization predeclaration (2026-12-22)

Owner: `agent-WeACrv6NMC6XUwMsFUSdVQ-myxo` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>. Branch
`ouj-p1-haplotype-owner-generalization-20261222`, started from
`origin/maxloop/next` `ef5d5ac7f290eacb3ccac7060f905592eddb8724`.

Binding documents read at this base: the 2026-12-01 founder decision on this
issue, `AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`,
`docs/qualifications.md` and `docs/bench/p1-fast-loop-priority-20261128.md`.
This document predeclares one bounded native assembly experiment. It changes
no gate, RAM rule, roster, denominator, default, frozen MiCall byte or truth
input to assembly.

## Recovery reused, not repeated

- The prior decision (`docs/bench/ouj-p1-residual-owner-results-20261222.md`,
  integrated at `de2ec384`, review APPROVE) was a GO on one related-mixture
  primary (`complex_mixture-s000`), four controls and one held-out case
  (`complex_mixture-s005`). It is not rerun here; none of its six cases is in
  this roster.
- The feature is already present in `maxloop/next` and is still default off:
  `Cargo.toml` lists `haplotype-owner-experiment = []` and it is absent from
  `default`.
- `de2ec384` is an ancestor of the pinned source `ef5d5ac7`.

## Source drift disclosed

Between `83a52599` (the prior feature commit) and `ef5d5ac7` the repository
changed six files (+275/-7), all in the bounded-revisit/truncation area
(`docs/bench/revisit-truncation-band-20261222.md` and
`src/assembler/run_seed/assembly/primary/`). None of the paths touched by
`haplotype-owner-experiment` changed, but this experiment measures the
current `maxloop/next` source, not the prior branch.

## Exploratory observations already made (disclosed)

Before this declaration I ran the **default** binary only (A0), once per
roster case, to confirm that the roster has measurable headroom and that all
inputs assemble. A1 was never run on any roster case. At A0, of 48 target
cases 10 have `M < 0.95` and 5 have `M < 0.90`: equal_strains-s014 0.8018,
equal_strains-s004 0.9187, equal_strains-s010 0.9438, complex_mixture-s000
0.8540, complex_mixture-s009 0.8776, complex_mixture-s010 0.8989,
complex_mixture-s013 0.9310, complex_mixture-s008 0.9344, minority_30pct-s014
0.8435, minority_30pct-s004 0.9406. The four controls are 0.9994-1.0000.
These A0 values are exploratory; the sealed decision uses the two sealed
repetitions below.

## Feature under test (default off)

Cargo feature `haplotype-owner-experiment`: attribute evidence to one owned
path instead of to the union of paths.

1. Residual novelty (`run_seed/residual/merge.rs`): a fresh contig is
   redundant only when one emitted contig explains it; the default rejects
   when the union of emitted contigs explains it.
2. Residual pool (`run/finish.rs`, `run/finish/reservoir/extend.rs`):
   residual-pass contigs join the haplotype-pair reservoir after the
   count-ranked originals, capped at 15, deduplicated by the existing
   reciprocal-95% rule; residual support is in residual-read units.
3. Loss-free replacement (`run/read_backed/ranking/rescue/search.rs`): a
   pair that excludes the established selected contig is admissible only if
   it loses none of that contig's placed read pairs; the default tolerates
   up to 2% loss.

No case name, truth, reference or score enters any of these decisions.

## Scorer and units (pinned)

`benchmarks.expanded.score.score_sequences` at `ef5d5ac7`
(sha256 `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`),
`score_model_revision = 2` from each manifest, `MIN_ABUNDANCE = 0.15`: local
alignment with match +1, mismatch -1, gap open -2, gap extend -1 (Biopython
`PairwiseAligner`), `fraction = alignment score / truth length` per
qualifying truth, `M = min_t fraction` (dimensionless 0-1). The raw
`raw_multitruth_exclusive_alignment_v1` readback
(`benchmarks/raw_multitruth_alignment.py`, sha256
`59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`)
is reported descriptively. Truth is opened only by the scorer after the
assembler exits.

## Exact arms and roster

Same source commit `ef5d5ac7` for both arms; the only difference is the
feature: `A0` = default features, `A1` = default + `haplotype-owner-experiment`.
Empty child environment, ordinary invocation, 150-nt synthetic paired reads
from `/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`,
native `--output` FASTA, no seeds and no other arguments.

Target roster T (48 cases, all indices, none used by the prior decision):

- equal_strains-s000 .. equal_strains-s015 (2 truths, nominal 0.5/0.5);
- complex_mixture-s000 .. complex_mixture-s015 (4 truths, nominal
  0.65/0.25/0.08/0.02; qualifying truths are the >= 0.15 ones);
- minority_30pct-s000 .. minority_30pct-s015 (2 truths, nominal 0.7/0.3).

Controls C (4 cases, fresh indices, one clonal and one phase-negative per
depth mode): clonal-s001, clonal-s006, discordant_pairs-s001,
discordant_pairs-s006.

Every arm/case is run twice. Byte-identical FASTAs across the two
repetitions are required; otherwise the experiment is VOID.

## Decision rule (fixed now)

For case `c` and arm `a`, `M_a(c) = min_t fraction_a(c,t)` over qualifying
truths; `delta(c) = M_1(c) - M_0(c)`; a case is *improved* when
`delta >= +0.01`; the *weak* set is `W = {c in T : M_0(c) < 0.95}` and the
*severe* set is `S = {c in T : M_0(c) < 0.90}`.

VOID if any run exits nonzero or lacks output, any repetition pair differs,
any control has `M_0 < 0.90`, any qualifying truth is missing from the
scorer output, or any manifest's `score_model_revision` is not 2.

**GO** iff all four hold:

1. Safety: for every case in `T ∪ C`, `delta(c) >= -0.01`, and for every
   qualifying truth `t`, `fraction_1(c,t) >= fraction_0(c,t) - 0.02`.
2. Breadth: at least 12 target cases are improved, including at least 2
   from each of equal_strains, complex_mixture and minority_30pct.
3. Depth: `sum_{c in T} max(delta(c), 0) >= 0.60`.
4. Weak rescue: at least 5 cases in `W` are improved, and at least 2 cases
   in `S` reach `M_1 >= 0.90`.

Otherwise **NO-GO**. A NO-GO keeps the feature default off. Per-truth
fractions and per-case deltas are reported whether or not the rule fires.

## Hypothesis and falsifier

**H-OP-GEN:** the residual-owner mechanism generalizes beyond
`complex_mixture-s000`: it raises the per-truth minimum on equal-strain,
complex-mixture and minority-mixture cases without lowering any case or
qualifying truth beyond the safety margins.

H-OP-GEN is falsified by a NO-GO under the rule above; in particular by any
safety violation, by fewer than 12 improved cases, by improvement confined
to fewer than three families, by total improvement below 0.60, or by failure
to rescue the weak/severe subset. A VOID supports neither outcome.

## Expected artifact

This predeclaration committed and pushed before any A1 run; a sealed
evidence directory (`REPORT.md`, `predecl.md`, `COMMANDS.txt`, `score.py`,
per-arm FASTAs and stderr logs, `scores.json`, determinism receipts, exact
binaries, `SHA256SUMS`) with the `/tmp/opencode` copy authoritative and a `/workspace` mirror when the shared store keeps it; and a results document.
No merge, no feature enablement, no MiCall, no grant, no campaign write.
