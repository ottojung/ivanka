# Paired final-consensus read metrics for P0 development

The guarded paired physical report compares weighted covered alignment
without pooling cohorts or claiming a qualification pass. A reference
alignment improvement need not imply better agreement with the original
sequencing reads; a reference score loss may accompany better read
agreement.

The read-only `benchmarks.expanded.p0_final_read_comparison` diagnostic
accepts an exact pinned paired report and the original physical input
specification. It independently revalidates terminal guarded arms,
including explicit reviewed retry receipts, original pair fingerprints,
and covered and uncovered final consensus table digests. No native
contig output is an input. Changed stages use the same deterministic
read-pair sample for both candidates and the same public five-metric
oracle, with independent second computation. Identical stage bytes
are reported as identical rather than recalculated; missing stages
remain unavailable. Reports contain aliases, digests and aggregate
values only, never actual sequence data or read paths.

New paired reports also record the exact direct singleton ledger pins.
For older paired reports, explicitly provide the original direct
singleton roots and ledger hashes using `--legacy-incumbent-batch`.
These are validated against the paired score and original input and
recorded in the diagnostic output.

Initial exact paired readback (2026-12-04 07:13 UTC): 127 accepted pairs,
123 byte-identical covered and uncovered results, four changed at both
stages. R119 improves every measured read metric as well as alignment;
R128 improves every measured read metric despite a three-point covered
alignment loss. R106/R107 preserve alignment with a precision/recall
tradeoff. These observations do not change the strict P0 qualification
gate, and are not a reason to select by sample identity.
