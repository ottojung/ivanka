# Physical reference-panel proxy concordance

This posthoc diagnostic used the unchanged original seven-assembler
v6 synthetic archive (not a new champion experiment). It compared
Ivanka and Haploflow covered MAX outputs using the same fixed 33-reference
panel used for physical cases and independently verified known-truth
local alignment. The source consensus and image hashes were matched to
the immutable original-seven uncovered readback registry, and the truth
FASTA hash to the frozen synthetic cohort manifest. The scoring inputs
were verified before and after each comparison.

The selection was all successful, attested single-abundant-truth paired
observations with unequal known-truth covered scores; additionally the
first equal-score case in each represented family was retained as a control.
There were 333 attested successful single-truth pairs, 85 non-ties,
20 selected tie controls, 228 unselected ties, 19 missing successful pairs,
and 112 cases with multiple abundant truths (excluded).

| Outcome among the 85 non-ties | Count |
| --- | ---: |
| Same direction | 77 |
| Opposite direction | 6 |
| Proxy tie | 2 |

The six inversions favored Ivanka in known-truth alignment twice and
Haploflow four times; this is not a one-sided defense of Ivanka. All 20
selected tie controls also tied on the proxy. In two high-covered-score
inversions, the proxy preferred Ivanka despite the rival being closer to
the actual generating truth. No population-level error rate for unknown
physical truth is implied by this selected synthetic audit.

Panel SHA256:
`018f6ab2e28a6abbbc2ba9dbaa522a42c8c45531276530a8956489f8e21cc4a8`.

Original-seven registry SHA256:
`08e8a033962a8c5638a8bfae8aabf30ad7e9d4077edb83e0b40dc7aec2843c25`.

This establishes an observed proxy failure mode; it does not independently
determine which of the competing physical reconstructions is correct.
No gate, benchmark inputs, assembler algorithm, or historical results
were changed.

## Extension to the observed seven-method roster

The subsequent seven-way synthetic audit retained 283 of the 352
single-abundant-truth cases. It excluded 16 with fewer than two observed
successful methods and 53 with all observed truth scores tied. The 112
multiple-abundant-truth cases remain excluded. This is a selected
diagnostic population, not an estimate for physical specimens.

The retained per-case score record (source-attested in the original
audit) has SHA256
`5b7bc99a7790c6b15df9973094f22d6eb5af085b27e59da5f47d4608fe38101a`.
An independent aggregation with `compare_roster` and
`summarize_rosters` in `benchmarks.expanded.panel_truth_concordance`
reproduced all 283 winner sets and all pair classifications. It uses the
same fixed panel and original-seven registry hashes above. This
aggregation does not re-authenticate the archived FASTAs.

| Winner sets (among 283 selected cases) | Cases |
| --- | ---: |
| Identical | 252 |
| Overlapping, but not identical | 20 |
| Disjoint | 11 |

Among the 3,289 pairs with unequal truth scores, 3,129 agreed with the
panel preference, 112 were inversions, and 48 were panel ties. The other
2,280 pairs had tied truth scores (2,216 panel ties and 64 panel
differences). Pair observations within a case are dependent; do not use
the pair denominator for a case-level confidence interval.

A panel-winning method is not necessarily a truth-winning method. To
avoid choosing a convenient tie-break, define the normalized truth
score loss of selecting a panel winner as the best observed truth score
minus that selected method's truth score. Compute its minimum and maximum
over the full set of panel winners. There was unavoidable nonzero loss
in 11 cases and possible nonzero loss in 21 cases. On the 0–10,000
known-truth scale, mean minimum loss was 8.26 points and mean maximum loss
was 8.53 points; the largest unavoidable loss was 557.11 points.
These quantities describe the selected archive, not clinical error rates
or an alternative qualification criterion.

The evidence motivates investigating read-supported differences such as
the physical R177/R183 discrepancies without deleting authentic sequence
merely to improve reference similarity. It does not establish the true
sequence in those physical samples or authorize a change to Intent 021.
