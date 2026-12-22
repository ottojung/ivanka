# OUJ P1 owner-margin replacement objective predeclaration (2026-12-22)

Owner: `agent-8olj39vNyRLKdeYAqpCtWC-guide` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Binding documents read at `origin/main` `07734d29`: the 2026-12-01 founder
decision on this issue, `AGENTS.md` and
`docs/intents/021-alignment-ram-qualification.md`. Source base for this
mechanism: `4e939385b09f` on `ouj-p1-owner-exchange-20261222` (the reviewed
owner-exchange head after its one test-coverage repair; NOT merged). Its base
is the sealed `R_NL` head `340cc447`.

## Recovery this question starts from

The sealed haplotype-owner chain on this issue:

- generalization (52 sealed cases): the three-part bundle was **NO-GO**;
- ablation: `N` alone is a harm-owner, `P` alone and `L` alone are neutral;
- pairwise unions: no pair is a safe gain-owner; `P+L` is safe but reaches
  only one rescue;
- round budget (`R_N`, `R_NP`): both mixed, with a surviving
  `complex_mixture-s003/truth_0` loss;
- `R_NL` on the fresh `s016..s031` block: **harm-owner**, `Rescue = 1/3`;
- attribution (`ouj-p1-attribution-results-20261222.md`): **no single
  mechanism**. `N` (per-owner residual novelty, with the one-contig round
  cap) is primary for all six large wins (+0.0365..+0.1363) and for the
  `minority_30pct-s020`/`-s027` per-truth losses. `L` directly changed the
  output in exactly two cases: `complex_mixture-s019` (identical rescue
  pool; the `A0` winner `(2,9)` with `lost=87` and `smaller=1865` was
  vetoed, `truth_1 -0.0308`) and `complex_mixture-s031` (`(3,7)` with
  `lost=194` vetoed, `(0,7)` with `lost=0` emitted; `truth_0 +0.0104`).
  `complex_mixture-s018` and `minority_30pct-s027` are `N`+`L`
  interactions.

Reading: `L` prices reads, not owners, and the exchange guard repairs that
pricing (`min` per incoming contig, not pooled). The exchange guard is still
only an **admission** rule: it accepts or vetoes a pair, but among the pairs
it accepts the winner is still chosen by read support
(`fit.union`, `fit.smaller`, then total length and indices). The attribution
table's `L` cases are selection events as much as veto events: in
`complex_mixture-s031` three pairs were admissible in `A0` (unions 6227,
6229, 6384) and the guard switched which one was emitted. The next distinct
question is therefore the **objective among owner-admissible pairs**, not
another count of the same guard.

Concurrent and distinct: `exp/88ldVfm-owner-reservoir-20261222` changes the
reservoir append rule (union novelty for an output append). This document
changes the rescue search's ordering of replacement/augmentation candidates
using per-owner compensation; it does not touch the reservoir.

## The question

**H-OM: on a fresh seed block, does ranking candidate rescue pairs by owner
content margin (larger first), ahead of the legacy read-support key, retain
`N`'s rescues and remove the `N`/`L` per-truth losses?**

## Mechanism and exact code change (default off)

New Cargo feature `haplotype-owner-margin = ["haplotype-owner-exchange"]`,
not in `default` and not part of the `haplotype-owner-experiment` bundle
(that bundle keeps its sealed meaning).

- `rescue/owner/mod.rs`: `Owners::margin(a, b) -> i64` computes, exactly as
  the reviewed exchange predicate,
  `lost = |K0 \ (Ka u Kb)|`, `gain_a = |Ka \ K0|`, `gain_b = |Kb \ K0|`,
  and returns `min(gain_a, gain_b) as i64 - lost as i64`.
  `Owners::exchange(a, b)` becomes `self.margin(a, b) >= 0`; its boolean
  behavior is unchanged from `4e939385`.
- `rescue/search.rs`: when `haplotype-owner-margin` is enabled, the
  candidate key is
  `(margin, fit.union, fit.smaller, Reverse((x + y, a, b)))`;
  when it is disabled the key is exactly the reviewed
  `(fit.union, fit.smaller, Reverse((x + y, a, b)))`.
  Larger margin is preferred first; the legacy key breaks margin ties.
- Unchanged: the `placed`/`union`/`smaller` floors, `novel`, `split`,
  the exchange veto, augmentation handling, the default 2%/5% read-loss
  allowance, and every gate, threshold, RAM, missingness and MiCall rule.
  With the feature off the behavior is the sealed/reviewed behavior.

