# A simpler, model-based core (Intent 027, milestone 4)

[Intent 027](intents/027-production-readiness.md) asks for one graph or
likelihood model in place of the count and ratio cutoffs spread over about
20 reshaping stages. This page says what the model is, how the change is
made in steps that each stay measurable, and when the milestone is done.
It adds no qualification and changes no check.

## What the assembler decides today

MiCall calls Ivanka in two ways (frozen MiCall,
`micall/core/benchmark_assembler.py`): on its trimmed reads alone, or with
`--seeds` when its V3 amplicon merge produced contigs. The two calls take
different paths through the code.

- **Standard path** (no options): solid seeds, greedy extension, deep
  seeds, reservoir ranking and redundancy, read-backed scoring and the
  primary pick, trimming and tiling, then about 20 special-case stages
  (primary overrides, circle repair, independent secondaries, reservoir
  cascade, collapsed-repeat, fusion and tandem splits, repeat trim,
  terminal polish, novel append).
- **Seeded path** (`--seeds`): native fragments grown from the supplied
  seeds, ranked and written by their own rules; the read-backed pipeline is
  skipped.

Every keep, drop, split and stop decision on both paths is a count or a
ratio against a fixed constant: 15%, 95%, a 4/5 length ratio, at least 3
reads of depth, at least 2 k-mer loci per pair, 1,000 spanning pairs, and
so on. Most real samples reach Ivanka with `--seeds`, so the seeded path
is the main production path for them (see `benchmarks/output_lock/README.md`
for which stages fire on which inputs).

## The model

Ivanka's output is a set of contigs. The model scores a set by how well it
explains the reads, minus a price for each contig:

```text
score(C) = sum over sampled pairs p of log P(p | C) - |C| * price
P(p | C) = sum over contigs c in C of w_c * P(p | c) + w_0 * P(p | noise)
```

- `P(p | c)` places the pair on contig `c` in either orientation, with a
  quality-aware substitution and indel emission and an insert-size term;
  pairs that do not place get only the noise term.
- The weights `w` are fitted by a fixed number of EM rounds, so close
  mixtures (a 5% minority, two equal strains) are explained by two contigs
  only when the reads need both.
- `price` is the description cost of a contig: half the log of the number
  of sampled pairs for its weight, plus a cost per base of contig length.
  This is the one tuning constant that replaces the selection cutoffs, and
  it is fixed before the first measured comparison.

The selection is a greedy search over a bounded candidate pool: start from
the best single contig, add the candidate that raises the score most, drop
any contig whose removal raises it, and stop when no move helps. Contig
ends are set by the same score: a terminal stretch is kept only while the
reads it explains outweigh its length cost.

The candidates still come from the graph: extension, its fork alternates,
the deep seeds and, on the seeded path, the native fragments. Today's
special-case stages that build new sequences (a split at a junction, a
repeat join, a circle rotation) become candidate generators: they add
candidates to the pool and no longer decide anything. Stages that only keep
or drop (redundancy, primary overrides, independent-secondary rules) go
away, because the score makes that decision.

This is Ivanka's own assembly objective. It is not the benchmark's exact
likelihood diagnostic (fixed prior, substitutions only, no fitted
abundance; [benchmark specification](benchmark-specification.md)), it sees
no reference, and Ivanka still runs no benchmark diagnostic inside itself.

## Why this helps the complexity bounds (milestone 5)

