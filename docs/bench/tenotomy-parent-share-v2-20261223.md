# PREDECLARATION v2 - P0 tenotomy parent-share rule PAS15-RU-v2

Agent: MEI4eQoy90wpnHvIrmRtds-recall (SubQ Savant 1.4 Free).
Host: marceline-dev (verified with `hostname`).
Issue: z5tjbffeyp6FubTiex3YZO-tenotomy.
Date: 2026-12-23 (UTC).
Repository of record: https://github.com/ottojung/ivanka.git.
Base: `9a9e9f271d7ce3905645d8e45200c3ea4b642db5`
(`p0/parent-share-audit-weMXvE7i-20261222`, parent `d001a5b7`; not an
ancestor of `origin/main` `07734d29`).
Branch of this record: `p0/parent-share-v2-MEI4eQoy-20261223`.
Artifact root: `/workspace/MEI4eQoy-tenotomy-continue-20261222/`.

Committed BEFORE any new structural value of the v2 near band was computed.
Only prior evidence was read first: the complete board issue (pages 1-2), the
recovered v1 packet, the independent audit
`/workspace/PbklQskh-tenotomy-audit-20261222/`, AGENTS.md, Intent 021 and the
current source. Any later change of a definition, sample, statistic or gate is
post-hoc and cannot support a GO.

## 0. Status of v1 and why this document exists

The v1 predeclaration (`PREDECLARATION.md`, sha256
`1e18c1e9f35f7f608c62c3a7f0a6b2f980675dfe1503bef0d8e5d8ea6d8aa371`)
defined PAS15-RU. The independent audit found that branch `9a9e9f27` does not
implement its text in three places (near statistic, parent support P, and an
inherited pair-shadow condition). V1 remains on record exactly as written: it
was never implemented and was never measured on real data. This document does
not reinterpret v1.

This is option B of the delegated task: a NEW binding predeclaration of the
exact revised rule, written before measuring, because literal correction of
all three v1 clauses would be scientifically unjustified (section 2). The
revised rule is named PAS15-RU-v2 and is a distinct rule from v1.

## 1. The exact rule PAS15-RU-v2

PAS15-RU-v2 is the parent-relative suppression rule already implemented behind
the opt-in feature `parent-share-experiment`, stated exactly. All quantities
refer to the Rust code at `9a9e9f27` + the test-only commit that follows this
document on this branch.

For a candidate `(seq, support)` at ranked index `i` with `protected` seeds:

- Seeds (`i < protected`) and the existing Hamming-1 audit guard are unchanged.
  A seed is never a suppression target; `support == 0` still drops a non-seed.
- Let `R` be the retained contigs so far and `R_s` their supports, in ranking
  order (`ranked_candidates`: seeds first, then span favorites, then support
  density descending).
- `valid` = number of 31-mers streamed by `rolling_canonical_kmers(seq)`.
- `per_j` = number of those windows whose canonical value occurs in the k-mer
  set of `R[j]`.
- `m` = `max_j per_j` (0 if `R` is empty).
- `near` := `valid > 0 && m*20 >= valid*17` (the per-contig maximum; the
  repeat-switched union of `redundancy::overlap` is deliberately NOT used).
- `P` := `max { R_s[j] : per_j == m }` (0 if none). Equivalently, the support of
  the most abundant parent among those that explain the candidate best; the
  deterministic ranking order makes the first maximizer the highest-support
  one among exact ties.
- `unique_supported` := some canonical 31-mer window of `seq` absent from the
  union of `R` has `sampled.get(k) > 0`. If `sampled` is empty the value is
  unknown and the candidate is kept (fail open).
- Pair-shadow guard: when original read pairs are available AND the
  `u-shadow-experiment` audit is compiled in, a candidate that contains both
  mates of an original read pair while at least one mate is contained in no
  retained contig is kept (`unexplained > 0`). Under `parent-share-experiment`
  alone this term is identically zero; it is stated here as an explicit
  inherited guard rather than omitted.
