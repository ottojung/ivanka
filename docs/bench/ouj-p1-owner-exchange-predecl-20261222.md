# OUJ P1 owner-exchange replacement predeclaration (2026-12-22)

Owner: `agent-0x3JkxKx1F851H6eHx5Naw-grafting` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Binding documents read at `origin/main` `07734d29`: the 2026-12-01 founder
decision on this issue, `AGENTS.md` and
`docs/intents/021-alignment-ram-qualification.md`. Source base for this
experiment: the sealed `R_NL` head `340cc4472fb25f32e1fa894e118824a5d6d7946d`
(branch `ouj-p1-haplotype-owner-rnl-20261222`). The intervening
`ouj-p1-attribution-20261222` branch (`33ea68b8`) is diagnostic-only, its
trace code changes no FASTA, and none of it is merged here; only its
published attribution table is reused as recovery.

## Recovery this question starts from

The sealed haplotype-owner chain on this issue:

- generalization (52 sealed cases): the three-part bundle was **NO-GO**;
- ablation: `N` alone is a harm-owner, `P` alone and `L` alone are neutral;
- pairwise unions: no pair is a safe gain-owner; `P+L` is safe but reaches
  only one rescue;
- round budget (`R_N`, `R_NP`): both are mixed, with a surviving
  `complex_mixture-s003/truth_0` loss;
- `R_NL` on the fresh `s016..s031` block: **harm-owner**, `Rescue = 1/3`;
- attribution (`ouj-p1-attribution-results-20261222.md`): **no single
  mechanism**. `N` (per-owner residual novelty, with the one-contig round
  cap) is primary for all six large wins (+0.0365..+0.1363) and for the
  `minority_30pct-s020`/`-s027` per-truth losses. `L` directly changed the
  output in exactly two cases: `complex_mixture-s019` (identical rescue
  pool; `(2,9)` vetoed; `truth_1 -0.0308`) and `complex_mixture-s031`
  (`(3,7)` vetoed and `(0,7)` emitted; `truth_0 +0.0104`, case-neutral).
  `complex_mixture-s018` and `minority_30pct-s027` are `N`+`L`
  interactions. The round cap acted only in `complex_mixture-s018/-s019/
  -s031` round 1.

Reading: `L` prices *reads*, not *owners*. In the two direct-`L` cases the
sealed trace recorded, for the pair `L` vetoed, `smaller=1865` against
`lost=87` (`s019`) and `smaller=2179` against `lost=194` (`s031`): the
weaker incoming path alone explained 21x and 11x the discarded support. A
guard that refuses every read loss cannot tell an exchange from a discard.
The `N`+`L` interactions show the same mismatch from the other side: `N`
changes the pool, so a fixed read-loss rule is applied to a different pair
than the one it was priced for.

Concurrent and distinct: `exp/88ldVfm-owner-reservoir-20261222` tests union
novelty for an output append in the reservoir. This document changes the
rescue *replacement* decision and uses per-owner compensation, not union
novelty for an append.

## The question

**H-OX: on a fresh seed block, does re-expressing the replacement guard in
owner sequence content - retire the established contig only when each
incoming contig contributes at least as much novel canonical 31-mer
content as the pair drops from the established owner - retain `N`'s
rescues and remove the `N`/`L` per-truth losses?**

## Mechanism and exact code change (default off)

New Cargo feature `haplotype-owner-exchange = []`, not in `default` and not
part of the `haplotype-owner-experiment` bundle (that bundle keeps its
sealed meaning).

New module `src/assembler/run/read_backed/ranking/rescue/owner/`:

- `Owners::new(seqs)` collects the canonical 31-mer set of every rescue-pool
  sequence with the existing `rolling_canonical_kmers` (`K = 31`).
- `Owners::exchange(a, b)` for `a != 0` computes
  `lost = |K0 \ (Ka u Kb)|`,
  `gain_a = |Ka \ K0|`, `gain_b = |Kb \ K0|`,
  and returns `min(gain_a, gain_b) >= lost`.

Integration in `rescue/search.rs`: when the feature is enabled, a
replacement pair (`a != 0`) that is not a mosaic split and fails `exchange`
is skipped. Augmentation (`a == 0`) is unchanged because the established
contig is kept, so there is no owner to retire. The default 2%/5% read-loss
allowance is unchanged. When both `haplotype-owner-exchange` and
`haplotype-owner-loss-free` are enabled, exchange replaces `L`'s zero-loss
veto: it is the same guard in an owner-aware currency. Without the feature
the code is the sealed behavior byte for byte.

Why per-owner: the comparison is the minimum over the two incoming contigs,
not their pooled gain. A pair in which one contig is a near-copy of the
retired owner and the other carries all the novelty is not an exchange of
one owner for two. The minimum requires each incoming contig to pay for the
retired content on its own.

Mosaic splits are exempt: a split reconstructs the incumbent from two
pieces and is already bounded by its own 5% read-loss, length and overlap
guards. Exchange prices haplotype replacement, which a split is not.