With at most `N` sampled pairs (today's 80,000 cap), at most `M` candidates
(today's 16-contig masks bound the output; the pool is capped the same
way), contig length at most `L` and `T` EM rounds, placement is
`O(N * read length)` lookups in a k-mer index of `O(M * L)` entries, EM is
`O(T * N * M)` and the greedy search makes `O(M)` moves of `O(T * N * M)`
each. Every quantity is bounded by an input size or a fixed cap, which a
stack of independent cutoff stages does not give.

## Steps

Each step either leaves every locked output unchanged, which the output
lock and the host locks prove, or is measured on the full benchmark like
any candidate build.

1. **Remove code the default build never compiles.** Written and
   reviewed in December 2026: the seven cargo features that are off by
   default (late forks, phase variants, shadow pairs, residual-fragment
   emission, pair replacement and others) and about 1,130 lines behind them
   go, with the lists and parameters that only they use. The output lock
   matched on every run. Like every source change it goes to the
   integration branch `maxloop/next` and reaches main only with a measured
   build (AGENTS.md, "Main carries only measured Ivanka builds").
2. **Score without deciding.** Add the model as a report: for every run,
   the score of the emitted set and of the set the greedy search would
   pick, on standard error. Output unchanged. This measures how often the
   two agree on the benchmark before anything changes.
3. **Let the model select on the standard path.** The existing candidate
   pool feeds the greedy search; redundancy, the primary pick and the
   independent-secondary rules are removed. Measured; must keep P0 to P5.
4. **Fold the special-case stages in, one at a time.** Each builder becomes
   a candidate generator and each keep/drop rule is deleted. A stage that
   adds nothing measurable is deleted outright. Measured after each.
5. **The seeded path.** The supplied seeds join the candidate pool and the
   native-fragment ranking is removed, so both MiCall calls run one core.

## First prototype (step 2), December 22, 2026

Branch `claude/model-core-report` adds the model behind the cargo feature
`model-report`, which the default build does not compile. It samples up to
2,000 distinct pairs evenly, places each mate by exact 21-mer anchors with
an ungapped 1% substitution model, fits the weights in 30 EM rounds, and
prices each contig at two bits per base no earlier contig shares, the log
of its length per novel stretch and half the log of the sample size. A
stretch that no pair it explains covers costs what the fitted read rate
makes it cost.

On 174 generated cases (every family, seeds 2 to 7, 10,000 pairs, raw
reads, standard path), picking from the same candidates the current stages
start from, the model's set scores the same as Ivanka's output on 164
cases, higher on 7 and lower on 3, by a 25-mer stand-in for the exclusive
truth score (mean 8,717 against 8,710). On 55 realistic cases at 100-fold
and 300-fold it is higher on 5 and lower on none (mean 9,629 against
9,599). An indel-aware placement (one indel per read) changed nothing on
these inputs.

So selection by the model alone reaches the current stages' quality, not
more, and it emits more contigs: 40% more on the generated cases (single
reads in PCR-jackpot cases, adapter-bearing pieces in adapter-tail cases,
near-copies in close mixtures) and nearly three times as many on the
realistic ones, mostly contaminant and low-depth pieces. A floor of 10% of
the explained pairs per contig cut the realistic count to 134 but lost
more on 8% mixture components than it saved, so it is off. Every extra
contig costs MiCall RAM and time downstream, so step 3 waits until the
contig price is checked against those measured costs.

The losses show a limit of any read likelihood. On minority_30pct seed 4
the candidates hold the true majority strain and two recombinants of the
two strains that switch at complementary places. The two recombinants
explain every read pair as well as the true strains would, because a pair
spans only about 500 bases and sees no phase switch farther apart than
that; the likelihood therefore prefers them over the true majority plus
one recombinant, while the benchmark's exclusive truth score prefers the
true strain. Reads cannot settle phase beyond the fragment length, so the
model needs an explicit rule for it, such as preferring the candidate that
best explains the reads on its own and conditioning later choices on it.

Since the model
picks from the same pool and only matches the stages, better output has to
come from better candidates, which points at the generators of step 4.

## What an extra contig costs downstream (first estimate, December 25, 2026)

Every contig the core emits is work for MiCall downstream, so the price of a
contig has to be checked against what that work costs. The published
benchmark (benchmark-data 0221e4fc) gives, for every sample and each of the
seven assemblers MiCall was run with, the number of contigs handed to MiCall,
their total length, their 31-mer overlap, the whole pipeline's peak memory
(sampled process-tree RSS, assembler included) and its wall time. Comparing
assemblers on the same sample, with a separate offset for each sample and
each assembler, and keeping to runs with 1 to 50 contigs (Ivanka writes 1 to
21):

| Cohort | Extra memory per contig | Extra time per contig |
| --- | --- | --- |
| Synthetic (340 samples, 2,154 runs) | 6 MiB (5 to 7) | 0.3 s (0.2 to 0.4) |
| Physical (48 samples, 136 runs) | 2 MiB (0.2 to 3.4) | 2.9 s (1.6 to 4.4) |

Ranges are 90% bootstrap intervals over samples. The median synthetic run
uses 355 MiB and 75 s, so on that cohort a contig is roughly 1 to 2% of a
run's memory.

This is a first estimate, not a measured price, for four reasons:

- **It moves with the fit.** Over all runs (up to thousands of contigs) and
  with total length in the fit, synthetic memory per contig is 1.2 MiB
  (1.0 to 1.35), five times less.
- **Length is confounded.** That wider fit gives memory falling by about
  14 MiB per extra kb of contig, which says fuller assemblies leave MiCall
  less to remap; the same confounding by how complete an assembly is can
  bias the per-contig figure.
- **The measures include the assembler.** Memory and time cover the whole
  container, so a per-assembler offset absorbs each assembler's average
  cost but not its variation.
- **The physical row is thin.** Few physical samples have assemblers that
  differ in count within 1 to 50 contigs, and rival memory there is
  dominated by SPAdes and ABySS.

Overlap between contigs showed no memory cost beyond the count, and on
synthetic samples about 0.5 s of time per 1% of shared 31-mers. MiCall's
stitchers do whole-overlap alignment, so a single pair of long overlapping
contigs can still spike memory (199 MiB on H140), which an average does not
show.

What it suggests for the price. The memory check in the Beta Release rules
compares Ivanka with the rivals sample by sample, with margins of tens of
MiB (H140 failed by 86 MiB). On the synthetic estimate, a dozen extra
contigs on one sample can decide that check and two or three cannot. The
model's present price (two bits per novel base, the log of the length per
novel stretch, half the log of the sample size) is near zero for a
near-copy, which is the contig that costs downstream work without adding
sequence. So the proposal is a per-contig term that does not shrink with
novelty, sized to stop the long tail (the prototype's 40% more contigs on
generated cases and nearly three times as many on realistic ones). A clean
measurement would run frozen MiCall on one sample with contig sets that
differ only in count, which the benchmark does not do yet.

