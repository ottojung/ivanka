# OUJ P1 phase-split native A/B predeclaration (2026-12-22)

Owner: `agent-JkcZdTFr726UxXUcS9NgbI-steamer`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Written
against `origin/maxloop/next` `d397869ac929458ecb601fd3565d67c8a0cce6c4`
(the merge of the reviewed phase-split + MAS fix `263a2578` into
`bf1ad4fb`).

Status: **predeclaration, committed before any arm is run.**

## Why this is the next executable experiment

The issue's own sequence is now:

- the s007-s013 source-only predeclaration (`9ef70b18`) ran both declared
  experiments. Experiment 1 (selection/pair-unexplained rescue) and
  Experiment 2 (divergence-relative phase discordance) were both NO-GO
  (`80cfc8dd`). Its predeclared next step was escalation to candidate
  generation.
- the covered-axis localization (`46e81186`, `30758fd6`) then showed the
  equal-strain covered loss is created by the frozen MiCall stitcher's
  one-consensus-per-group rule, not by Ivanka assembly; the raw exclusive
  alignment already recovers both truths at 0.995-1.000.
- the covered-representation predeclaration (`8a293848`, on main) ran its
  required A0 panel (`4N6fxgD7` handoff, 2026-12-21): all five primaries
  `representation-capped`, controls valid, axis decision **CONFIRM-CAP**.
  Its optional A1 arm (`3e163faa`) was not admitted: there is no image,
  portable postbuild receipt or operator grant for it, it is not an
  ancestor of `maxloop/next`, and the predeclaration forbids substituting
  another tip after its commit.

No unrun admissible sealed pre-registered experiment therefore remains.
The next pre-registered item named by the issue is the phase-split A/B
required by `docs/bench/ouj-p1-phase-split-20261209.md`: equal-strain
targets plus clonal/discordant/minority/complex controls, integrated
MiCall measurement. Its integrated sealed form needs a coordinator P1
grant and an admitted image for this source; neither exists. This
document pre-registers the executable native-development half of exactly
that A/B on the merged source before running it. It is a bounded
mechanism hypothesis test, not a qualification claim.

## Question

Does the merged phase-split fix preserve abundant-truth raw reconstruction
on the issue's exact equal-strain/related-mixture panel and improve the
weakest-truth raw alignment of at least one equal-strain primary relative
to its parent `maxloop/next`?

## Arms (exact)

- **P (parent)**: `bf1ad4fbc43a2b0f695a20166fb39e2d3b8f3c69`, release
  binary sha256 `367a1bd56b9b341d262a43114c14cb56f2273348ac43c4929a747b58658ae1ff`.
- **F (fix)**: `d397869ac929458ecb601fd3565d67c8a0cce6c4`, release
  binary sha256 `8b7f848e2a670b7042a17cf31718bdc9a6a855cc204e01ced32edf5de6a76c90`.

Both are `cargo build --release --locked` builds from one isolated worktree,
one target directory and the same toolchain (`rustc 1.93.0`). F is P plus the
merged 36-file `+1370/-53` branch delta (verified equal to
`132d64b3..263a2578`).

## Cases (exact; same 12-case roster as the covered predeclaration)

Roster digest `sha256(json.dumps(roster, sort_keys=True))` =
`28a9079db48c5c9165420faf59b71a0b4a0dddc37cea4cfb4c954ebd0bf90911`.

| case | role |
|---|---|
| equal_strains-s007, -s009, -s011, -s012, -s013 | primaries |
| clonal-s000, clonal-s011 | clonal controls |
| discordant_pairs-s000, discordant_pairs-s011 | phase-negative controls |
| complex_mixture-s000, complex_mixture-s003, minority_30pct-s010 | related mixtures (descriptive + regression guard) |

Inputs: `/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/reads/R1.fastq.gz`
and `R2.fastq.gz` (sha256 recorded per case in `inputs.json`). Hidden truth
is read only after assembly from `hidden-truth/haplotypes.fasta`.

## Execution

Ordinary invocation with an empty child environment, no seeds and no extra
flags:

```sh
env -i /path/to/ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fasta
```

One run per arm and case; determinism reruns (byte identity) for the four
controls and equal_strains-s011 in both arms. No MiCall, no container, no
grant, no admission, no sealed arm, no full 464/198 replay.

## Metrics (exact, post hoc only)

Using the repository evaluator at `maxloop/next` (`raw_multitruth_alignment.py`,
revision `raw_multitruth_exclusive_alignment_v1`, module sha256 pinned in the
evidence `pins.json`):

- `praw(t)`: per-truth normalized exclusive raw alignment fraction.
- `M_raw = min_t praw(t)` (weakest truth), `S_raw = sum_t praw(t)`,
  `B_raw = max_t praw(t)` (abundant truth).
- Abundant-truth preservation: count of truths with `praw(t) >= 0.90`, and
  exact truth haplotypes recovered from `known_truth_eval.py`.
- FASTA sha256 and contig count per arm.
- Covered `L`, `U`, `R`: not measurable natively (no admitted image of this
  source); reported as unavailable, never substituted.

## Validity gates

- Every clonal and phase-negative control has `M_raw >= 0.90` in both arms,
  and no control regresses by more than `0.01` in `M_raw` from P to F.
- No case has more than `P contigs + 2` contigs in F, and clonal controls
  keep one contig in both arms.
- Determinism reruns are byte-identical.
- No truth or reference is given to the assembler.

## Decision rule (fixed now, never relaxed after an outcome)

**GO** iff all of:

1. at least one primary has `M_raw(F) - M_raw(P) >= +0.05` or
   `S_raw(F) - S_raw(P) >= +0.05`;
2. no primary has `M_raw(F) < M_raw(P) - 0.01`;
3. no related mixture has `M_raw(F) < M_raw(P) - 0.01`;
4. all validity gates pass.

Otherwise **NO-GO**.

On GO: implement only the smallest generic Rust-only change that the
measured mechanism supports, with focused tests including a negative
control that fails on P, and request independent review of the exact
commit before any merge.

On NO-GO: publish the exact falsifying rows and commands, make no source
change, and leave the issue open for the sealed measuring campaign.

## Boundaries

No truth/reference in assembly; no frozen MiCall edit; no P0 reopening; no
incomplete-RAM optimization; no full replay; no other P1 front touched; no
re-land of `d397869a`; source integration, if any, targets `maxloop/next`.
