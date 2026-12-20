# Optional operational capacity telemetry

The existing read-only benchmark liveness observer accepts
`--storage-path /workspace` to add one filesystem observation to each
status document. This option is disabled by default and belongs exclusively
to the independent observer, never a runner, image build, scheduler,
admission, retry, or worker decision.

Report total, allocated, free and available bytes separately using the
filesystem fragment size. Free-but-not-available bytes can include reserved
or privileged blocks; they are not assumed to be reclaimable. Report inode
counts when the filesystem provides them. Compare consecutive available-byte
observations only on the same device with the same capacity and fragment
size and a strictly increasing observation timestamp. Deltas describe total
filesystem activity, not attribution to an individual worker.

There is no minimum-space threshold, no new gate, no projected exhaustion
decision, and no automatic remediation. A query failure or invalid count
is explicitly unavailable; it does not change the read-metric backlog
signal or imply a benchmark failure. Zero available bytes remains a valid
observation without an admission action. See Intent 018.

The observer writes its status using a fresh same-directory temporary,
complete JSON, fsync and atomic replacement. Existing status permissions
are retained; a first status file is owner-only. Failure before replacement
leaves the prior complete status intact and the owned temporary is cleaned.
A failed status write emits a bounded `OBSERVER_STATUS_WRITE_FAILED` marker
with epoch, exception class and errno; a one-shot invocation exits
unsuccessfully, while the service loop waits for its next ordinary
observation interval. A failure after replacement (directory fsync)
does not claim the old file survived or the new status is durable.
No change to worker service control or benchmark evidence retention.

## Version collection

Optionally pass `--version-collection-path` with the version registry's
`collection-status.json`. The observer reports the most recent completed
cycle's request, verified, error and blocked counts, and the age of the
atomic status file. A blocked request has no ready record yet; an error
with a previously ready record does not mean that record was deleted or
invalidated. Warnings distinguish unavailable status, a status older than
15 minutes, and blocked requests. Per-request reasons stay in the collector
status file. These observations never change worker admission, publication
or qualification.
The observer also distinguishes retained-ready errors from requests with
no ready record. A separate high-water count and clock for requests with
ready records warn when blocked requests remain but fresh completed
collection cycles have not increased ready coverage for 15 minutes.
A new blocked request, repeated status writes or a restored lower count
do not reset that clock. This is a count of ready request records, not
a count of validated individual measurements.
The collector's private status also includes exact error totals by processing
stage (request, manifest, adapter, validation, ready read, merge, ready write),
partitioned by whether a ready file already exists. A separately bounded
`blocked_errors` map keeps current blockers visible when the general
error sample fills. A stage count or an existing ready file is not a new
validation result. Keep the per-request error details private.


## Optional cgroup memory observation

Pass `--memory-cgroup /sys/fs/cgroup` (or the intended cgroup v2 directory)
to record the current memory charge, configured limit (null for unlimited),
and hierarchical memory.events counters. Deltas are computed only across
advancing observations of the same directory identity with nondecreasing
counters. A reset, unavailable observation, or change in identity breaks
the comparison. A positive oom_kill delta adds cgroup_oom_kills_observed;
it does not attribute a kill to any particular benchmark or process.
This telemetry neither changes admission nor terminates workloads.

## Publisher cycle status

Optionally pass `--publisher-cycle-status` with the supervisor's
`publisher-cycle-status.json` (`ivanka.publisher-cycle-status.v1`). Each
record is one completed publication cycle with its return code,
terminating signal, cgroup `oom_kill` delta and the last publisher log
marker. The observer reports the latest cycle, the consecutive failure
and SIGKILL streaks, and the OOM kills retained in the bounded history.

Warnings distinguish an unreadable status, a status older than the
publication threshold, a latest cycle killed with positive OOM
attribution, a latest cycle killed without readable attribution, and a
non-signal failure. Both shell-encoded and direct subprocess signal
statuses are retained. OOM deltas require the same cgroup directory
device/inode; a positive delta is coincident evidence, not a proof that
the publisher was the kernel's selected victim. Malformed prior status
JSON cannot prevent a new cycle from recording its outcome.
A supervisor process can stay alive while every
cycle it launches is killed; these observations make that difference
visible instead of reporting only an unchanged signed snapshot. They are
telemetry only and never admit, retry, stop or reclassify a workload.

## PX supervisor cycle status

Optionally pass `--px-supervisor-status` with the PX supervisor's
`state/supervisor-status.json` (`ivanka.px.supervisor-status.v1`). Each
document is one supervisor cycle: its cycle status, remaining arms, the
deferred arms with their bounded refusal reason, blocked arms and startup
safety gates that were refused rather than retired.

The receipt index proves durable progress but not why an arm made none:
a safety-deferred retry, a blocked arm and an idle complete roster all
leave it unchanged. When a fresh document explains an unchanged index,
the observer replaces the generic `px_no_observed_progress` with
`px_safety_deferred_backlog` (deferred or blocked arms) or
`px_complete_roster_idle` (idle with every cohort fully indexed). A
stale, malformed, oversized or future-dated document, an empty row, or a
status that does not explain the state keeps the generic warning. The
observer only reads the document; it never dispatches, retries or stops
an arm, and the supervisor treats a failed status write as advisory.

## Optional peer mount-view observation

Pass `--mount-view-pidfile /run/user/1001/libpod/tmp/pause.pid` together with
`--storage-path /workspace` to compare the workspace's device/inode in the
ordinary observer and the persistent rootless Podman process. The observer
uses read-only procfs metadata; it does not enter the namespace or change
mounts. A verified difference produces `peer_mount_view_mismatch`.
An absent, malformed, inaccessible or changing peer produces
`peer_mount_view_unavailable`, not an asserted mismatch. A match does not
prove the entire store is writable or the watchdog ready. No worker control,
new resource gate, or automatic mount repair follows from these observations.

The publisher marks the beginning of a locked publication cycle with
`NEUTRAL_PUBLICATION_BEGIN`. The observer discards incomplete marker
associations at that boundary or at `NEUTRAL_PUBLICATION_RETRY`, while
retaining any earlier completed verification and its associated counts.
An incomplete or failed cycle must not attach a later verification time
or metrics report to an older pending snapshot.
