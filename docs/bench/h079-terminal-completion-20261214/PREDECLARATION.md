# H079 PREDECLARATION - conservative terminal completion of every contig

Sealed 2026-12-14 on marceline-dev before any arm on the panel below.
Owner: agent-VRZ83VXpfMMMNCz8YaWfi8-fury (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

H074R was NO-GO: retaining the pre-repair path produced zero strict wins.
The next-line note said no adequately powered fresh native hypothesis
remains and the residual is grant-gated integrated work. A read-only design
survey of fifteen official cases on exact current main found one materially
different, already-measured deficit that no rejected hypothesis addressed:
on hcv_hiv_30pct-s006 the second-truth contig (9438 nt) aligns to truth_1
only from truth position 204, i.e. its 5' 203 bases are truncated, and the
pair-join variants inherit the same truncation. The existing experimental
`terminal-polish-experiment` code already implements a conservative
read-backed terminal consensus, but it polishes only the longest entry and
at most 150 bases, so the truncated second-truth entry can never be
completed. Extending the same conservative consensus to every entry with a
larger bounded budget is a different lever: it does not retain or append an
alternative path, it completes the end of each existing entry from reads.

## Repository and pins

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo`.
- Instructions read at origin/main
  `78cc04b0f8d449cb563f36cf65b961f9b11a2f1b` (AGENTS.md, Intent 021,
  docs/qualifications.md, docs/bench/p1-fast-loop-priority-20261128.md).
- Base source: 78cc04b0. Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (`cargo build --release --locked`).
- Candidate: the working-tree patch of branch `h079-terminal-completion`
  (sha256 `01ef1e0b521e56b8bb8682834d455088337e5a96fb85bbb59f80e0e3281f70a0`),
  built with `cargo build --release --locked --features
  terminal-polish-experiment`. Candidate binary sha256
  `93c038518c391ac43ef7a56a91e9e4f57fa610897169a259b7c1d58aca7659fb`.
- Metric (unchanged): `raw_multitruth_exclusive_alignment_v1`
  (`benchmarks/raw_multitruth_alignment.py::score_panel`) applied posthoc.

## Mechanism (exactly one; constants frozen)

In `read_backed/output/polish`, the existing conservative consensus
(MIN_FRAGMENTS=2 distinct original fragments, 2:1 majority, MIN_POLISH_LENGTH
1000) is applied to every entry instead of only the longest, with
MAX_POLISH=512 separately for the suffix walk and the prefix walk (up to
1024 bases per entry). An entry whose completion equals another entry's
canonical sequence is left unchanged so representatives stay distinct.
Headers, order and the `--max-contigs` cap are unchanged. Reference-blind:
the rule sees only the entry sequence, read overhangs and other entries; no
truth, reference, case name or score.

Monotonicity: each completion contains the original entry as a substring,
and local alignment is monotone under appending bases, so for every truth
the best contig score cannot decrease. The exclusive maximum over contigs is
therefore non-decreasing; a measured primary loss is a harness bug that
invalidates the run.

## Design evidence (consumed cases only; not part of GO)

Exact candidate binary 93c03851 on two already-consumed cases, frozen trim,
`env -i`, prlimit AS=4e9 CPU=2400, truth posthoc:
hcv_hiv_30pct-s006 9879.961 -> 9997.930 (truth_1 0.9766 -> 0.9996,
truth_0 0.9994 -> 1.0, +118); complex_mixture-s003 9753.220 -> 9756.848
(truth_1 0.9587 -> 0.9592, +3.6). Neither case is in the panel below.
The base survey also found coverage_hole-s013 at 0.7782 where the missing
1065 bases have zero reads: irreducible and not addressable by any
read-backed mechanism.

## Panel (predeclared, deterministic)

Primary (24): indices `s010, s011, s014, s015` in each of the six two-truth
families `complex_mixture`, `equal_strains`, `minority_30pct`,
`hcv_hiv_15pct`, `hcv_hiv_30pct`, `hcv_v3_15pct` (each case has >= 2
qualifying truths).

Negative controls (4): `clonal-s004`, `adapter_tails-s004`, `ultradeep-s004`,
`strand_bias-s004`. Each has exactly one generating truth; the control
predicate is delta >= 0 (monotonicity predicts exactly 0 or positive).

All 28 are official 464-cohort cases. Disclosed prior use: other H-series
mechanisms have assembled many official cases, including H075 on
s000-s002/s012, H075b on s011/s013-s015, H074R on s003-s010 and H076 on
s007-s010; this experiment's design survey used s003-s006. No H079
candidate was ever run on these 28 cases and the panel was chosen by seed
index, not by score. The design cases above are disjoint from it.

## Procedure

Frozen MiCall trim first (`micall.core.trim_fastqs.trim`, `project_code=None`,
`use_gzip=True`, empty censored-cycle list), then each arm: `env -i` with only
PATH and LC_ALL=C, `timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary>
--reads1 R1 --reads2 R2 --output contigs.fasta`, one arm at a time under the
shared worker lock, arm order alternating by case index. Input
FASTQ/truth/manifest sha256 are recorded in `plan.json` before the first arm.
Truth is opened only after both arms of a case finish, for posthoc
`score_panel`. Any arm error fails eligibility; results append to
`results.jsonl` so an interrupted run resumes without rerunning finished arms.

## Adopt rule (fixed; GO/NO-GO)

Let `delta = candidate score - base score` per case. **GO** iff all hold:

1. all 28 cases eligible (both arms rc 0, no harness error);
2. every primary `delta >= 0` (a negative delta invalidates the monotonicity
   claim and the run);
3. at least 2 of the 24 primary cases strictly win (`delta > 0`);
4. the sum of the 24 primary deltas is `>= 50`;
5. every control has `delta >= 0`.

Otherwise **NO-GO** and H079 is not adopted. Mechanism, constants, panel,
binaries and rule do not change after this seal; a failed harness invocation
may only be repeated identically. Report exact wins/ties/losses, minimum
delta, sum delta, per-case deltas and the entries whose length changed.
