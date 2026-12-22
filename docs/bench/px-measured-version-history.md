# Measured PX image history

A repair can change the image identity, and consequently its scientific
measurements. Never silently mix observations from different images into
one comparison. The default failed-image transition remains unchanged:
it refuses to replace any image with a successful cohort observation.

The explicit `--archive-measured-version` mode is a separate opt-in.
It requires both successful physical and synthetic source-bound pilots
for the replacement image, the original physical source data root
(`--real-data`), the coordinator's exact STOP and exclusive worker lock,
and a verified clear lease in the dedicated store. There is no automatic
promotion, no change to frozen MiCall, no free-space admission gate,
and no qualification change.

Before moving any files the transition verifies every indexed terminal
receipt and reconstructs its publishable case using the existing
posthoc evidence and pinned input bindings. It seals the case snapshot
and archive index by SHA-256, preserving all original receipt bytes,
attempts, outputs, results, diagnostics, handoff and registry snapshots.
Missing or ambiguous evidence blocks replacement. If a published case
cannot be reconstructed exactly (including complex legacy retry
history), the transition refuses publication instead of dropping it.
The existing interruption-recovery plan controls the move and registry
commit pointer.

Publication first validates the archived snapshot and each original
receipt against its index. All prior public cases and active report
cells must agree with their original image. On a report carrying the
uncovered score revision, the primary score is a different metric, so
the preserved `covered_alignment_score` diagnostic is compared with the
archived covered score instead; every archived diagnostic must still
survive verbatim, and only additive migration fields are allowed. The
old image's cases move to `previous_versions`, while its current
comparison cells and joined per-tool evidence become unmeasured; new
image measurements are admitted only under their own
source/adapter/image pins. This explicit version change can lower the
active-version completed count without deleting any past observations.
The previous image table under Assembler builds shows its case outcomes,
scores, runtimes, failures and actual image IDs when recorded; the
complete public evidence remains available via the JSON asset.

This is for an explicitly reviewed scientific repair, not a means to
collect missing kernel metrics for already analyzed samples. Do not
promote an image or reset its active cohort solely for instrumentation.
Preserve the existing worker, resource policy, and all old receipts.
A measured-version switch must be rehearsed on a disposable copy and
deployed together with the compatible publisher, not just the scheduler.
