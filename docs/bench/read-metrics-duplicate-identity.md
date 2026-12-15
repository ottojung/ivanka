# Molecule-identity sensitivity (2026-12-14)

Diagnostic-only increment for the recorded Founder-policy item
"duplicate-molecule identity". It measures how the shared molecule
denominator and the read k-mer reliability strata would move across an
explicit ladder of substitution tolerances. It chooses no identity rule and
changes no gate, ranking, default or qualification policy.

## Why this increment

The k-mer, read-supported-continuity and paired-read-consistency evaluators
count one molecule per byte-identical trimmed pair: both mates' sequences and
ASCII Phred qualities, after exact terminal standard-adapter trimming. That
rule is deliberately conservative, but it means two PCR copies of one original
fragment stay separate whenever their quality strings differ, and copies that
carry one sequencing error stay separate even when their qualities agree. The
rigor audit records the identity rule as a Founder decision. This increment
supplies the missing exact evidence: one shared original-pair sample is
re-read and clustered at each tolerance, and the molecule total plus the
resulting k-mer reliability strata are reported. The decision stays with the
Founder; nothing is selected here.

## What is measured

`benchmarks/read_metrics_duplicate_identity.py` takes the same bottom-k
original-pair sample as the support evaluators and applies their exact adapter
policy. It then compares three identity notions:

| Row | Identity | Notes |
|---|---|---|
| production | byte-identical trimmed pair, qualities included | exactly the evaluator rule |
| `hamming_0` | distinct trimmed mate-sequence pair | ignores qualities |
| `hamming_1`, `hamming_2` | transitive closure of equal-mate-length pairs with at most the stated total substitutions across both mates | indels and different mate lengths never merge |

For every row it reports the molecule total, the component-size histogram, the
net reduction against the production molecule total (not the number of
production molecules involved; `multi_member_pairs` counts the pairs sitting
in multi-member components), how many pairs sit in multi-member components
and the largest component. It also recomputes read k-mer support where each
component counts once and a component's words are the union of its members'
words, and reports observed/reliable word totals plus reliable words gained
and lost against the production rule. Because merging can only coarsen the
partition, variant support never exceeds production support word for word, so
the gained count is structurally zero and the union rule makes the reported
losses the smallest losses consistent with merging. All values are counts;
no fraction is chosen.

* Default ladder: `0, 1, 2`. The exact point `0` is always evaluated. At most
  eight entries, each at most four substitutions.
* Comparisons stop as soon as a pair exceeds the tolerance, and the whole
  ladder shares a 20,000,000-base comparison budget; exceeding it refuses
  (`ValueError`) instead of truncating or hanging.

## Denominators and missingness

The pair denominator is the shared bottom-k original-pair sample, never an
assembler-selected subset. The molecule total is a count of components, and
the k-mer support denominator is the set of distinct canonical read k-mers;
each component contributes one molecule.

Missing is never zero:

* No sampled pairs: `status = no_reads`; every read-derived count is
  unavailable and every component total is `0`.
* Sampled pairs but no usable read k-mer (all windows ambiguous, below the
  Phred threshold, or shorter than `k`): `status = no_usable_reads`; the
  component totals stay measured because they depend only on the read pairs,
  while observed/reliable/gained/lost counts are unavailable.
* Low depth: a measured `0` reliable word count, not missing.
* Absent read artifact: the original-pair reader fails closed; it is not an
  empty sample.

## Bounded pilot (2026-12-14)

No benchmark arm was executed or rerun. Five retained synthetic cases were
read at the production 1,000-pair bottom-k sample (production configuration,
`k = 31`, Q15, reliability at three molecules) and only aggregate counts are
shown. The case label is the cohort directory name; no sequence, quality,
read identifier or path is retained.

