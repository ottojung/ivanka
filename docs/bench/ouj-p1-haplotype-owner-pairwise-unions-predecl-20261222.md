# OUJ P1 haplotype-owner pairwise-union predeclaration (2026-12-22)

Owner: `agent-exUbDhJAyU5A0ocllIJ8tl-phoenix` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

## Recovery this question starts from

The 2026-12-22 component ablation on branch
`ouj-p1-haplotype-owner-ablation-results-20261222` (`dbf0171d3f6b0a1648181d902cca9fa7201929cc`,
split commit `29c65cb0495840a21dc69221611ee99b684a1ae3`) measured A2
(N only), A3 (P only) and A4 (L only) on the sealed 52-case roster at
source `ef5d5ac7f290eacb3ccac7060f905592eddb8724`, reusing the sealed A0/A1
readback (`/tmp/opencode/OUJ-WeACrv6N-20261222/evidence/readback.json`,
sha256 `16c3414ce3df42f044b57fb6c806a84577dc12ba65a349c5144d34e6018151e2`).
Its predeclaration is
`docs/bench/ouj-p1-haplotype-owner-ablation-predecl-20261222.md` at
`695d62b578baf2ec3c26bde8dd006dc861765da5` (sha256
`ef4c70e22000f975af072d110c4d8bd3827492cbf3d5eb82f93a2ffa9fc974d4`).
No arm reached `Rescue >= 2`, so the predeclared outcome mapping fired rule
3: the next arms are the pairwise unions `N+P`, `N+L`, `P+L`.

This document predeclares exactly those three arms. It reruns nothing from
the sealed A0/A1 experiment and changes no gate, RAM rule, roster,
denominator, default or MiCall byte.

## The question

**H-PAIR: which combination of the three haplotype-owner components owns
the rescues, and which owns the regressions?** The single-component arms
showed that `N` owns the `minority_30pct-s014` rescue together with three
`complex_mixture` case regressions, that `P` and `L` each rescue
`complex_mixture-s000`, and that `equal_strains-s014` is reproduced by no
single component. The pairwise unions test whether those effects are
additive, whether one pair is a safe gain-owner, and whether the `N` harm
survives removing either `P` or `L`.

## Source and split

Source for every arm: the split commit
`29c65cb0495840a21dc69221611ee99b684a1ae3`, whose parent is
`ef5d5ac7f290eacb3ccac7060f905592eddb8724`. Its diff from `ef5d5ac7` is
byte-identical to the sealed `split.patch` (sha256
`b059f94ef4931ea5ff146a9ba5c7ae655dccdfbef36288fe9cbc73feb603f403`).
The split defines:

- `haplotype-owner-novelty` (N) - `run_seed/residual/merge.rs`: a fresh
  residual contig is admitted when it contributes at least 200 canonical
  31-mers absent from **each** existing contig, instead of 200 absent from
  the union.
- `haplotype-owner-pool` (P) - `run/finish/reservoir/extend.rs`: residual-pass
  contigs join the haplotype-pair reservoir after the ranked originals, up
  to 15 entries, deduplicated by the existing reciprocal-95% rule.
- `haplotype-owner-loss-free` (L) - `run/read_backed/ranking/rescue/search.rs`:
  a candidate pair that excludes the established contig is admissible only
  when `fit.lost == 0`, instead of the default allowances (2% of total for a
  novel pair, 5% of the established baseline for a split pair).

`haplotype-owner-experiment` remains their union. Default features are
unchanged and no arm enables a feature by default.

## Arms and roster

- `A0` default: reuse the sealed readback. Do not rerun as an arm.
- `A1` all three: reuse the sealed readback for the fidelity check only.
- `U_NP` (`haplotype-owner-novelty` + `haplotype-owner-pool`)
- `U_NL` (`haplotype-owner-novelty` + `haplotype-owner-loss-free`)
- `U_PL` (`haplotype-owner-pool` + `haplotype-owner-loss-free`)

Each union runs twice per case on the sealed 52-case roster: all 16
`equal_strains`, all 16 `complex_mixture`, all 16 `minority_30pct`, plus
controls `clonal-s001`, `clonal-s006`, `discordant_pairs-s001`,
`discordant_pairs-s006`. Ordinary invocation, empty child environment,
150-nt synthetic paired reads from
`/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`,
native `--output` FASTA, no seeds and no other arguments.

## Split fidelity (checked before the new arms)

Build the default and the full union from the split commit and run both
over the 52 roster cases. The default FASTAs must be byte-identical to the
sealed A0 (`off`) FASTAs and the full-union FASTAs byte-identical to the
sealed A1 (`on`) FASTAs, 52/52 each. A mismatch is VOID for this document
and no arm is interpreted. This proves the pairwise arms isolate the
declared components against the same sealed A0 baseline.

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

1. If one or more pairwise arms are gain-owner and safe, the candidate is
   the one with the largest sum of positive target deltas (ties: larger
   `Rescue_X`). Every pairwise feature set has the same size, so the
   original "then the smaller feature set" tie-break cannot decide a
   remaining tie: report the tie and select no candidate rather than
   invent a post-hoc order. A candidate is for a fresh GO experiment on
   independent cases; this document does not enable it.
2. If every gain-owner is also harm-owner, the bundle is not separable at
   the pairwise level and the next question is a redesign that retains the
   established owner.
3. If no pairwise arm has `Rescue_X >= 2`, the rescues require all three
   components (a three-way interaction); the next question is a documented
   interaction analysis or redesign, not another arm of this family.
4. If no pairwise arm is harm-owner, the regression is an interaction; the
   next question is a mechanism analysis of that interaction.
5. A VOID supports no attribution.

Per-case and per-truth deltas are reported for every arm whether or not
the rule fires, together with which component combination owns each
rescue and each regression.

## Hypothesis and falsifier

H-PAIR is supported if at least one pairwise arm is a safe gain-owner or
if the harm is isolated to a named pairwise combination. It is falsified
if no pairwise arm separates gain from harm (mapping 2 or 3).

## Gates

`cargo fmt --all -- --check`; `cargo test --release --locked` for the
default and for each of the three pairwise unions; the CI clippy deny set
(`-D clippy::correctness -D clippy::suspicious -D clippy::perf
-D clippy::complexity`) for the default and each pairwise union; and
`python3 benchmarks/reference_isolation.py`.

## Expected artifact

A predeclaration commit before any new arm; then a sealed evidence
directory (`REPORT.md`, `predecl.md`, `COMMANDS.txt`, runner and scorer
scripts, per-arm FASTAs and stderr, `readback.json`, determinism receipts,
exact binaries, `SHA256SUMS`) and a results document. No merge, no feature
enablement, no MiCall, no grant and no campaign write.

## Limits

- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The roster is the sealed one, reused for attribution; this is not an
  independent generalization test.
- The feature stays default off in every arm; no arm changes production
  behavior.
