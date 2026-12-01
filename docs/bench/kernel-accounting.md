# Prospective per-attempt Linux kernel resource accounting

Founder request, 2026-11-30: collect the improved metrics on every
newly executed sample, for all assemblers including MiCall remap. Never
rerun an already analyzed sample merely to obtain these measurements.
Keep wall time, existing sampled RSS, guards, reuse, inputs, images,
scoring and existing decision rules unchanged.

## Execution contract

On marceline-dev the private cgroup v2 hierarchy is delegated to the
ordinary user, under the Docker-owned 30 GiB limit. No privileged service
or MiCall change is needed. The common external collector creates a fresh
empty parent, opens one raw event per supported PMU/eligible CPU, and
passes that cgroup to Podman before starting any workload. Use
`--cgroups=no-conmon` so Podman's monitor is outside this accounting scope.
The normal Podman workload (including its setup and all descendants)
runs below this parent. It remains available for high-water-mark and
counter readback after Podman removes its container. Remove only the
collector's own empty parent; never terminate a workload to get metrics.

All 32 CPUs on the Intel hybrid host are covered independently. Sum
unscaled counts only when the complete eligible CPU set is recorded and
all enabled/running times match. The primary userspace instruction
event is pinned; secondary counters may be unavailable. No silent
extrapolation or substitution of zero for unavailable counters.
Cgroup metrics are independent of PMU availability.

The versioned `kernel_accounting` record carries:
- raw userspace/kernel retired instructions, cycles, cache misses,
  branch misses, counter coverage, CPU model and kernel version;
- kernel memory high-water mark (charged RAM including file cache and
  kernel memory, not RSS), swap high-water mark, peak task count;
- CPU time, memory accounting and fault/OOM statistics, I/O by device,
  cumulative pressure stalls; topmost reported block-device aggregate
  excludes known lower reported layers rather than summing stacked
  counters as if they were independent physical traffic.

A completed cgroup observation does not establish biological success.
Failed or interrupted sample attempts retain actual measurements and
explicit availability; incomplete work is not ranked against successful
work on the public resource metrics. Public numeric extraction
re-derives PMU totals from raw rows and uses separate `kernel_*` metric
names. Legacy receipts lack the field; their missing metrics stay
missing, not zero. No retroactive rewriting or reexecution.

## Verification

A disposable, network-isolated rootless Podman rootfs (not a biological
sample or benchmark store) on marceline-dev verified positive valid
counts and memory peaks on both successful and nonzero exit. The
detached create/start/wait/logs/rm lifecycle also preserved the parent
high-water mark. Unprivileged cgroup delegation and both hybrid PMUs
were independently tested after the host restart. CI uses hermetic tests
for coverage/missingness, immutable historical receipts and additive
publication; no special privileges are required to run CI.

## Inspecting failed PX attempts

The complete kernel observation of a terminal failed PX attempt is
available separately in that sample's inspection dialog. The source
is the index-bound receipt, reconciled with its resource sidecar; the
public field carries the canonical accounting record digest and
validated numeric readings. It is not part of the comparable diagnostic
mapping and does not enter totals, rankings or dominance calculations.
Existing public case fields remain identical; the additive field may
be derived from an already preserved raw receipt without reexecuting
the sample. Historical missing or incomplete kernel observations
remain absent. An authorized successful retry preserves its failed
predecessor as prior evidence rather than labeling incomplete work
as a successful measurement.

## Preparing a repaired PX image for a measured version transition

A guarded diagnostic pilot is not itself a cohort result. Once both
physical and synthetic pilot executions succeeded, the operator can
prepare a replacement registry with
`python -m assembler_bench.px_candidate_admission` (see its help).
The command verifies the original frozen read pair, exact final MAX and
timer hashes, raw runner receipt and log, kernel accounting, exact CID
teardown and released lease. It reconstructs the original guarded argv
using the Podman creation event's random container name (or the
explicitly supplied name), the original launcher source's pinned timer,
and the recorded input/output/image identity. The runner's immutable
argv digest must match; a mutable image tag is never evidence.

Use `--verify-only synthetic` or `--verify-only physical` to validate a
single pilot without writing anything. The actual two-pilot preparation
requires the coordinator's existing STOP owner and writes only a new
pilot receipt and a staged replacement registry. It preserves all
unrelated current candidate rows. Activation remains a separate
`px_version_archive --archive-measured-version` operation with its
existing exclusive lock, teardown checks and historical preservation.
No pilot or cohort sample is executed by the verifier.
