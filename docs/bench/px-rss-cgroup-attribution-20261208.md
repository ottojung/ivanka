# Exact cgroup evidence for PX RSS limits (2026-12-08)

## Finding

Ray's 19 terminal `observed_rss_limit` receipts separate into two classes
when the same arm's per-attempt cgroup record is compared with the legacy
host-tree guard journal:

| class | arms | cgroup `memory.peak` | `memory.events` | legacy host-tree RSS |
|---|---|---|---|---|
| genuine | PX-R120, R124, R125, R126 | 3,999,997,952 (the page-aligned 4 GB ceiling) | `max` 611-1429, `oom_kill` 1/0/1/1 | not recorded |
| overcounted | 15 synthetic arms (H051, H067, H076, H080, H082, H089, H109, H115, H121, H125, H135, H138, H139, H141, H165) | 432,570,368-720,109,568 | `max` 0, `oom_kill` 0 | 3,701,465,088-3,728,142,336 |

The host-tree sum counts a shared page once per process, so it exceeded the
container's charged memory by 5.1-8.7x. Every overcounted event is in the
legacy journal, whose last write is 2026-12-03T22:20:53Z; no legacy guard
process is running. The physical arms reached the kernel ceiling and are
genuine limit observations. The four physical arms carry no legacy
`resource_stop_observation`: their reason came from the bound watcher itself.

## Change

- `fail_closed_guard/legacy_resource.py`: a legacy journal event is accepted
  only when the exact per-attempt cgroup record corroborates it
  (`memory.peak` at or above the guard soft trip, or non-zero kernel
  `max`/`oom_kill` counters) and the journal was written no earlier than the
  arm's lease start. An absent or malformed kernel record is no proof, never a
  zero. A stale journal can no longer classify an arm.
- `kernel_accounting/usage.memory()`: read the live cgroup high-water mark and
  event counters without inventing values for unreadable files.
- `fail_closed_guard/watch.watch_bound(limit_evidence=...)`: when an exact
  kernel source is supplied, its `reached` result replaces the host-tree
  estimate for RSS admission. A host-tree overcount can no longer stop an arm
  the cgroup proves is below its ceiling, while the kernel's own limit
  counters still fail a genuine limit. The evidence travels with the guard
  result.
- `assembler_bench/exploratory_runtime/monitor._cgroup_limit_evidence()`:
  supply that exact source for profiled pilots from the dedicated
  per-attempt cgroup; unprofiled legacy pilots keep the existing sampler.

## Non-goals

No immutable receipt is rewritten, no historical arm is retried, no registry,
launcher, service, image or MiCall state is changed, and nothing is deployed.
The four physical Ray overruns remain a feasibility finding.

## PX-R122 reconciliation

`ray-1796542842410098785` is a documented hole, not a swallowed error. Its
launcher reports `watchdog_evidence_unreadable` (watchdog journal unreadable)
with `exit_code` 143 and `pilot_cleanup: null`; cleanup failed because
`podman info` exited 125 while the storage database was unwritable
(`database or disk is full`, 2026-12-06T08:06:31Z). The durable lease was then
reconciled `proven_absent` for the exact CID
`aa7d1f735eb1c48cac11cfb480c9c812bbcd1489c909f151558739b2ffc5554b`, and that
CID is absent from the store today. There is no orphan container, but the
immutable receipt cannot be corrected in place and retry preservation still
requires a launcher cleanup proof, so the arm remains blocked.
