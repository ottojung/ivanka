# OUJ P1 haplotype-owner round-budget predeclaration (2026-12-22)

Owner: `agent-45deUnxAETKy0EF5LoT4aS-exile` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Binding documents read at `origin/main` `ba9ddd21`: the 2026-12-01 founder
decision on this issue, `AGENTS.md` and
`docs/intents/021-alignment-ram-qualification.md`. The task text pinned
`cf24baf2`; `origin/main` has moved to `ba9ddd21`, and the experiment still
pins the sealed source `ef5d5ac7`.

## Recovery this question starts from

The 2026-12-22 pairwise-union experiment
(`docs/bench/ouj-p1-haplotype-owner-pairwise-unions-results-20261222.md`,
branch `ouj-p1-haplotype-owner-pairwise-unions-20261222` at `7c39c276`)
found that `N` owns the `minority_30pct-s014` rescue, that
`equal_strains-s014` needs `N` and `P`, and that `N` owns the
`complex_mixture-s003/-s010/-s013` case regressions and the
`minority_30pct-s004/truth_0` per-truth regression. No pair was a safe
gain-owner, so its rule 2 fired and the recorded next question is a
redesign of the `N` novelty admission.

`N` is: a fresh residual contig is admitted when it contributes at least
200 canonical 31-mers absent from **each** existing contig instead of 200
absent from their union. Every `N`-only admission measured in the sealed
evidence is union-redundant (union novelty 0 in almost every row), and a
single round admits 5-16 of them. The residual pass is designed to peel
one more contig per round (`DEFAULT_ROUNDS = 2`, driver loop
`limit in 1..=rounds`).

## Exploratory screen already made (disclosed)

Before this declaration, on the same eight sealed roster cases
(`equal_strains-s014`, `minority_30pct-s014`, `minority_30pct-s004`,
`complex_mixture-s000`, `-s003`, `-s007`, `-s010`, `-s013`), with the same
binary invocation and the pinned scorer, I screened only the round-budget
family: allow 0, 1, 2 or 3 union-redundant admissions per round, and allow
at most one admission per round. The fixed rule below was chosen as the
last variant: **at most one contig per round**, i.e. the round budget the
driver already documents, not a tuned count. Its screen readback against
the sealed A0 was:

| case | A0 M | delta |
| --- | ---: | ---: |
| equal_strains-s014 | 0.8018 | +0.1331 |
| minority_30pct-s014 | 0.8435 | +0.1508 |
| minority_30pct-s004 | 0.9406 | +0.0554 |
| complex_mixture-s000 | 0.8540 | +0.1325 |
| complex_mixture-s003 | 0.9587 | -0.0172 |
| complex_mixture-s007 | 0.9965 | 0.0000 |
| complex_mixture-s010 | 0.8989 | 0.0000 |
| complex_mixture-s013 | 0.9310 | 0.0000 |

These eight cases are part of the sealed roster below, so this document is
not blind to them; the sealed run is still a full-roster test of the fixed
rule. No arm of the declared experiment below had been run when this was
written.

## The question

**H-ROUND: does bounding each residual round to one owner-novel contig
retain the `N` rescues and remove the `N`-owned regressions?**

## Source and mechanism

Source for every arm: the split commit
`29c65cb0495840a21dc69221611ee99b684a1ae3` (parent
`ef5d5ac7f290eacb3ccac7060f905592eddb8724`), whose diff is the sealed
`split.patch` (sha256
`b059f94ef4931ea5ff146a9ba5c7ae655dccdfbef36288fe9cbc73feb603f403`).
The implementation under test is
`559e97530d6c3f09f743d5a7a58c800375ffae52` on branch
`ouj-p1-haplotype-owner-nnovelty-20261222`, an Otto-signed child of the
split commit (`verify-otto-commit` OK).

The exact change is in `run_seed/residual/merge.rs` under
`haplotype-owner-novelty`: the per-owner novelty test is unchanged, but a
fresh contig is considered only while `contigs.len()` still equals the
count at the start of the round. After the round admits one contig, every
later candidate is rejected, whether or not the union would explain it.
Default features keep the union rule byte for byte.

Why it should remove the regressions: the `complex_mixture` losses come
from chains of union-redundant rearrangements that only the per-owner rule
admits; the round budget stops the chain at the assembler's first
candidate, and the disclosed screen shows `s010` and `s013` back at their
A0 value. Why it should retain the rescues: the first candidate is
the one the assembler ranks first, and in the screen it kept all three
sealed severe wins.

## Arms and roster

- `A0` default: the sealed readback
  (`/tmp/opencode/OUJ-WeACrv6N-20261222/evidence/readback.json`, sha256
  `16c3414ce3df42f044b57fb6c806a84577dc12ba65a349c5144d34e6018151e2`),
  reused, not rerun as an arm.
- `R_N`: `haplotype-owner-novelty` with the round budget.
- `R_NP`: `haplotype-owner-novelty` with the round budget +
  `haplotype-owner-pool`.

Each arm runs twice on the sealed 52-case roster: all 16 `equal_strains`,
all 16 `complex_mixture`, all 16 `minority_30pct`, plus controls
`clonal-s001`, `clonal-s006`, `discordant_pairs-s001`,
`discordant_pairs-s006`. Ordinary invocation, empty child environment,
150-nt synthetic paired reads from
`/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/`,
native `--output` FASTA, no seeds and no other arguments.

## Fidelity check before the arms

Build the default from this branch and run it over the 52 roster cases.
Every FASTA must be byte-identical to the sealed A0 FASTA, 52/52. A
mismatch is VOID for this document and no arm is interpreted.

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

Outcome mapping, fixed before any arm:

1. If one or more arms are gain-owner and safe, the candidate is the one
   with the largest sum of positive target deltas (ties: larger
   `Rescue_X`). A remaining tie is reported and selects no candidate. A
   candidate is for a fresh GO experiment on independent cases; this
   document does not enable it.
2. If every gain-owner is also harm-owner, the round budget is not
   separable either and the next question is the residual-admission or
   downstream-selection mechanism, not another count.
3. If no arm has `Rescue_X >= 2`, the rescues do not survive the round
   budget; the next question is which single admission each rescue needs.
4. If no arm is harm-owner, the regression is an interaction with the
   second component; the next question is a mechanism analysis of that
   interaction.
5. A VOID supports no attribution.

Per-case and per-truth deltas are reported for every arm whether or not
the rule fires.

## Hypothesis and falsifier

H-ROUND is supported if an arm is a safe gain-owner or if the harm is
removed while all three severe wins are retained. It is falsified if a
gain-owner stays a harm-owner (mapping 2) or if the rescues disappear
(mapping 3).

## Gates

`cargo fmt --all -- --check`; `cargo test --release --locked` for the
default and for each arm's feature set; the CI clippy deny set
(`-D clippy::correctness -D clippy::suspicious -D clippy::perf
-D clippy::complexity`) for the default and each arm; and
`python3 benchmarks/reference_isolation.py`.

## Expected artifact

This predeclaration committed and pushed before any arm; then a sealed
evidence directory (`REPORT.md`, `predecl.md`, `COMMANDS.txt`, runner and
scorer scripts, per-arm FASTAs and stderr, `readback.json`, determinism
receipts, exact binaries, the disclosed screen, `SHA256SUMS`) and a results
document. No merge, no feature enablement, no MiCall, no grant and no
campaign write.

## Limits

- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- The roster is the sealed one, reused for attribution; this is not an
  independent generalization test.
- The eight screened cases are inside the roster, as disclosed above.
- The feature stays default off in every arm; no arm changes production
  behavior.
