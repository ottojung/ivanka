# OUJ P1 haplotype-owner component ablation predeclaration (2026-12-22)

Owner: `agent-VL3N188r8pwDotF8jkw1FD-marine` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

## Recovery this question starts from

The 2026-12-22 broad-panel experiment on branch
`ouj-p1-haplotype-owner-generalization-20261222` (`f90b83bcb17088ccffbb00d4ee2cf9eb2871fff3`,
predeclaration `c81dc9dacb85fd303b95bf8f25a9894486d88174`) returned
**NO-GO** under its sealed rule for the default-off bundle
`haplotype-owner-experiment`. On the same source `ef5d5ac7f290eacb3ccac7060f905592eddb8724`
and 52-case roster it measured three large severe-case wins
(`equal_strains-s014` +0.1331, `complex_mixture-s000` +0.1325,
`minority_30pct-s014` +0.1508) together with four case regressions below
-0.01 and four per-truth regressions below -0.02, all in
`complex_mixture`. The result is sealed in
`/tmp/opencode/OUJ-WeACrv6N-20261222/evidence/` (SHA256SUMS 437/437 OK)
and in `docs/bench/ouj-p1-haplotype-owner-generalization-results-20261222.md`
at `f90b83bc`. This document does not rerun that experiment.

## Distinct question

The NO-GO is a statement about a **three-part bundle**, so it does not say
which part rescues and which part regresses. The next distinct mechanism
question is:

**H-SPLIT: is the bundle separable - does one single component reproduce at
least two of the three severe-case rescues without any safety regression,
and is at least one component responsible for the safety regressions?**

This is causal attribution, not a repetition: the three new arms below have
never been run, and the sealed A0/A1 arms are reused, not rerun.

## The bundle, exactly

`haplotype-owner-experiment` (`Cargo.toml`) currently enables three
independent changes:

- **N (single-owner residual novelty)** -
  `run_seed/residual/merge.rs`: a fresh residual contig is admitted when it
  contributes at least 200 canonical 31-mers absent from **each** existing
  contig, instead of 200 absent from the union.
- **P (residual pair pool)** - `run/finish/reservoir/extend.rs`: residual-pass
  contigs join the haplotype-pair reservoir after the ranked originals, up
  to 15 entries, deduplicated by the existing reciprocal-95% rule.
- **L (loss-free replacement)** - `run/read_backed/ranking/rescue/search.rs`:
  a candidate pair that excludes the established contig is admissible only
  when `fit.lost == 0`, instead of the default allowances (2% of total for a
  novel pair, 5% of the established baseline for a split pair).

## Source change for the experiment

Replace the umbrella with three sub-features and keep it as their union:

    haplotype-owner-novelty = []
    haplotype-owner-pool = []
    haplotype-owner-loss-free = []
    haplotype-owner-experiment = [
        "haplotype-owner-novelty",
        "haplotype-owner-pool",
        "haplotype-owner-loss-free",
    ]

The production `cfg(feature = "haplotype-owner-experiment")` sites in those
three files become the matching sub-feature, and the feature-only tests
move to the same gates.
Default features are unchanged. No threshold, gate, RAM rule, roster,
denominator or MiCall byte changes.

## Arms and roster

Source for every arm: `ef5d5ac7f290eacb3ccac7060f905592eddb8724` (the sealed
source, so the reused A0/A1 values are directly comparable).

- `A0` default and `A1` all three: reuse the sealed readback
  (`readback.json` at the evidence root above). Do not rerun.
- `A2` N only, `A3` P only, `A4` L only: run twice per case.

Roster: the sealed 52 cases - all 16 `equal_strains`, all 16
`complex_mixture`, all 16 `minority_30pct`, plus controls
`clonal-s001`, `clonal-s006`, `discordant_pairs-s001`,
`discordant_pairs-s006`. Ordinary invocation, empty child environment,
150-nt synthetic paired reads from
`/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`,
native `--output` FASTA, no seeds and no other arguments.

## Scorer

The repository scorer at `ef5d5ac7`
(`benchmarks.expanded.score.score_sequences`, sha256
`95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`;
`score_model_revision = 2`; `MIN_ABUNDANCE = 0.15`; local +1/-1/-2/-1;
`M = min_t fraction`). Truth is opened only by the scorer after every
assembler run has exited. The raw
`raw_multitruth_exclusive_alignment_v1` readback
(`benchmarks/raw_multitruth_alignment.py`, sha256
`59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`)
is reported descriptively.

## Decision rule (fixed now)

For arm `X` and case `c`, `M_X(c) = min_t fraction_X(c,t)` over qualifying
truths, `delta_X(c) = M_X(c) - M_0(c)`.

VOID if any new run exits nonzero or lacks output, any repetition pair is
not byte-identical, any control has `M_0 < 0.90`, any qualifying truth is
missing, or any manifest's `score_model_revision` is not 2.

- **Safety_X**: for every case, `delta_X(c) >= -0.01`, and for every
  qualifying truth, `fraction_X(c,t) >= fraction_0(c,t) - 0.02`.
- **Rescue_X**: number of the three sealed severe wins
  (`equal_strains-s014`, `complex_mixture-s000`, `minority_30pct-s014`)
  with `delta_X >= +0.05`.
- Each arm is classified: **gain-owner** iff `Rescue_X >= 2`;
  **harm-owner** iff `Safety_X` fails; **mixed** iff both; otherwise
  **neutral**.

Outcome mapping, fixed before any new arm:

1. If one or more arms are gain-owner and safe, the candidate is the one
   with the largest sum of positive target deltas (ties: larger `Rescue_X`,
   then the smaller feature set). It is the candidate for a fresh GO
   experiment on independent cases; this document does not enable it.
2. If every gain-owner is also harm-owner, the bundle is not separable and
   the next question is a redesign that retains the established owner.
3. If no arm has `Rescue_X >= 2`, the rescues require a combination; the
   next arms are the pairwise unions `N+P`, `N+L`, `P+L`.
4. If no arm is harm-owner, the regression is an interaction; the next
   question is pairwise as in (3).
5. A VOID supports no attribution.

Per-case and per-truth deltas are reported for every arm whether or not the
rule fires.

## Hypothesis and falsifier

H-SPLIT is supported if at least one single component is a safe gain-owner
or if the harm is isolated to a named component. It is falsified if no
single component separates gain from harm (cases 2 or 3 above).

## Expected artifact

A predeclaration commit before any A2-A4 arm; then a sealed evidence
directory (`REPORT.md`, `predecl.md`, `COMMANDS.txt`, `score.py`,
per-arm FASTAs and stderr, `readback.json`, determinism receipts, exact
binaries, `SHA256SUMS`) and a results document. No merge, no feature
enablement, no MiCall, no grant and no campaign write.

## Limits

- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The roster is the sealed one, reused for attribution; this is not an
  independent generalization test.
- The feature stays default off in every arm; no arm changes production
  behavior.
