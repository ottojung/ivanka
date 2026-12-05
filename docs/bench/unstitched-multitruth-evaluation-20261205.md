# Multi-truth pre-stitch evaluation: evidence audit and prospective scoring

Founder direction (Dec 5): evaluate multiple qualifying synthetic truths
before the stitchers eliminate competing genomes; physical and single-truth
cases retain final MiCall evaluation. Do not launch benchmark reruns to
recover absent outputs now. Do not change frozen MiCall for this migration.

## Historical availability

Read-only audit of signed benchmark-data
`a8b7f37bbf9356ced87cdbe3173b2f66c2685697` and exact original/archived receipt
sources, excluding the nonassembly remap comparator. 112 original synthetic
inputs qualify (48 related HIV mixtures, 64 unrelated viral mixtures).
Of 1,552 located successful baseline/archived measurements:
all have combined `unstitched_contigs.csv`; only 16, from an archived SAVAGE
de novo image, have the full seven unstitched scoring reports. One original
Unicycler observation lacked a usable image binding. Only the 16 archived SAVAGE de novo directories contain the original
assembler FASTA (MiCall copies it to `unstitched_contigs.fasta`); none
of the 1,552 has the native `assembly_*/contigs.fasta` layout. Combined unstitched contigs
are **not** necessarily pure assembler output (MiCall also appends merged
read contigs).

The signed version inventory has 214 successful affected measurements.
203 were matched to exact source arm/diagnostic hashes, 2 with complete
reports, 11 source matches unresolved. Do not equate unresolved to deleted.
The 18 complete reports, original final reports and available terminal
receipts were copied and logical SHA-256 checked in a private audit directory.
No historical receipt or input was changed; no benchmark was launched.

## Prospective revision

`benchmarks.unstitched_alignment` reads exact unstitched whole-seed MAX
outputs and numbered path count/insertion reports. Truth is consumed only
post-execution. Related HIV mixtures retain the existing Jaccard/deletion
profile method but preserve numbered contig identities and union supported
alleles without summing duplicated multi-mapping depth. Unrelated HIV/HCV
targets use the existing length-balanced independent alignment scores
on numbered unstitched consensus paths. Auxiliary G2P-only reports are not
assembly evidence. No silent fallback to stitched, raw, or zero values.
Retain per-path 100x covered and 1x uncovered diagnostics for this experiment;
covered insertion strings are the only available insertion sequences.
Missing report files are explicitly unavailable. Hash and recheck logical
bytes; distinguish historical retained sibling evidence from sealed tables.
This is a **diagnostic revision**, not a qualification result.

All 18 retained observations scored successfully (none of their unstitched
tables were originally terminal-pinned). Relative to prior final scores,
median covered score changed by -465 points and uncovered by +246 points
on the 0–10,000 scale. Covered improved 1/18, uncovered improved 12/18.
This sample is very biased toward archived fragmented SAVAGE assemblies,
not a representative evaluation or proof of a universally better metric.
The results reinforce the issue with applying 100x separately to a minor
haplotype whose true mean depth is below 100x. Before adoption investigate
population-level depth with unique-fragment accounting; do not sum depths
from ambiguous multiple placements or relax the threshold opportunistically.

## Retention and adoption

The exact allowlist now includes seven scientific table types and the pure assembler FASTA, plus
their existing lossless storage/collated/scratch variants. Retain them
in new successful terminal seals for synthetic, PX and development arms.
Do not retain read-level SAM/FASTQ/aligned tables. Preserve previous original
terminal receipts unchanged. Existing pinned services require a safe idle
boundary transition to the new runtime; do not mutate their pinned source.

Do not activate the revised metric for qualification or default site scores
while nearly all pre-stitch evidence is absent. The prior signed metric
remains explicitly historical relative to this proposed scoring revision.
Do not mix raw-contig, final and pre-stitch numbers as comparable values.
Prepare MiCall improvements and a controlled oracle/coverage validation
before any future common rerun. The founder must authorize those reruns.
