# SAVAGE overlap converter: failure propagation and complete pairing

Source-only follow-up to the streaming/orientation candidate. Do not replace
the active image, historical evidence, or the existing staged candidate.

The exact pinned upstream `scripts/sfo2overlaps.py` contains two independent
defects reproduced on artificial inputs:

* `sort | uniq` only checks the last process's exit status. A sort that writes
  a partial row and exits 42 caused the original converter to exit 0 and
  publish an overlap. The separate sort patch explicitly checks both
  processes, keeps spill files in the job directory, and bounds the sort
  buffer to 64 MiB with one sort worker. Do not substitute `sort -u` on the
  four numeric keys: different full records can share these keys.
* The converter flushes a paired group using the *next* group's read types
  and never flushes the final group. The pairing patch uses the stored
  group's IDs and flushes at EOF. It deliberately changes incorrect output,
  but leaves the native overlap selection rules and thresholds unchanged.

The exact upstream converter SHA256 and both patch/result hashes are recorded
in `converter-development.json`. Applying the patches in the stated order
reconstructs the combined source. The sort-only correction produced
byte-identical outputs for dense (291360 records) and mixed (6399 records)
artificial fixtures. The two minimal pairing counterexamples produced 0
instead of 1 and 2 valid overlaps; corrected output agrees with the existing
pairing routine. Forty seeded artificial cases agree with an independent
complete-grouping oracle using the unchanged pairing helper.

These development checks used a Python 3 translation of the pinned Python 2
source, not the native container runtime. A native guarded pilot is required
before considering either patch for a new image version. The existing
streaming/orientation candidate remains independently testable. Preserve
previous receipts and all source/image identities; no new qualification
claim, shared MiCall change, free-space admission or automatic promotion.