| Case | Original pairs | Production molecules | `hamming_0` | `hamming_1` | `hamming_2` | Reliable words production / d0 / d1 / d2 |
|---|---|---|---|---|---|---|
| `pcr_jackpot-s007` | 10,000 | 1,000 | 266 | 107 | 56 | 2,545 / 2,545 / 2,545 / 2,253 |
| `ultradeep-s003` | 30,000 | 1,000 | 1,000 | 1,000 | 1,000 | 9,574 / 9,574 / 9,574 / 9,574 |
| `equal_strains-s000` | 10,000 | 1,000 | 1,000 | 1,000 | 1,000 | 18,490 / 18,490 / 18,490 / 18,490 |
| `tandem_repeat-s003` | 10,000 | 1,000 | 1,000 | 1,000 | 1,000 | 9,540 / 9,540 / 9,540 / 9,540 |
| `low_depth-s007` | 773 | 773 | 773 | 773 | 773 | 9,575 / 9,575 / 9,575 / 9,575 |

On `pcr_jackpot-s007` the production rule sees 1,000 molecules and zero exact
duplicates while the sequence-only view has 266 components (largest 38), one
substitution gives 107 (largest 44) and two give 56 (largest 46). At two
substitutions 292 words drop below the three-molecule reliability threshold
and none gain it, so error-tolerant duplicate collapsing would *lower* the
reliable k-mer set there. At zero and one substitution 2,545 words changed
support but none crossed the reliability threshold. The other four cases have no
near-duplicate pairs in their sample, so all rows agree exactly; that is a
property of these samples, not a general guarantee.

These are five samples on one host, not cohort behavior. They establish no
qualification and change no policy, threshold or composite.

## Provenance, version and configuration

* Schema `read-metrics-duplicate-identity-v1`, policy
  `duplicate-identity-sensitivity-diagnostic-v1`,
  `qualification_claim: false`.
* The configuration is the canonical `Config`; `validate` re-derives it and
  rejects mistyped fields, a non-canonical ladder, inconsistent component
  arithmetic and inconsistent reliability arithmetic.
* These are analysis reports, not proofs: they carry no stage identity, source
  or seal binding, and never enter the signed publication snapshot. The
  optional `sampling` record names only the bottom-k method and the original
  pair count. The CLI prints aggregate JSON only.

## Bounded resources

The sample is read once, at most `max_pairs` pairs are held, the read k-mer
union is capped by `max_unique_windows`, the comparison work is capped as
above and only small aggregate reports are retained. No artifact is written.

## Limitations

* A substitution ladder is analysis metadata, not a metric identity. The
  signed snapshot still carries exactly the production byte-identical rule.
* Sequence-only clustering ignores qualities, so distance zero already merges
  pairs that production keeps apart when only their quality strings differ.
* Hamming distance permits substitutions only; indels, error correction and
  different mate lengths are not modelled. Ambiguous bases compare literally:
  an `N` matches an `N` and differs from an `A` by one substitution.
* Component support is the union of its members' words, an upper bound on any
  single member's support, so reliable-word losses are the smallest losses
  consistent with merging and the gained count is structurally zero.
* Transitive closure can merge a chain whose endpoints exceed the tolerance.
  Component sizes are reported so that is visible, but they are not a proof of
  common ancestry.
* The bottom-k sample is deterministic but finite; merge counts inherit its
  sampling variance and no interval is claimed.
* One fixture set cannot calibrate an absolute identity tolerance for
  libraries of different depths and error rates.
* This document records evidence, not a decision. Whether to keep the exact
  rule or adopt any sequence-level or error-tolerant identity remains a
  Founder policy choice.

## Fixtures

`benchmarks/test_read_metrics_duplicate_identity.py` (deterministic, synthetic
only) covers perfect unrelated pairs, exact duplicates, quality-only
differences, one and two substitutions, deletion (different mate length never
merges), two variants, reverse-complement pairs (not strand-canonicalized,
consistent with the evaluators), reliability loss, measured low depth, no
pairs, no usable read k-mer, sampling-record checks, ladder bounds, tampered
reports and the policy description.

Run `PYTHONPATH=.:benchmarks python3 -m unittest
benchmarks.test_read_metrics_duplicate_identity`. No cohort arm was run or
rerun.
