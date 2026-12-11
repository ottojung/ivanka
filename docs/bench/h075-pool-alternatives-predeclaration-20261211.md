# H075 PREDECLARATION - diverse read-supported pool alternatives

Sealed 2026-12-11 before any holdout arm. Owner: agent-78CQuqqMG5dlwgfXLVKWR5-gram
(SubQ Savant 1.4 Free). Native development experiment only: no qualification,
admission, MiCall, cohort, gate, threshold or grant claim. Issue stays OPEN.

## Why this is the next line

H073 pair-join is approved at 4422b2bc but its integrated comparison is blocked
(no grant binds that lane); H074/H074R are NO-GO and independently verified; the
in-cohort fresh multi-truth population was exhausted by the H072-powered panel.
A read-only design survey of the candidate pool on eleven already-consumed
cases found a different, already-measured deficit that no rejected hypothesis
addressed: after ordinary selection, `ranking::recover` only considers the pool
when the output has exactly one entry (`rescue/mod.rs` gate `output.len() != 1`),
so on the ordinary two-entry outputs the pool still holds full-length,
read-supported alternatives that the exclusive evaluator could assign to a
truth. H064/H065 required the appended component to be *contained* in the
primary and half-length; this rule instead ranks by canonical k-mer divergence
and does not require containment.

## Repository, pins and identities

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  /tmp/opencode/gram-13mh/repo. Instructions read at origin/main
  `586fd6882ed4de942008bd6635c39f980b0da76c` (AGENTS.md,
  docs/intents/021-alignment-ram-qualification.md, docs/qualifications.md,
  docs/bench/p1-fast-loop-priority-20261128.md).
- Base source: 586fd688. Base binary sha256
  `a571c548035cccfc60bbf54047a15eec97b2b27d565abb5946732d0f5babda84`
  (`cargo build --release --locked`).
- Candidate: h075-pool-alternatives.patch sha256
  `6200c267ed6ecc7de8fa047e9580844071808e9c5cb5d23898323ea7fe2ff8d6`
  on 586fd688. Candidate binary sha256
  `6f696b9bb3e8c177d904f7ceb4afa1129a6f894452549b03343d6732195bffde`.
- Metric (unchanged): `raw_multitruth_exclusive_alignment_v1`
  (`benchmarks/raw_multitruth_alignment.py::score_panel`) applied posthoc.
  Truth never reaches assembly.

## Mechanism (exactly one; constants frozen)

In `read_backed::write`, after `ranking::recover`, call
`ranking::append_alternatives(&mut selected, &pool_copy, reads, max)`:

- `seqs = selected ++ pool`; build the ordinary k-mer index and
  `scoring::count` statistics over `seqs` (the same read-pair accounting that
  ranks selected contigs).
- A pool entry is eligible only if `len >= 500` and
  `coverage*100 >= (len-K+1)*95` (the same 95% read-coverage admission as
  `recover`), and its canonical 31-mer set is not exactly equal to an
  already-used entry.
- Greedily append at most 3 entries. Each step picks the eligible entry with
  the smallest minimum canonical 31-mer Jaccard similarity to
  `selected ++ already-appended`; require that minimum `< 0.90`; tie-break by
  more supporting original read pairs, then longer, then lower index.
- Respect `--max-contigs`: never exceed `max`. Headers
  `>ivanka_pool_alternative_<n> len=<n>`. Ordinary entries are byte-identical
  to base: the mechanism is append-only, so the exclusive maximum cannot fall.
- No other code change. Reference-blind: the rule sees only selected/pool
  sequences, read statistics and the cap; no truth, reference, case name or
  score.

Distinctness: H063-H065 append a component by containment/half-length;
H066/H067/H072 split; H068 extends terminal consensus; H069 changes floors;
H070/H071 append phase complements from the extension fork; H073 joins the
leading pair; H074 retains pre-repair paths. This rule appends *diverse pool
alternatives* after ordinary multi-entry selection, the pool-side analogue of
the merged phase-variant family.

## Design evidence (consumed cases only; not part of GO)

The exact candidate binary 6f696b9b on eleven consumed cases, frozen trim,
`env -i`, `prlimit AS=4e9 CPU=2400`, alternating arm order, truth posthoc:
6 wins / 5 ties / 0 losses, total +692.0. Wins: equal_strains-s003 +262.504,
minority_30pct-s004 +254.985, hcv_hiv_30pct-s006 +109.685,
complex_mixture-s005 +52.391, complex_mixture-s004 +9.320,
complex_mixture-s003 +3.102. Ties: complex_mixture-s006/s007/s009/s010,
hcv_v3_15pct-s004. No holdout case below was assembled, scored or opened for
truth by H075 before this seal.

## Panel (predeclared, deterministic)

Primary (24) = indices {s000, s001, s002, s012} in each of the six two-truth
families `complex_mixture`, `equal_strains`, `minority_30pct`, `hcv_hiv_15pct`,
`hcv_hiv_30pct`, `hcv_v3_15pct` (every case in these families has >=2
qualifying truths).

Negative controls (4): `clonal-s000`, `adapter_tails-s000`, `ultradeep-s000`,
`strand_bias-s000`. Each is single-truth, so an appended distinct contig cannot
raise the maximum over contigs; every control delta must be exactly 0.

All 28 are official 464-cohort cases. Disclosed prior use: earlier mechanisms
(not H075) have assembled many official cases, including the H072-powered
panel's 71 remaining multi-truth cases; no H075 candidate was ever run on these
28 and the H075 rule was not tuned on them. Design cases above
(complex_mixture-s003/s004/s005/s006/s007/s009/s010, hcv_hiv_30pct-s006,
minority_30pct-s004, equal_strains-s003, hcv_v3_15pct-s004) are disjoint from
this panel.

## Procedure

Frozen MiCall trim first (`micall.core.trim_fastqs.trim`, `project_code=None`,
`use_gzip=True`, empty censored-cycle list), then each arm: `env -i` with only
PATH and LC_ALL=C, `timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary>
--reads1 R1 --reads2 R2 --output contigs.fasta`, arm order alternating by case
index. Input FASTQ/truth/manifest sha256 are recorded in the plan before the
first arm. Truth is opened only after both arms of a case finish, for posthoc
`score_panel`. Any arm error fails eligibility; results append to
`results.jsonl` so an interrupted run resumes without rerunning finished arms.
Fired = candidate FASTA has more entries than base (checked on raw FASTA
header lines).

## Adopt rule (fixed; GO/NO-GO)

Let `delta = candidate score - base score` per case. **GO** iff all hold:

1. all 28 cases eligible (both arms rc 0, no harness error);
2. every primary `delta >= 0`;
3. at least 6 of the 24 primary cases strictly win (`delta > 0`);
4. the sum of the 24 primary deltas is `>= 400`;
5. the maximum primary delta is `>= 100`;
6. every control has `delta == 0` exactly.

Otherwise **NO-GO** and H075 is not adopted. Mechanism, constants, panel,
binaries and rule do not change after this seal; a failed harness invocation may
only be repeated identically. Report exact wins/ties/losses, minimum delta, sum
delta, fired counts and per-case deltas.

## Bounds

Native proxy only. Not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort, gate,
threshold, grant, campaign, lease, STOP or shared checkout is touched. The
downstream MiCall contig-burden effect of up to three extra entries is
unmeasured and is why GO means only "prepare a signed branch for integrated
comparison", never promotion.
