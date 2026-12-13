# H075b PREDECLARATION - is the diverse-alternative cap binding?

Sealed 2026-12-13 on marceline-dev before any arm on the panel below.
Owner: agent-ltbXbz9e1m8syaX3l4MeiD-jack (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

H075 (agent-78CQuqqMG5dlwgfXLVKWR5-gram, branch
`agent/h075-pool-alternatives-20261211`, commit 0c73175) appended at most
three diverse, read-supported pool alternatives after ordinary selection.
Its sealed 28-case holdout produced 5 wins / 19 ties / 0 losses on the 24
primaries, sum +436.2921, max +261.8802, 13/24 fired. The predeclared adopt
rule required at least six strict wins, so H075 was NO-GO. The mechanism is
append-only, so it cannot lose native score; the open question is whether the
three-entry cap, rather than the pool itself, was binding.

This experiment changes exactly one constant: `MAX_ALTERNATIVES` 3 -> 6.
It runs the cap-3 mechanism as a third arm on the same fresh panel, so the
comparison is cap6-vs-base, cap6-vs-cap3 and cap3-vs-base on identical inputs.
It is not a retune of H075's panel: every case here is disjoint from H075's
design and holdout cases.

## Repository and pins

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/ltbXbz9e1m8syaX3l4MeiD-jack-13mh-H075-20261213/repo`.
- Instructions read at origin/main
  `ffdbf7b50c7a1f4dd1349686483bb98d66020392` (AGENTS.md,
  docs/intents/021-alignment-ram-qualification.md, docs/qualifications.md,
  docs/bench/p1-fast-loop-priority-20261128.md).
- Base source: `ffdbf7b5` (current main). Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`.
- H075 mechanism source: commit `258b42ea7bd4440e26dfdadf45fc5a250b2d30ca`,
  ported onto `ffdbf7b5` with the documented ownership changes only
  (`recover` borrows the pool so the same pool feeds both appends; the two
  pre-existing drops are one tuple drop to keep the 50-line file limit).
- Cap-3 control binary sha256
  `1e70e9770965b6b59bcfca0c579396b16a7dfb6ea3edb802cc07bce9f32d7a6c`.
- Cap-6 candidate binary sha256
  `fb5f76099456a3ea52a4147b1d08cf3543b2cc0a682b6c8eeaad4b4c46e38c28`.

## Mechanism (one constant changed)

Identical to H075: after `ranking::recover`, `append_alternatives` builds the
ordinary k-mer index and read-pair statistics over `selected ++ pool`, then
greedily appends eligible pool entries. Eligible means length >= 500,
`coverage*100 >= (len-K+1)*95`, canonical 31-mer set not exactly equal to a
used entry, and minimum canonical 31-mer Jaccard to the used set below 0.90.
Ranking is by that minimum Jaccard (then read pairs, length, lower index).
Headers are `>ivanka_pool_alternative_<n> len=<n>`; `--max-contigs` is
respected. The only change is `MAX_ALTERNATIVES = 6` instead of 3, so the
cap-6 output is the cap-3 output plus up to three more entries chosen by the
same rule. Append-only: the exclusive maximum cannot decrease.

Reference blindness: the rule sees only selected/pool sequences, read
statistics and the cap; no truth, reference, case name or score.

## Panel (predeclared, deterministic)

Primary (24): indices `s011, s013, s014, s015` in each of the six two-truth
families `complex_mixture`, `equal_strains`, `minority_30pct`,
`hcv_hiv_15pct`, `hcv_hiv_30pct`, `hcv_v3_15pct` (all 24 have >= 2 truths at
>= 15%: complex_mixture has 2 qualifying of 4 generated; the rest 2 of 2).

Negative controls (4): `clonal-s001`, `adapter_tails-s001`, `ultradeep-s001`,
`strand_bias-s001`. Each has exactly one generating truth, so an appended
distinct contig cannot raise the exclusive maximum; every control delta must
be exactly 0.

All 28 are official 464-cohort cases under
`/workspace/ivanka-synthetic-abundance15-464-20261117`. H075 used
`s000/s001/s002/s012` (holdout) and a set of design cases at s003-s010; none
of those is in this panel.

Disclosure: before this seal, one base-arm smoke test and one trim smoke test
were run on `complex_mixture-s008`. No candidate binary was run and no truth
was opened or scored. `complex_mixture-s008` is therefore excluded from this
panel (s011/s013/s014/s015 are used instead).

## Procedure

Frozen MiCall trim first (`micall.core.trim_fastqs.trim`, `project_code=None`,
`use_gzip=True`, empty censored-cycle list), then for each case three arms in
rotating order (`base`, `cap3`, `cap6`): `env -i` with only PATH and LC_ALL=C,
`timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary> --reads1 R1
--reads2 R2 --output contigs.fasta`. One arm at a time while holding the
shared worker lock. Input FASTQ/truth/manifest sha256 are recorded in
`plan.json` before the first arm. Truth is opened only after all three arms of
a case are terminal, for posthoc
`raw_multitruth_exclusive_alignment_v1`
(`benchmarks/raw_multitruth_alignment.py::score_panel`). Any arm error or
missing output fails eligibility. Results append to `results.jsonl` so an
interrupted run resumes without rerunning finished arms.

## Adopt rule (fixed; GO/NO-GO)

Let `d6 = cap6 - base` and `e6 = cap6 - cap3` per primary case. GO iff all:

1. all 28 cases eligible (three arms rc 0, output present, truth scored);
2. every primary `d6 >= 0`;
3. at least 6 of the 24 primary cases strictly improve (`d6 > 0`);
4. the sum of the 24 primary `d6` is `>= 400`;
5. the maximum primary `d6` is `>= 100`;
6. every control has `d6 == 0` exactly;
7. every primary `e6 >= 0` and at least 3 primary cases have `e6 > 0`.

Otherwise NO-GO. Rule, panel, binaries and constants do not change after this
seal; a failed harness invocation may only be repeated identically.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort,
gate, threshold, grant, campaign, lease, STOP or shared checkout is modified.
The downstream MiCall contig burden of up to six extra entries is unmeasured;
GO would only prepare a signed branch for an integrated comparison, never
promotion.
