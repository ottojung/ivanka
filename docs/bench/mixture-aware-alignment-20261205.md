# Mixture-aware final MiCall evaluation

The versioned derived score evaluates related truth haplotypes as unphased
sets of alleles. The underlying execution does not change. Current original
synthetic roster: 48 related two-truth samples; 64 unrelated mixed-virus
samples and 352 single-qualifying-truth samples keep the historical formula.
Calibrated replacements inherit their original truth identities but retain
their own exact input fingerprint.

* The expected profile is the union of the two >=15% truth sequences projected
  with a deterministic global alignment onto the pinned K03455.1 coordinate
  sequence (2/-1, gap open 7, extension 1).
* Read final nuc.csv at Q15, depth 100 for covered and 1 for uncovered. Use
  integer count comparison 10*count >= depth, and count >0. Deletion is
  a separate allele. Choose greatest-depth overlapping row per seed/coordinate;
  contradictory tied reports are unresolved. Union independent primary seed
  paths; the G2P V3 report is fallback only where no primary calls exist.
* Insertions: 10% IUPAC strings including lowercase deletion evidence from
  insertions.csv, aligned at the declared reference anchor. Sequence identity
  of otherwise unreported low-depth insertions is unavailable. This can
  conservatively underestimate the uncovered score. Coordinate alignment
  ambiguity around indels and region overlaps can lower the score.
* Match reward 2*Jaccard-1, missing and extra columns affine -2/-1, exact
  integer arithmetic at scale 30. The largest contiguous coordinate
  alignment score divided by nucleotide-bearing truth-profile length and
  multiplied by 10,000. Both-truth shared deletions do not generate credit.
* Phase and precise allele frequency are not measured. A 10% observed
  cutoff differs deliberately from the 15% generating truth inclusion cutoff,
  allowing sampling uncertainty; minor true alleles below the truth cutoff
  can count as extras if reported at or above 10%.
* The baseline score cache binds the original signed result's input, image,
  full covered output, original truth and nucleotide / insertion digests.
  Independently sealed table pins are used where available. Retained sibling
  snapshots are explicitly distinguished from execution-sealed evidence.
  Versioned score entries bind the exact verified arm evidence digest.
* Original MAX receipts are retained. In selected readback, matrix.jsonl is
  the unchanged source matrix; mixture-matrix.jsonl and summary.json are
  the new derived result, historical-max-summary.json is the older diagnostic.
  The `--historical-max` option is solely for replay of old diagnostics.
* The public signed data carries an additive mixture registry; website
  projection recomputes covered, uncovered, weighted and paired comparisons
  from that revision. Old all-r alignment certificates cannot be reused.
  New dynamic comparisons are conservative until independently certified.
  No absent related mixture score silently falls back to a MAX-only value.

## Canonical public comparisons

The signed mixture registry contains a canonical derived view of the synthetic
and combined cohorts. This is the authoritative score projection for consumers;
the original run document remains the immutable historical receipt projection.
Input variants stay distinct and unavailable mixture measurements remain
unavailable. Physical-only evaluation is unchanged.

Uncovered and covered paired comparisons have independently computed all-r
certificates for each available version pair. Weighted certificates cover the
base, default, and all-version selections, because their normalization depends
on the selected roster. A certificate is used only if the entire multiset of
current score differences (including zero ties) matches its bound vector.
Custom selections with different scales use exact sign and moment witnesses,
or remain unresolved rather than silently adopting a stale proof.

The exact solver interprets finite score differences through their decimal
representation, uses rational moments and integer signed tail counts, and
proves difficult positive cases via outward-rounded dyadic power bounds at
128-bit fixed-point precision. The lower sum bound on each interval must be
strictly positive; a separate decreasing negative-tail bound certifies the
remaining infinite interval. Failed proof attempts are unresolved. Public
validation reconstructs the canonical rows and certificates independently.

## Evidence verification and sensitivity

Future guarded synthetic receipts bind the logical SHA-256 of the final
nucleotide and insertion tables before scratch retirement. Development
diagnostics bind the same two files and independently recheck them.
Existing receipts remain unchanged; newly derived scores check the exact
retained table hashes even on a cache hit. Covered-only evidence can be
published without waiting for uncovered evidence, and subsequently acquire
the latter without changing an existing covered result.

Independent audit on the 2026-12-05 signed snapshot (397debf492d6):
636 baseline/archived measurements reproduced the 10% cutoff scores exactly.
Changing only the nucleotide cutoff (keeping reported insertion strings
fixed at 10%) gave these mean score differences, on the 0–10,000 scale:

| Nucleotide cutoff | Covered difference | Uncovered difference |
|---|---:|---:|
| 5% | +43.16 | +53.61 |
| 10% | 0 | 0 |
| 15% | -76.71 | -86.14 |
| 20% | -151.55 | -168.94 |

These are sensitivity measurements, not a recommendation to maximize the
observed score by tuning the cutoff. The defined 10% cutoff is unchanged.
Across the same arms, 347 had positive low-depth insertion-count markers
without a corresponding retained 10% insertion sequence (1,520 unique
arm/coordinate markers; 171 coincided with an expected insertion anchor).
Counts alone cannot certify an insertion's identity or sequence; no
speculative credit is assigned. This is a limitation of the frozen
MiCall reports, not evidence of 1,520 missing correct insertions.

An independent oracle on all 48 related truth pairs reconstructed both
projected truth strings exactly. Ideal count evidence and expected insertion
allele sets scored 10,000/10,000 in every case. Single-haplotype-only evidence
scored at most 9,286.67, and universal five-allele core ambiguity at most
43.21 (with ideal insertion evidence). This verifies discrimination on the
actual cohort, not only short unit-test fixtures.