## Arm and decision rule (predeclared; NOT run in this increment)

No P1 slot or operator grant exists for a new arm, so this predeclaration is
not followed by an arm run. If one is licensed later:

- Fresh block `s032..s047`, the next stride-16 development block.
  `benchmarks/expanded/fresh_seed_experiment.py` automates only the first
  step (`s000..s015 -> s016..s031`), so this block is generated by the same
  `benchmarks.expanded.synthetic.generate_case(family, seed, 10000)` call
  with explicit seeds, truth-validated by `hxb2_truth.validate`; it is not
  the `s900..` validation holdout.
- Targets: all 16 seeds of `equal_strains`, `complex_mixture` and
  `minority_30pct` (48). Controls: `clonal-s032`, `clonal-s037`,
  `discordant_pairs-s032`, `discordant_pairs-s037` (4). Total 52.
- `A0` default and `R_NX` = `haplotype-owner-novelty,haplotype-owner-exchange`,
  twice each: 208 native runs, empty child environment, ordinary
  invocation, native `--output` FASTA.
- Scorer: the repository `benchmarks.expanded.score.score_sequences` at the
  source, `score_model_revision = 2`, `MIN_ABUNDANCE = 0.15`,
  `M = min_t fraction`.

VOID if any run exits nonzero or lacks output, any repetition pair is not
byte-identical, any control has `M_0 < 0.90`, any qualifying truth is
missing, or any manifest's `score_model_revision` is not 2.

- **Safety_X**: every case `delta_X >= -0.01`; every qualifying truth
  `fraction_X >= fraction_0 - 0.02`.
- **Severe set**: the three target cases with the smallest `A0 M`, fixed by
  `A0` alone before `R_NX` is scored.
- **Rescue_X**: number of the severe set with `delta_X >= +0.05`.
- Classification: gain-owner iff `Rescue >= 2`; harm-owner iff Safety fails;
  mixed iff both; otherwise neutral.

Outcome mapping, fixed before any `R_NX` run:

1. safe gain-owner: candidate for a fresh independent GO experiment; not an
   enablement.
2. gain-owner and harm-owner: exchange is not separable either; the next
   question is owner-aware residual admission or downstream selection, not
   another replacement count.
3. `Rescue < 2`: `N`'s rescues do not survive the exchange; the next
   question is which owner each rescue needs.
4. neither: neutral; `P+L` remains the safe fallback.
5. VOID supports no attribution.

Per-case and per-truth deltas are reported for `R_NX` whether or not the
rule fires. The sealed `R_NL` `s016..s031` table is a descriptive comparison
only; it is not a decision input and the arm is not retuned on it.

## Offline sealed check (this increment, no arm)

The exchange predicate needs the rescue pool sequences, and the sealed
`R_NL` evidence does not contain them. Some pool entries can still be
recovered from sealed final FASTAs by exact identity: a FASTA contig is
identified with a trace pool entry only when its length and the trace's
FNV-1a digest of the sequence both match exactly. For every case traced in
the attribution, and every replacement pair (`a != 0`) logged in the `A0`
trace, exchange is evaluated only when the sequences for indices `0`, `a`
and `b` are all recovered. Per case, report the number of evaluable pairs,
the number where exchange differs from `L`'s veto, and `lost`, `gain_a`,
`gain_b` for the `A0`-emitted pair. A case where any of the three sequences
is not recovered is reported as not evaluable, never guessed.

The check is descriptive and cannot change the mechanism or the arm rule.
Motivating-claim falsifier, fixed now: if the `A0`-emitted pair in
`complex_mixture-s019` is evaluable and exchange vetoes it, the claim that
owner exchange removes `L`'s measured harm in that case is falsified and is
reported as such. If it is not evaluable, that is stated.

## Hypothesis and falsifier

H-OX is supported on the future arm if `R_NX` is a safe gain-owner, or if it
removes the harm while retaining at least two severe rescues. It is
falsified if a gain-owner stays a harm-owner (mapping 2) or the rescues
disappear (mapping 3). A VOID supports neither outcome.

## Gates for this increment

`cargo fmt --all -- --check`; `cargo test --release --locked` for the
default and for `haplotype-owner-exchange`; the CI clippy deny set
(`-D clippy::correctness -D clippy::suspicious -D clippy::perf
-D clippy::complexity`) for both; and `python3 benchmarks/reference_isolation.py`.

## Expected artifact

This predeclaration committed and pushed (Otto-signed, agent co-author
trailer) before the implementation is measured; then the default-off
implementation with focused tests, a status document with the exact gate
counts and the offline check, and a pushed non-force branch. No merge, no
feature enablement, no MiCall, no grant and no campaign write.

## Limits

- No arm is licensed or run in this increment, so there is no GO/NO-GO on
  the mechanism and no generalization claim.
- The offline check covers only pool entries that survive into a sealed
  FASTA; FNV identity is exact for the recorded bytes but not a
  cryptographic proof, and unrecovered cases are not evaluated.
- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The feature stays default off; no arm changes production behavior.
