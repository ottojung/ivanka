# Legacy uncovered pilot readback (2026-12-01)

Seven successful pre-index exploratory pilots were independently reconciled
against their original pilot, image, launcher and log receipts, canonical
paired reads and retained consensus/nucleotide files. SKESA R053 and fermi-lite
R053 already had indexed counterparts; the two forms agree on output bytes
and source identity and are counted once. Five other successes have an
explicit legacy source binding. Their unfiltered consensus siblings are
verified retained outputs, not retrospective original execution seals.

Unicycler H192 had erroneous later publication metadata: the recorded
individual mate hashes identify PCR case H384, and the recorded truth identifies
a different clonal case. The original paired receipt binds H192. All 10,000
retained trimmed read IDs and sequences in each mate independently match the
canonical H192 originals (each trimmed sequence is a substring of its original).
The historical wrong-truth score 73.34710743801652 is reproducible. On the
correct truth, the covered score is 4918.65901873301 and the uncovered score
is 9943.998294904695.

Only this exact correction is allowed by the publication and monotonicity
validators. The raw receipt and historical assembler-evidence row remain
unchanged; the published measurement records both original and canonical
hashes and values in an explicit correction proof. No benchmark was rerun.
The other recovered pilots reproduce their historical covered scores exactly.
