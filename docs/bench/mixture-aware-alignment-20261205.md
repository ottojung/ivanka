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