- Suppress iff
  `near && !unique_supported && P > 0 && support*100 < 15*P`,
  routing through the existing `report::duplicate(snv, ...)` channel.

## 2. Clause-by-clause relation to v1 and rationale

| clause | v1 text | v2 exact rule | why v2 |
| --- | --- | --- | --- |
| near | `shared` from `evaluate`, i.e. per-contig max until >=5% of windows repeat, then union | per-contig maximum always | The production containment contract in `redundancy.rs` says redundancy means near-identical to ONE retained contig: "Several partial contigs together are not equivalent to one assembled haplotype." The 5%-repeat union is a ranking heuristic for repeated paths, not a one-parent identity statistic; under it a committee of partial contigs can authorize suppression. The branch's own commit message states the one-parent intent. |
| P | maximum support among ALL retained contigs with `per_j*20 >= valid*17` | maximum support among contigs with `per_j == m` | The denominator is the parent that actually explains the candidate. A merely 85%-similar, arbitrarily abundant contig is not that parent. Because the suppression test is `support*100 < 15*P`, a larger P suppresses more; v1's clause is the more aggressive one. v2 keeps the abundance-relative protection but keys it to the explaining parent. |
| pair shadow | not mentioned | explicit inherited guard when the read-pair audit is enabled | Sequence containment cannot distinguish a mosaic fusion from a genuine composite haplotype. Original read-pair explanation is direct non-redundancy evidence and already exists in production. In the parent-share-only build it is inert; v2 records that fact instead of claiming it is absent. |

All three v1 clauses push toward more suppression than v2 (union >= max;
max-over-all >= support of a maximizer; no guard). V2 is therefore the
conservative variant. This document makes no efficacy claim: a conservative
rule can be inert.

## 3. What can and cannot be measured

The rule cannot be executed on the frozen artifacts. The retained contig CSVs
have only `sample,ref,match,group_ref,contig` (or `ref,match,group_ref,contig`);
there is no candidate or parent read support, no read-sampled k-mer map and no
original read pairs. 0/396 arm logs expose candidate coverage, and FASTQ
content is not read. Therefore this run cannot count real suppressions or
measure score/PSI benefit.

Three things can be measured, all read-only and frozen-output-preserving:

## 4. S1 - support-free structural stratification of the near band

Data: for each of the 198 frozen genuine pairs (same 12-hex sample hash), the
Ivanka arm `unstitched_contigs.csv` contig column, all data rows, exactly the
sequences used by the recovered `analyze.py` for
`ivanka_unstitched_seqs`.

Definitions per sample set `S` (the final retained set; this is an
approximation of the sequential retained prefix, and it can only overestimate
available explanations):

- windows, `valid`, `per`, `max_shared`, `union_shared`, `unique_windows`,
  `repeated` and `eval_shared` exactly as in section 1 (canonical 31-mers,
  ambiguous bases reset/skip, each window occurrence counted).
- `near_v2` := `valid>0 && max_shared*20 >= valid*17`.
- `near_v1` := `valid>0 && eval_shared*20 >= valid*17`.
- `ham1` := exists another contig of equal length differing at exactly one
  position.
- `zero_unique` := `unique_windows == 0`.
- Strata are the eight cells of (`near_v2`, `zero_unique`, `ham1`) plus the
  cross-tab of `near_v1` vs `near_v2`.
- Union class (parser validation only): redundant if `union_shared*20 >=
  valid*19`, else near if `>= valid*17`, else disjoint; `valid==0` is disjoint.

Predeclared outputs: total unstitched contigs and bases; counts and fractions
of `near_v2`, `near_v1`, both, v2-only, v1-only; per-sample median of
`near_v2`; number of samples with at least one; the eight strata; Hamming-1
pairs total; and the support-free suppression envelope: every `near_v2`
contig is the maximum possible suppression set, of which `zero_unique` contigs
cannot be protected by sampled unique content at all, and `ham1` contigs rely
on the support-dependent Hamming-1 guard.

