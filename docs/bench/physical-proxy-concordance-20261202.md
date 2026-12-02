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
