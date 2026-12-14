# H080 PREDECLARATION - cross-family generalization of late terminal completion on current main

Sealed 2026-12-14 on marceline-dev before any arm with the H080 binaries.
Owner: agent-PHLjtUBpxEBm6iOJmHVw3J-shrine (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
This experiment does not repeat H074R and does not retune any consumed panel.

## Why this is the next line

H079b (late terminal completion after the pair joins) was a native GO on a
sealed 24+4 panel at source 78cc04b0: 24 wins, 0 ties, 0 losses, sum
+416.8499. It has not been measured against the current champion, and its
panel covered only six two-truth families plus four single-truth controls.
The predecessor H073 pair-join is already on main, and main has advanced to
7b980678. The H079b patch still applies cleanly to that tree. The next
bounded question is therefore whether the mechanism still helps, and never
hurts, against the current champion across every synthetic family.

## Repository and pins

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/PHLjtUBpxEBm6iOJmHVw3J-shrine-13mh-H080-20261214/repo`.
- Instructions read at origin/main
  `7b9806781d62fe6544275aaed1a7600f8b289e50` (AGENTS.md, Intent 021,
  docs/qualifications.md, docs/bench/p1-fast-loop-priority-20261128.md).
- Base source 7b980678, default release build, binary sha256 recorded in
  plan.json.
- Candidate local signed commit `cac9360a` on branch
  `agent/h080-terminal-completion-current-main-20261214`: exactly the H079b
  patch (late placement after `output::augment`; same conservative consensus
  constants) applied to 7b980678, built with
  `cargo build --release --locked --features terminal-polish-experiment`.
  Binary sha256 recorded in plan.json.
- Metric (unchanged): `raw_multitruth_exclusive_alignment_v1`, applied
  posthoc. Truth never reaches assembly.
- Input trimming (frozen MiCall, read-only): `micall.core.trim_fastqs.trim`,
  `project_code=None`, `use_gzip=True`, empty censored-cycle list.

## Mechanism

Identical to H079b: after `output::augment` appends the oriented pair joins,
the existing conservative read-backed terminal consensus (at least two
distinct original fragments, 2:1 majority, entry length >= 1000 nt, at most
512 nt per end) completes every entry. An entry whose completion equals
another entry's canonical sequence is left unchanged. Reference-blind: only
entry sequences, read overhangs and other entries; no truth, reference, case
name or score.

Monotonicity holds at the pipeline level because the completion runs last and
keeps every pre-existing entry as a substring of its completed form. A
measured loss therefore invalidates the run as a harness or pin defect.

## Panel (deterministic; sealed before any current-binary arm)

Every one of the 29 synthetic families at seeds `s000` and `s001`, except
`coverage_hole-s001` (one predecessor-binary base arm was run there earlier
only to time the harness), plus the eight multi-truth families at `s002`:
65 cases.

- Primaries (24): `complex_mixture`, `equal_strains`, `minority_30pct`,
  `minority_5pct`, `hcv_hiv_15pct`, `hcv_hiv_30pct`, `hcv_v3_15pct`,
  `hcv_v3_30pct` at s000, s001 and s002.
- Controls (41): the 21 single-truth families at s000/s001 (coverage_hole
  has only s000).

Disclosed prior use: earlier H-series experiments used s000-s015 of these
families (H074R s003-s010, H075 s000-s002/s012, H075b s011/s013-s015, H076
s007-s010, H079 s010/s011/s014/s015, H079b s008/s009/s012/s013). Predecessor
bundles for some of those runs no longer exist, so that list may be
incomplete. No H080 candidate ran on any of these 65 cases before this seal,
and the panel was chosen by seed index, not by score.

## Procedure

Frozen MiCall trim once per case, then two arms per case under `env -i`
(PATH, LC_ALL=C only), `timeout 2400`, `prlimit --as=4000000000 --cpu=2400`,
one arm at a time under the shared worker lock, arm order alternating by case
ordinal. Input/truth/manifest hashes are checked against plan.json before
each arm. Truth is opened only after both arms of a case are terminal.
Results are append-only, so an interrupted run resumes without rerunning a
finished arm.

## Adopt rule (fixed; GO/NO-GO)

Let `delta = candidate score - base score` per case. **GO** iff all hold:

1. all 65 case pairs are eligible (both arms rc 0, binaries and inputs match
   the plan, no harness error);
2. every case (primary and control) has `delta >= 0`;
3. at least 16 of the 24 primary cases strictly win (`delta > 0`);
4. the sum of the 24 primary deltas is `>= 100`.

Otherwise **NO-GO**. The mechanism, constants, panel, binaries and rule do
not change after this seal. Report exact wins/ties/losses, per-family totals,
minimum delta, sum delta and the number of cases whose FASTA changed.

## Artifact

`/workspace/PHLjtUBpxEBm6iOJmHVw3J-shrine-13mh-H080-20261214` with this
predeclaration, plan.json, both pinned binaries, per-case logs/FASTAs/JSON,
REPORT.md and SHA256SUMS.
