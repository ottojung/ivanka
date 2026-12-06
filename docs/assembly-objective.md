# Ivanka objective: maximize MiCall-integrated benchmark performance

Ivanka is a **reference-blind Rust assembler component** of MiCall, not a
standalone oracle for a single consensus or an exhaustive biological
haplotype enumerator. Its output may contain zero, one or several
read-supported contigs. The objective is to **maximize the prespecified
end-to-end MiCall benchmark scores** under the existing hard constraints,
rather than satisfy new qualitative reconstruction intents. For synthetic
mixtures the alignment component is measured directly on raw assembly,
while resource measurements retain the integrated pipeline boundary.

## Quantitative optimization target

The mandatory expanded qualification compares **seven assemblers**
on **198 unchanged physical cases** and **464 synthetic cases**
(25 historical HXB2/read-stress families plus four HCV/HIV and HCV/V3
mixtures, each at 16 fixed seeds). A total of **662 paired-input cases**
must be attributable across all seven MiCall integrations.

- **Physical:** maximize the final MiCall MAX local alignment against the
  fixed, independently verified 33-reference panel. This is a reference-similarity
  proxy, not known-truth accuracy; apply the current seven-way gate in Intent 021.
- **Synthetic:** each generator declares all true viral sequences with
  abundance fractions. **Every truth with nominal abundance ≥15% counts**;
  every truth below 15% is excluded from the required alignment score.
  For a single eligible truth, align it to the best final MiCall MAX consensus.
  For multiple eligible truths, exclusively assign distinct raw contigs to
  their best-fitting truths, maximize the total normalized alignment, and
  give unmatched truths zero. Both stages use match +1, mismatch −1,
  gap-open −2, gap-extension −1, either strand.
  Let `a_i` be this local score and `L_i` the truth length.
  The synthetic benchmark quality score is

  ```text
  S = 10000 × mean(a_i / L_i for each truth with abundance >= 0.15)
  ```

  The score ranges from 0 to 10,000. Each abundant sequence has equal
  weight, regardless of its length: a ~550-nt V3 target cannot be
  outweighed by a ~9,600-nt HCV genome. Also record each `a_i`,
  `a_i/L_i`, the number of eligible truths, and the raw `sum(a_i)`.
  For multiple truths, exact and reverse-complement duplicate contigs
  count once; historical unstitched CSV is accepted if raw FASTA is missing; missing both is unavailable. Covered/uncovered values
  coincide for these rows. See [raw scoring](bench/raw-multitruth-alignment-20261205.md).
- **Efficiency:** minimize comparable whole-container peak RAM; retain runtime
  instrumentation as a diagnostic, not a qualification or optimization target.
  Operational limits and provenance remain binding.

**Current qualification (Intent 021, December 3 UTC):** retain covered
and uncovered alignment separately. For each observed assembler A,
use covered C and the same sample weight and scale for every assembler:
(1-UM)*C/M, with M=max(100,best observed covered C in the comparison roster),
where UM is the minimum estimated unmapped-to-covered fraction among
the six qualifying rivals. Ivanka, remap and PX never determine UM.
For P0 require strict all-r dominance of weighted alignment differences;
zero UM is valid and missing UM is undefined. No new alignment floor. RAM uses complete comparable seven-tool
rows only. See [Intent 021](intents/021-alignment-ram-qualification.md)
for exact rules and missingness semantics. P1 instead requires strict all-r
dominance on unweighted hybrid alignment and a per-sample 90%-of-best-original-rival combined hybrid floor. Synthetic admission requires one of the
17 assemblers, excluding remap, to reconstruct >=90% of the length of every
generating truth with >=50% similarity on the same alignment for each truth.
The witness must be the same assembler for the entire sample. Calibration
candidates do not replace original rows until independently witnessed. The older
worst-rival and individual-truth floors, P0 relative alignment floors, and runtime gates are historical.

## Interpretation: MiCall-sufficient diversity

MiCall may legitimately represent closely related sequences using mixtures
and indels. For synthetic multi-truth alignment, however, distinct raw
contigs must receive exclusive credit: downstream stitching/remapping
losses are measured separately and do not penalize the raw score.

This is a justification for the benchmark methodology, **not an extra
vague release gate**. The actual objective is the numerical benchmark
score and established strict qualification. No arbitrary minimum contig
count, contig length, or full-haplotype requirement is introduced.

## Data and provenance

The 464-case source truths are independent of the assemblers. Existing
HXB2 recombinant truths remain restricted to real HXB2 and pinned
HIV subtype parents, optionally ≤5% untargeted uniformly sampled
substitutions. New mixed cases use a pinned real HCV-1a MiCall reference,
the same allowed HXB2-derived HIV sequence, or the pinned 550-base HXB2
V3-region amplicon (V3 loop plus flanks); each component may have up
to 5% deterministic, nonclustered substitutions. The exact FASTQs and
reference panel stay outside the assembler containers. Generator,
scorer, reference metadata, case identities and output provenance
must all be source-attested and versioned.

The prior 400-case source and its single-dominant/tie-aware scores remain
**historical**, never silently upgraded to new 464-case evidence.
The 198 physical samples are unaffected. The reserved 116-case
seed-900–903 holdout (29 families × 4) is a supplemental, once-only
post-freeze evaluation and does not replace qualification.

See [Intent 004](intents/004-dominant-sequence.md),
[expanded benchmark qualification](intents/006-expanded-qualification.md),
[truth provenance](intents/008-hxb2-synthetic-truth.md) and
[synthetic v6 methodology](scientific-synthetic-v6.md).
