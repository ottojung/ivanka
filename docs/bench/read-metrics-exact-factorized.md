# Experimental exact factorized paired-read likelihood

This is a diagnostic experiment, not a production metric, P0/P1
qualification result, or change to MiCall. It retains the frozen oracle
model, including its fixed noise fraction and uniform viable-contig
prior, read-length conditioning, quality-dependent substitution
emission, adapter handling and reverse-complement duplicate collapse.
It estimates no new prior and does not use reference or truth when
scoring a candidate.

## Factorization

For one oriented contig of length G, let A(i) be the log emission for
mate one at start i and B(j) that for the reverse-complemented second mate
at start j (also reverse its quality string). If their lengths are a,b
and allowed insert lengths are [m,M], put L=max(a,b,m), U=min(G,M).
When L<=U the complete oriented marginal numerator is

    sum over i=0..G-L:
      exp(A(i)) * sum over j=i+L-b..min(i+U-b,G-b): exp(B(j)).

This is precisely the original sum over every inward fragment, including
overlap. Its denominator remains the full count of feasible fragments,
times two orientations and the number of viable distinct contigs.
Contigs with no feasible fragment do not enter the viable prior; when
none is viable the model uses pure noise.

Compute each mate's emission array using bounded vectorized lookup over
all full-length starts. In log space, all right-mate windows have the
same width U-L+1, except their truncated terminal tails. Partition the
array into blocks of that width. A full window is either an aligned block
or a disjoint suffix of one block and prefix of the next. Padding with
negative infinity handles terminal tails. Log-add-exp combines these
segments without cancellation, so very low-probability placements
remain represented. The calculation has O(G*(a+b)) emission-cell work
and O(G) log-range aggregation per viable orientation, rather than
enumerating all O(G*(U-L+1)) fragments and recomputing both emissions for
each. Memory is O(G) per oriented contig, plus the existing bounded
assembly and original-pair sample. The mathematical marginal is exact;
the numeric implementation is ordinary floating-point, not exact real
arithmetic.

The separate experimental cell budget charges both orientations,
read-window emission cells, and a linear range-sum allowance. If any
pair exceeds the total budget, the exact mean is unavailable for the
entire sample; a prefix is not silently reported. The existing seeded
approximation is independently run on the same pairs with its own
unchanged candidate budget. The observed seeded-minus-exact NLL gap is
an approximation error at identical model parameters, not a change to
the likelihood model.

## Validation

The tests compare against the exhaustive oracle for 150 deterministic
random small instances (including mixtures, no viable contig, ambiguous
bases, unequal lengths, insert intervals and qualities), every window
width for arrays of length 1..19, scalar emission checks, reverse-
complement duplicate collapse, extreme log scores, and whole-sample
budget refusal. The archive adapter binds the same original reads,
covered output and retained receipt before and after evaluation and
never returns private paths or sequences. Its reports are deliberately
not in the production publication schema.

Run the standalone evaluator with:

    python -m benchmarks.read_metrics_exact_factorized \
      --assembly ASSEMBLY_FASTA --reads1 ORIGINAL_R1 --reads2 ORIGINAL_R2 \
      --max-pairs 30 --cell-budget 200000000

Use the experimental archive CLI with the same immutable archive source
arguments as the existing read-metric worker, and a neutral alias list
and explicit tool roster. For example append

    --alias R001 --alias R100 --tools ivanka,iva --max-pairs 1000 \
    --cell-budget 2000000000

to the archive source arguments of
`python -m benchmarks.read_metrics_exact_archive`. This computes only
covered final consensus diagnostics. The 1,000-pair bottom-k sample is
the frozen default production sample policy; smaller samples are
exploratory and should not be compared directly to published 1,000-pair
values. No new assembly runs are necessary.

## December 7, 2026 retained-input observations

Six synthetic cases, with 12 shared pairs each and a 400 million
emission-cell allowance per control, gave 32 measured control rows.
Truth and reverse-complement duplicates were identical. The mean
seed-truncation gap was near zero on most controls, but 28.34 nats/pair
on the 1% substitution control for clonal-s000 and 23.43 on the
single-variant control for equal_strains-s000. Some fragmented or
deleted controls scored slightly better than truth on this small sample:
likelihood is not a reference-alignment metric and the fixed contig and
fragment prior is sensitive to fragmentation and coverage.

The larger physical screen used the exact same 1,000 bottom-k original
pairs per alias and the unchanged default production model. Five
predeclared aliases (R001, R050, R100, R150, R198), three predeclared
tools (Ivanka, IVA, SPAdes), and a 2 billion cell allowance per arm.
Thirteen authenticated covered arms were available; SPAdes R001 and
R100 were unavailable and were not scored. All 13 exact and seeded
values were measured. Eleven had cached production proofs; their
complete source bindings and seeded scores matched exactly. R001's two
arms lacked a cached proof, not a measurement of zero.

| Alias | Tool | Existing seeded NLL | Exact-model NLL |
|---|---|---:|---:|
| R001 | IVA | 586.77012 | 555.56380 |
| R001 | Ivanka | 586.80321 | 555.20055 |
| R050 | all three (equal) | 381.00710 | 277.91699 |
| R100 | IVA | 298.32045 | 134.82745 |
| R100 | Ivanka | 337.33266 | 132.77524 |
| R150 | all three (equal) | 35.10771 | 27.10089 |
| R198 | all three (equal) | 29.70139 | 18.86244 |

The median gap across these 13 arms is 31.20632 nats/pair and the
largest is 204.55742. R100 reverses the IVA/Ivanka likelihood ordering
at 12, 128, and 1,000 shared pairs. R001 also reverses at 1,000 pairs.
The full-model result is still a fixed-prior diagnostic, not a
maximum-likelihood fit or proof of biological superiority. The screen
is too small to establish cohort-wide behavior; publication and gate
semantics remain untouched. Any adoption would require independent
scientific review, broader calibration, and an explicitly versioned
metric with its own evidence/provenance.

Private read-only reports on marceline-dev:
`/workspace/ivanka-continuation-20261207T1106Z/`

- exact-synthetic-calibration.jsonl:
  e4f592f96624b427c4e081c649c2be14de13cbd9491245b6f69e4bb86c5bcf38
- exact-physical-1000.jsonl:
  66e4d1d1da8c9a7f331944286076cd8f7006a76e428fc02101f4d24ae2950b17
- exact-physical-128.jsonl:
  1259f78d80f14e84ddee0ee1e199a86e7ad8576f9f4edb4695cb6274d7dd27de

No read sequences, clinical identifiers, or source paths are published
in these reports. No benchmark execution was launched.