## When milestone 4 is done

- Every keep, drop, split and stop decision on both paths comes from the
  score above. The constants left are listed in this page with their
  meaning (k-mer size, error and insert-size model, the contig price, the
  caps on pairs, candidates and EM rounds).
- The build passes the Beta Release checks (P0 to P5) on the full
  benchmark, measured like every candidate.
- The output-lock manifests were updated on purpose, with the per-case
  changes reported, and the lock is again complete in the sense of its
  README.

## The start of a read is paid once per pair (December 31, 2026)

The step-2 score paid for where a read starts (minus the log of the
contig's length) once for each mate, while a pair pays its mixture weight
once. Two halves of a genome, each half as long with half the weight, then
earned about ln 2 per pair over the whole genome: on adapter_tails cases
the greedy search kept two or three pieces (with junk at the cut ends) in
place of the emitted, exact genome. The mate lies an insert away from its
partner, so a pair now pays the start once.

Screens with the near-copy pick experiment (pruning at a 10% owned share,
picking between near-copies) on MiCall's exact inputs, best single-contig
31-mer recall over truths of 15% or more:

| set | emitted | model before | model now |
|---|---|---|---|
| 347 original synthetic cases | 0.9973 | 0.9853 (16 cases over the truth count) | 0.9975 (0 over) |
| 117 replacement-input cases | 0.9923 | 0.9930 | 0.9936 (7% fewer bases) |

Worse than emitted by more than 0.005: equal_strains-s014 (a different pair
of two), complex_mixture-s002-bg180 and -s003-bg240 (four-strain mixtures
where the 10% prune drops a real 8% strain).

## The pick prunes contigs that own under 5% of the pairs (December 31, 2026)

With the start paid once per pair, the greedy search still keeps
near-copies that each own a sliver of the reads: 37 of the 347 original
synthetic cases and 14 of the 117 replacement-input cases came out with
more contigs than true strains. After the search, the model's pick now
drops, one at a time, the contig that owns the fewest pairs (posterior over
one half) while it owns less than 5% of the owned pairs. When that contig
and the one that best explains its pairs are near-copies (it explains nine
in ten of the partner's pairs within one nat), the one whose removal costs
less likelihood goes. The set is then scored again.

| set | emitted | no prune | 10% prune | 5% prune |
|---|---|---|---|---|
| 347 original: recall, cases over the truth count | 0.9973, 1 | 0.9976, 37 | 0.9975, 0 | 0.9975, 1 |
| 117 replacement: recall, cases over the truth count | 0.9923, 1 | 0.9946, 14 | 0.9936, 0 | 0.9937, 1 |

The 10% prune dropped the real 8% strain of complex_mixture-s003-bg240.
At 5%, two cases lose more than 0.005 recall against the emitted set:
complex_mixture-s002-bg180 (truths 65/25/8/2%: the kept pair is not the
best pair, and single swaps cannot reach it) and equal_strains-s014, where
the pick takes recombinants of the two strains (every 31-mer real, the
phase switched) scored about 1,900 nats above the emitted pair on 2,000
pairs. That case is the open problem for step 3.

## Why the pick takes recombinants on equal_strains-s014 (December 31, 2026)

On equal_strains-s014 (two strains, 50/50) the pick takes three
phase-switched contigs (every 31-mer real, the phase switched part way)
in place of the emitted pair. Score terms on MiCall's inputs (2,000
pairs, f6a9b22e):

| set | lengths | fitted likelihood | description cost | total |
|---|---|---|---|---|
| emitted pair | 9,520 + 10,074 | -34,225 | 19,914 | -54,169 |
| best recombinant pair | 9,660 + 10,148 | -33,625 | 20,066 | -53,769 |
| the pick (three recombinants) | 9,660 + 10,478 + 10,148 | -31,596 | 20,557 | -52,248 |

The emitted contig of the second strain is short (9,520 of 9,686 bases,
0.944 of its 31-mers: it misses 544 of the strain's 31-mers, most of them
in its first 900 bases, where it follows the other strain in places), so
reads past its ends score as noise. Two
recombinants that both reach full length explain those reads, and a read
pair rarely spans variant sites on both sides of a switch, so the phase
error costs little. The third recombinant costs only 2,099 to describe
given the other two and buys 2,029 more. The model is right about the
pool it is given: no full-length, correctly phased contig of the second
strain is in it. Of the 20 candidates, 17 are recombinants of the two
strains (at most 0.90 of either strain's 31-mers, every 31-mer covered by
two other candidates), so a rule that drops recombinants from the pool
would leave almost nothing to pick from. Step 3 needs either that contig in the pool or phase
evidence that outweighs end coverage before the pick can replace the
emitted set; until then the pick stays report-only.

## A first trial of step 3: Ivanka writes the pick (December 31, 2026)

A local build of f6a9b22e (never pushed) replaced the standard path's
output with the model's pick and ran on the screens used for candidates:
MiCall's own inputs for the 117 replacement cases and the 347 original
synthetic cases, and the 198 captured physical inputs.

| screen | f6a9b22e as built | with the pick | cases worse |
|---|---|---|---|
| 117 replacement cases, mean score | 0.9963 | 0.9978 | 1 |
| 347 original cases, mean score | 0.9985 | 0.9987 | 2 |

On synthetic samples the pick helps: complex_mixture-s007-bg180 goes from
0.977 to 1.000, minority_30pct-s001 from 0.938 to 0.999. The losses are
complex_mixture-s013 (0.999 to 0.970, a strain dropped) and the
recombinants of equal_strains-s014 described above. The thin samples of
the realistic cohort come out as before (68 of 68 kept, 14 of 22
rescued).

The physical samples rule it out as it stands. 59 of the 198 outputs
change, and 36 of those gain contigs: the changed rows go from 81
contigs and 258 kb to 201 contigs and 427 kb, and their run time from
820 to 1,175 CPU seconds. In the worst rows one contig becomes eight
(4.2 kb to 24 kb). The extra contigs are near-copies of the emitted one,
82 to 94% of their 31-mers shared with another contig: the patient's own
virus population. A single contig explains those reads with many
mismatches, so each near-copy pays for itself many times over: on one
row the eight-contig set scores 52,000 nats better on 1,893 pairs. The
search also takes time on these rows (median 1.1 s, slowest 62 s).

So the model needs two things before it can choose on the standard path:

- **Diversity inside a contig.** MiCall reports a consensus with mixed
  positions; it does not want one contig per variant. The model has to
  let one contig carry the variant positions of a swarm, so that only
  strains whose variants are linked over read pairs (the synthetic
  mixtures) earn a second contig.
- **A faster search** on pools of about 20 candidates.
