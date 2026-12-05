# Intent 004: Maximize the MiCall-integrated benchmark objective

**Status: binding, replacing the former single-dominant-haplotype goal.**

Ivanka's purpose is **not** to reconstruct one consensus, reconstruct
every biological haplotype, or maximize the size or number of contigs.

**Ivanka must maximize the prespecified numerical scores of the authentic
MiCall-integrated assembler benchmarks**, while satisfying their strict
qualification thresholds and existing engineering constraints.

For synthetic cases, the benchmark scores all generating viral sequences
with **nominal abundance ≥15%**, using final MiCall MAX output for one qualifying truth and exclusive raw
contig assignment for multiple qualifying truths. The primary quality
score is the **equal-weight mean of per-truth length-normalized local
scores, multiplied by 10,000**. This avoids making an abundant short
V3-region component irrelevant next to a full HCV genome. A missing
component lowers the score. Exact and reverse-complement duplicates count once in the multi-truth
score; contigs may serve only one best-fitting truth. This is not an
independent qualitative haplotype-count objective.

Current qualification follows [Intent 021](021-alignment-ram-qualification.md):
strict all-r alignment and comparable RAM dominance, combined 90% P1
relative floor, no individual-truth floor, unchanged admission and
reference blindness. Runtime is diagnostic only. The canonical synthetic cohort contains 464 cases; the
unchanged physical cohort contains 198 cases.

The full scoring specification, provenance requirements and versioned
case families appear in
[the assembly objective](../assembly-objective.md),
[Intent 006](006-expanded-qualification.md) and
[the synthetic v6 specification](../scientific-synthetic-v6.md).

The Rust component may emit empty or partial contigs. We introduce
**no extra nonquantitative completeness, contig-count, redundancy,
or all-haplotypes intent**. The objective is benchmark performance.
