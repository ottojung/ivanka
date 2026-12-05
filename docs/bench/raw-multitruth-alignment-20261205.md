# Raw multi-truth alignment: exclusive contig assignment

Founder direction, Dec 5: use raw assembler output for synthetic inputs with
multiple truths at nominal abundance >=15%, rather than attempting to make
MiCall's one-consensus model evaluate multiple competing strains. Physical
and single qualifying truth cases keep the existing final MiCall score.
No new benchmark reruns to fill absent historical evidence.

## Primary proposed score

For each unique raw contig (canonicalize exact reverse complements),
compute local Smith–Waterman score against each qualifying truth using
the existing +1/-1, gap open -2/extension -1 objective, both orientations.
Normalize each score by that truth's length. A contig is eligible for the
truth(s) for which its normalized score is greatest; a tie is permitted
but the contig can only serve one truth. Maximize the sum over an injective
assignment of contigs to truths, permitting an unmatched truth with zero
contribution. Multiply the mean by 10,000. No dependence on abundance beyond
truth selection; a short V3 target matters as much as a full HCV genome.

For two equally weighted truths: both exact = 10000; one exact and one
0.6-normalized = 8000; one exact only = 5000; identical or reverse-complement
copies of that same genome = 5000; empty successful assembly = 0. Missing
FASTA is unavailable, not zero. This is a single raw score, not a covered
or uncovered depth-filtered score. The scored contig must best match its
assigned truth (not merely be different from the first assigned contig).
Exact rational arithmetic handles ties and length normalization.

Why not independent maxima? One contig can credit two close truths.
Why not unrestricted one-to-one matching? Two slightly different variants
of the same genome can still obtain substantial credit for a missing strain.
Why not union-of-fragments coverage? Short fragments would be rewarded as
though they reconstructed intact genomes. A contiguity-sensitive local
score is consistent with the previous metric and the project objective.
The exclusive preference rule is discontinuous at ties, and can penalize a
contig that has errors at the few strain-discriminating sites. This is a
deliberate tradeoff, not a claim to prove phasing or estimate abundance.
Unassigned contigs are not penalized by this recall/contiguity score;
existing precision and read support diagnostics remain independently useful.

See the English-language viral-strain assessment (doi:10.1093/bib/bbaa123)
for precedent for avoiding duplicate cross-reference credit, not for the
specific formula above.

## Evidence and validation

All 464 original manifests audited: 352 single-truth and 112 two-truth
inputs (48 related HIV and 64 unrelated targets). No identical truth
pairs. The highest normalized cross-truth local score among related
pairs is 0.88073. On 16 recovered original SAVAGE de novo FASTAs, the
median historical-style independent maxima score is 8583.86; unrestricted
injective and best-truth-exclusive assignment both yield 6833.68.

Read-only audit of previously inventoried, signed-version observations:
181 terminal-pinned native FASTAs (142 selected and 39 development overlay)
plus 16 archived SAVAGE raw FASTAs retained as historical sibling snapshots.
197/197 scored successfully. Previous frozen covered/MAX measurements of
the same Ivanka observations on complex_mixture-s012, complex_mixture-s015
and minority_30pct-s012 are 3167.85, 5832.40 and 1794.63; exclusive raw
scores 9987.07, 9874.72 and 9977.78 respectively. No reruns.
Private evidence directory on Marceline-dev:
`/workspace/ivanka-raw-multitruth-20261205T2245Z`.

Do not mistake combined `unstitched_contigs.csv` for raw assembly:
MiCall appends merged-read sequences before this report. Only
`unstitched_contigs.fasta` (MiCall copies native output before combining)
or exact native `assembly_*/contigs.fasta` are accepted. Verify known pins,
check multiple retained copies for conflicting sequence sets, record
provenance. Missing raw data precludes a complete common-stage leaderboard
or qualification claim. No historical values are overwritten, no numeric
raw-versus-final comparisons are used for qualification, and no changes to
MiCall, assembler behavior, RAM or execution policy are made here.

## Adoption

Implement the standalone scorer and regression tests now. PR #947 already
adds future raw FASTA retention; production pinned runners still need safe
transition. Once common-stage measurements exist, make this raw score the
primary alignment basis for multi-truth synthetic rows only, retain stitched
scores separately as downstream compatibility diagnostics, and rebuild all
derived alignment comparisons from the consistent score revision.