Why margin first: every pair that reaches the key has already cleared the
read-support floors (`fit.union * 100 >= placed * 90`,
`fit.smaller * 100 >= total * 10`), the novelty/split rules and the exchange
admission guard. Read support is therefore already bounded below; the only
decision-relevant quantity left is how much owner content the replacement
pays for. The legacy key then orders equal-margin candidates. Augmentation
(`a == 0`) has margin 0 by construction (no owner is retired), so a
replacement with a positive margin is preferred to an append, and a
zero-margin replacement competes with an append on read support.

## Arm and decision rule (predeclared; NOT run in this increment)

No P1 slot or operator grant exists for a new arm, so this predeclaration is
not followed by an arm run. The exact slot need is one P1 slot/operator
grant for a 52-case `A0`-vs-`R_NM` native arm (208 assembly runs). If one is
licensed later:

- Fresh block `s048..s063`, the next stride-16 development block after the
  exchange arm's reserved `s032..s047`. `benchmarks/expanded/fresh_seed_experiment.py`
  automates only the first step (`s000..s015 -> s016..s031`), so this block
  is generated by the same
  `benchmarks.expanded.synthetic.generate_case(family, seed, 10000)` call
  with explicit seeds, truth-validated by `hxb2_truth.validate`; it is not
  the `s900..` validation holdout.
- Targets: all 16 seeds of `equal_strains`, `complex_mixture` and
  `minority_30pct` (48). Controls: `clonal-s048`, `clonal-s053`,
  `discordant_pairs-s048`, `discordant_pairs-s053` (4). Total 52.
- `A0` default and `R_NM` = `haplotype-owner-novelty,haplotype-owner-margin`,
  twice each: 208 native runs, empty child environment, ordinary
  invocation, native `--output` FASTA.
- Scorer: the repository `benchmarks.expanded.score.score_sequences` at the
  source, `score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`,
  `M = min_t fraction`.

VOID if any run exits nonzero or lacks output, any repetition pair is not
byte-identical, any control has `M_0 < 0.90`, any qualifying truth is
missing, or any manifest's `score_model_revision` is not 2.

- **Safety_M**: every case `delta_M >= -0.01`; every qualifying truth
  `fraction_M >= fraction_0 - 0.02`.
- **Severe set**: the three target cases with the smallest `A0 M`, fixed by
  `A0` alone before `R_NM` is scored.
- **Rescue_M**: number of the severe set with `delta_M >= +0.05`.
- Classification: gain-owner iff `Rescue >= 2`; harm-owner iff Safety fails;
  mixed iff both; otherwise neutral.

Outcome mapping, fixed before any `R_NM` run:

1. safe gain-owner: candidate for a fresh independent GO experiment; not an
   enablement.
2. gain-owner and harm-owner: margin is not separable either; the next
   question is owner-aware residual admission or downstream selection, not
   another replacement ordering.
3. `Rescue < 2`: `N`'s rescues do not survive owner-margin ordering; the
   next question is which owner each rescue needs.
4. neither: neutral; `P+L` remains the safe fallback.
5. VOID supports no attribution.

Per-case and per-truth deltas are reported for `R_NM` whether or not the
rule fires. The sealed `R_NL` `s016..s031` and `R_NX` `s032..s047` tables
(if the latter exists) are descriptive comparisons only; they are not
decision inputs and the arm is not retuned on them.

## Hypothesis and falsifier

H-OM is supported on the future arm if `R_NM` is a safe gain-owner, or if it
removes the harm while retaining at least two severe rescues. It is
falsified if a gain-owner stays a harm-owner (mapping 2) or the rescues
disappear (mapping 3). A VOID supports neither outcome.

## Gates for this increment

`cargo fmt --all -- --check`; `cargo test --release --locked` for the
default, `haplotype-owner-exchange` and `haplotype-owner-margin`
configurations; the CI clippy deny set
(`-D clippy::correctness -D clippy::suspicious -D clippy::perf
-D clippy::complexity`) for default, exchange and margin; and
`python3 benchmarks/reference_isolation.py`. Default features must be
unchanged.

## Expected artifact

This predeclaration committed and pushed (Otto-signed, agent co-author
trailer) before the implementation is measured; then the default-off
implementation with focused tests, a status document with the exact gate
counts and the mutation check, and a pushed non-force branch. No merge, no
feature enablement, no MiCall, no grant and no campaign write.

## Limits

- No arm is licensed or run in this increment, so there is no GO/NO-GO on
  the mechanism and no generalization claim.
- The sealed traces contain no exact `(union, smaller)` tie among logged
  admissible pairs, so this mechanism is not a tie-break: it acts whenever
  two admissible pairs have different margins. That makes it distinct from
  the reviewed exchange guard, not proven better.
- Canonical 31-mer content is orientation-independent but is not a phase
  proof; the margin is a replacement heuristic, not haplotype resolution.
- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The feature stays default off; no arm changes production behavior.