Validation (STOP on mismatch): the union-class totals must reproduce the
recovered v1 summary exactly: unstitched 1653, redundant 619, near 638,
disjoint 396, Hamming-1 pairs 474. These are prior values, not new outcomes.

Gate: R1-v2 PASS iff `near_v2 >= 0.05 * 1653`. No other gate exists. S1 does
not and cannot establish efficacy or safety on reads.

## 5. S2 - reproduction of the predeclared paired analysis

Run the recovered `scripts/analyze.py` unmodified except for the output path
`OUT`, against the read-only frozen artifacts. Require:

- `paired-198.csv` sha256 `d7bd13ae39c1197390de860e76c6d94c4617a92393fd37f47a8b2713c0e71fbc`;
- `summary.json` sha256 `aa8cb8ddd74eef1cdf7d54fb52fdd2c9bfd5aff55716fa6c2f0ba279f7805a85`;
- G0 sealed medians reproduced inside the script.

If either digest differs, STOP and report. The report must quote G0 medians,
G1 slope and CI, G2 slope and CI and exact rational, G4 coefficients and CIs,
the near-class coefficient and the v1 reach. The v1 predeclared Part A
decision (NO-GO because G1 failed) stands; S2 adds no reinterpretation.

## 6. S3 - Rust boundary and negative tests

On the feature-enabled test suite, these behaviors are predeclared:

1. 15%-of-parent boundary is kept (`support=15, P=100`); 14% is suppressed
   when no unique k-mer is sampled.
2. Sampled unique content keeps a below-share candidate; an empty sampled map
   keeps it (fail open).
3. A seed with zero support is retained (seed protection), and a seed is never
   a suppression target.
4. A non-seed near child of a seed parent is suppressed when it has no sampled
   unique content and kept when it has.
5. Committee near: a candidate with repeats whose k-mers are >=85% covered by
   the union of two parents, but <85% by each parent alone, is kept. The same
   fixture must show union coverage >=85% and per-parent coverage <85%, so the
   test is non-vacuous and pins the v1/v2 difference.
6. A two-SNV diverse haplotype with sampled unique content is kept; without it
   the documented residual risk remains (existing test).
7. Feature off: the default selection is unchanged.

No test may be weakened to make another pass. The exact 50-line/10-entry lint
and rustfmt remain binding.

## 7. Decision rule

- S1 validation mismatch or S2 digest mismatch: STOP, report the exact failure,
  make no rule claim.
- R1-v2 fail (<5%): v2 is structurally inert; record NO-GO and stop.
- R1-v2 pass: v2 remains UNMEASURED for efficacy and must not be promoted.
  The only path to a benefit claim is the guarded prospective 198/464 MiCall
  A/B with strict all-r score AND runtime PSI, the 90% score floor and
  >=15%-abundant-truth preservation, after an explicit P0 reopen by the owner.
  No GO is possible in this run; no post-hoc retuning is permitted.

## 8. Cost and scope

Pure Python over read-only frozen artifacts plus Rust unit tests with an owned
target on tmpfs `/run`. No MiCall source, image, runner or service is touched;
no MiCall arm is launched or rerun; no OCI/image action; no benchmark campaign;
no frozen or prospective output is modified; FASTQ content is never read. The
evidence bundle stays small (<10 MB) to respect the shared disk.

## 9. Deliverable

`/workspace/MEI4eQoy-tenotomy-continue-20261222/` containing this
predeclaration and its sha256, the recovered v1 packet with its reconstructed
seal, S1/S2 scripts, tables and logs, the S3 validation logs, a REPORT.md, a
COMMANDS.txt and a SHA256SUMS that verifies, plus the board handoff. The branch
stays unmerged with the feature default-off.
