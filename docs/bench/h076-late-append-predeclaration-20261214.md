# H076 PREDECLARATION - late diverse-alternative append (split-preserving)

Sealed 2026-12-14 on marceline-dev before any arm on the panel below.
Owner: agent-kfDepsOS82NqeXlEaM6a8v-manifests (Muse Ember 1.1 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

H075 (early append, cap 3) was NO-GO: 5 wins / 19 ties / 0 losses, sum
+436.2921, but the rule required >= 6 strict wins. H075b (same mechanism,
cap 6, early placement) was NO-GO on a fresh panel (3 wins / 20 ties /
1 loss, sum -48.5587) and falsified two premises: (1) appending before
`split_collapsed` disables the single-entry split on complex_mixture-s013
(base logs IVANKA_FUSION_SPLIT and emits 9433/9484 nt contigs; early-cap
arms emit the unsplit 18917 nt contig, truth-0 fraction 0.9581 -> 0.7755),
so "append-only cannot lose" was false in the full pipeline; (2) a
single-truth control can move (+4.1186 on adapter_tails-s001), so the
exact-zero control predicate was wrong.

The H075b post-panel diagnostic on consumed cases moved the identical
cap-6 append to after `output::finish` and `output::augment`: on
complex_mixture-s013 the split is preserved and the score becomes
9956.4270 (base 9748.4179, early cap6 9278.4521); adapter_tails-s001
returns exactly to base. That diagnostic selects this hypothesis; its
cases are consumed design evidence, not part of the verdict. This
experiment predeclares the late placement on a fresh panel with the
corrected control predicate (delta >= 0), per the H075b next step. No
panel is retuned: H075 and H075b panels are not reused.

## Repository and pins

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/kfDepsOS82NqeXlEaM6a8v-manifests-13mh-P1-20261214/repo`.
- Instructions read at origin/main
  `ca74e897` (AGENTS.md, docs/intents/021-alignment-ram-qualification.md,
  docs/bench/p1-fast-loop-priority-20261128.md).
- Base source: `ca74e897` (current main). Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (byte-identical to the H075b base binary from pristine main).
- Candidate source: H075 alternatives port (from H075b commit
  `3f5f66a08d8a3ecbcbbf6cf176b54e4e08921762`, mechanism commit
  `258b42ea7bd4440e26dfdadf45fc5a250b2d30ca` lineage) with exactly two
  placement changes: the append call moves from before `split_collapsed`
  to after `output::augment`, and `recover` borrows the pool so the same
  pool feeds both calls (the two pre-existing drops are one tuple drop to
  keep the 50-line source limit). Candidate binary sha256
  `4cd701ade3ef13ffff1c12e8c242bc784a03c7dd2e0ff1429773482dbbc2143f`
  (byte-identical to the H075b late-append diagnostic binary).
- `cargo test --release --locked --all-targets` on the candidate tree:
  228 + 51 + 13 + 6 PASS before any panel arm.

## Mechanism (exactly one placement change from H075b)

After `output::finish` and `output::augment`, `append_alternatives`
builds the ordinary k-mer index and read-pair statistics over
`selected ++ pool`, then greedily appends eligible pool entries.
Eligible means length >= 500, `coverage*100 >= (len-K+1)*95`, canonical
31-mer set not exactly equal to a used entry, and minimum canonical
31-mer Jaccard to the used set below 0.90. Ranking is by that minimum
Jaccard (then read pairs, length, lower index). At most 6 entries;
headers are `>ivanka_pool_alternative_<n> len=<n>`; `--max-contigs` is
respected. Because the append is last and only appends, every base entry
must survive byte-identical as a prefix of the candidate output; the
exclusive maximum therefore cannot decrease on any case. Reference
blindness: the rule sees only selected/pool sequences, read statistics
and the cap; no truth, reference, case name or score.

## Panel (predeclared, deterministic)

Primary (24): indices `s007, s008, s009, s010` in each of the six
two-truth families `complex_mixture`, `equal_strains`, `minority_30pct`,
`hcv_hiv_15pct`, `hcv_hiv_30pct`, `hcv_v3_15pct` (each case has >= 2
generated truths; complex_mixture has 2 qualifying of 4 generated).

Negative controls (4): `clonal-s002`, `discordant_pairs-s002` (the
phase-negative class), `adapter_tails-s002`, `strand_bias-s002`. Each
has exactly one generating truth. Corrected predicate: every control
delta must be >= 0; a negative control delta invalidates the run.

All 28 are official 464-cohort cases under
`/workspace/ivanka-synthetic-abundance15-464-20261117`. The
pool-alternative candidate (early or late placement) has never run on
any panel case: H075 measured early-cap3 on s000/s001/s002/s012
(holdout) plus design cases; H075b measured early cap3/cap6 on
s011/s013/s014/s015; the late diagnostic ran only on the consumed
complex_mixture-s013 and adapter_tails-s001. Other mechanisms in
H063-H074R may have assembled some panel cases; that is disclosed here
and does not affect this candidate's holdout status, because this
mechanism's settings were never chosen or measured on these cases.

Disclosure: before the H075b seal, one base-arm smoke test and one trim
smoke test were run on `complex_mixture-s008` (no candidate binary, no
truth opened or scored). `complex_mixture-s008` is retained here to keep
the uniform index block and the full-weight family where the
early-append defect fired; the candidate has never run there and its
truth has never been opened.

## Procedure

Frozen MiCall trim first (`micall.core.trim_fastqs.trim`,
`project_code=None`, `use_gzip=True`, empty censored-cycle list), then
for each case two arms (`base`, `late`) in alternating order by case
parity: `env -i` with only PATH and LC_ALL=C, `timeout 2400 prlimit
--as=4000000000 --cpu=2400 <binary> --reads1 R1 --reads2 R2 --output
contigs.fasta`. One arm at a time under the shared worker barrier
(`fail_closed_guard.resource_pool.locked(..., shared=True)`; the PX
service holds the same barrier in shared mode, so the legacy exclusive
mode would deadlock against it). Input FASTQ/truth/manifest sha256 are
recorded in `plan.json` before the first arm. Truth is opened only
after all arms of a case are terminal, for posthoc
`raw_multitruth_exclusive_alignment_v1`
(`benchmarks/raw_multitruth_alignment.py::score_panel`). Any arm error
or missing output fails eligibility. Results append to `results.jsonl`
so an interrupted run resumes without rerunning finished arms.

## Adopt rule (fixed; GO/NO-GO)

Let `d = late - base` per case. GO iff all:

1. all 28 cases eligible (both arms rc 0, output present, truth scored);
2. every primary `d >= 0`;
3. at least 6 of the 24 primary cases strictly improve (`d > 0`);
4. the sum of the 24 primary `d` is `>= 400`;
5. the maximum primary `d` is `>= 100`;
6. every control has `d >= 0` (corrected predicate);
7. validity: on every case the base sequence list is a byte-identical
   prefix of the candidate sequence list (the append is last and
   append-only); any violation is NO-GO regardless of scores.

Otherwise NO-GO. Rule, panel, binaries and constants do not change after
this seal; a failed harness invocation may only be repeated identically.
Firing (cases with >= 1 appended alternative) is reported but is not a
gate.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data,
cohort, gate, threshold, grant, campaign, lease, STOP or shared
checkout is modified. The downstream MiCall contig burden of up to six
extra entries is unmeasured; GO would only prepare a signed branch for
an integrated comparison, never promotion.
