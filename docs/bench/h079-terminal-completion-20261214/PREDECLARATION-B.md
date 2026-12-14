# H079b PREDECLARATION - late terminal completion (after pair joins)

Sealed 2026-12-14 on marceline-dev before any arm on the panel below.
Owner: agent-VRZ83VXpfMMMNCz8YaWfi8-fury (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

H079 (commit 8c41df1f) applied the conservative read-backed terminal
completion to every entry before `output::augment`, and was NO-GO on its
sealed rule: 23 wins / 0 ties / 1 loss, sum +501.7633. The one loss
(hcv_v3_15pct-s015, -8.5726) falsified the sealed monotonicity premise: the
pair joins are built from the already-completed pieces, so H079 replaces the
base join variants instead of extending them, and one base join that aligned
truth_1 perfectly (550/550) became a one-base-shifted join (549/550). This
is a placement defect, exactly the H075b lesson: an append-only mechanism is
only append-only on the pipeline if it runs last. H079's panel is consumed
and is not reused or retuned. This experiment predeclares the one-placement
correction on a fresh panel.

## Repository and pins

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo`.
- Instructions read at origin/main
  `78cc04b0f8d449cb563f36cf65b961f9b11a2f1b` (AGENTS.md, Intent 021,
  docs/qualifications.md, docs/bench/p1-fast-loop-priority-20261128.md).
- Base source: 78cc04b0. Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`.
- Candidate binary sha256
  `01a00b7d339106ca7999f9aa01d0bd4164a431371d5fa7eef4ff237866d491b5`,
  built with `cargo build --release --locked --features
  terminal-polish-experiment` from the H079b tree (same completion as H079,
  called from `output::augment` after the pair joins instead of from
  `output::finish` before them).
- Metric (unchanged): `raw_multitruth_exclusive_alignment_v1`
  (`benchmarks/raw_multitruth_alignment.py::score_panel`) applied posthoc.

## Mechanism (exactly one placement change from H079)

`output::finish` keeps only `trim_repeat`, exactly as base. After
`output::augment` has appended the oriented pair joins, the conservative
consensus (MIN_FRAGMENTS=2 distinct original fragments, 2:1 majority,
MIN_POLISH_LENGTH 1000, MAX_POLISH=512 per end) is applied to every entry,
completing the suffix then the prefix. An entry whose completion equals
another entry's canonical sequence is left unchanged. Reference-blind: only
entry sequences, read overhangs and other entries; no truth, reference, case
name or score.

Monotonicity now holds at the pipeline level: `augment` only appends joins,
and the completion keeps every pre-existing entry as a substring of its
completed form, so no base entry variant is replaced. Therefore every case
delta must be >= 0; a measured loss invalidates the run as a harness bug.
H079's loss was exactly a violation of this premise, so the prediction is
not vacuous.

## Design evidence (consumed cases only; not part of GO)

H079's sealed 24+4 panel, re-run as a diagnostic with the late binary
01a00b7d (these cases are consumed and are not in the panel below):
24 wins / 0 ties / 0 losses, sum +511.6502, min +0.5183, max +256.7679;
all four controls improved (+6.2247, +10.3745, +1.0375, +5.1873). The same
panel under the early placement was 23/0/1, sum +501.7633, with the
hcv_v3_15pct-s015 loss -8.5726. The late placement removes that loss and
keeps every other win.

## Panel (predeclared, deterministic)

Primary (24): indices `s008, s009, s012, s013` in each of the six two-truth
families `complex_mixture`, `equal_strains`, `minority_30pct`,
`hcv_hiv_15pct`, `hcv_hiv_30pct`, `hcv_v3_15pct`.

Negative controls (4): `clonal-s005`, `adapter_tails-s005`, `ultradeep-s005`,
`strand_bias-s005`. Each has exactly one generating truth; the control
predicate is delta >= 0.

All 28 are official 464-cohort cases. Disclosed prior use: H074R used
s003-s010, H075 s000-s002/s012, H075b s011/s013-s015, H076 s007-s010, and
this experiment's H079 used s010/s011/s014/s015. No H079b candidate was
ever run on these 28 cases and the panel was chosen by seed index, not by
score. H079's panel is disjoint from this one.

## Procedure

Frozen MiCall trim first (`micall.core.trim_fastqs.trim`, `project_code=None`,
`use_gzip=True`, empty censored-cycle list), then each arm: `env -i` with only
PATH and LC_ALL=C, `timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary>
--reads1 R1 --reads2 R2 --output contigs.fasta`, one arm at a time under the
shared worker lock, arm order alternating by case index. Input
FASTQ/truth/manifest sha256 are recorded in `plan-b.json` before the first
arm. Truth is opened only after both arms of a case finish, for posthoc
`score_panel`. Any arm error fails eligibility; results are append-only so an
interrupted run resumes without rerunning finished arms.

## Adopt rule (fixed; GO/NO-GO)

Let `delta = candidate score - base score` per case. **GO** iff all hold:

1. all 28 cases eligible (both arms rc 0, no harness error);
2. every case (primary and control) has `delta >= 0`; a negative delta
   invalidates the monotonicity claim and the run;
3. at least 4 of the 24 primary cases strictly win (`delta > 0`);
4. the sum of the 24 primary deltas is `>= 100`.

Otherwise **NO-GO** and H079b is not adopted. Mechanism, constants, panel,
binaries and rule do not change after this seal; a failed harness invocation
may only be repeated identically. Report exact wins/ties/losses, minimum
delta, sum delta, per-case deltas and the entries whose length changed.
