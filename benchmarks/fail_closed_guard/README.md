# Fail-closed userspace resource guard (prospective)

The OCI `--cpus=2` / `--memory=4GB` settings are configured but not
kernel-enforced on this host (rootless Podman/cgroupfs, no delegated cgroup).
This package replaces bare-PID sampling/signalling with:

- `proc.snapshot()` — real `/proc` table; unavailable RSS is `None`, never 0.
  Each field is read independently, so an unreadable `status` keeps the child's
  `ppid`/`starttime`/`pid_ns` (structural identity) and `tree.rss_bytes()` fails
  closed instead of silently dropping that child from the RSS sum.
- `identity` — bind `(starttime, pid_ns, cmdline_sha)`, require exactly one live
  match every sample; PID reuse or ambiguity fails closed.
- `tree` — membership = same PID namespace UNION PPID descendants, so an orphan
  reparented to the namespace init stays in the measured tree.
- `binding` — exact CID read from the PX cidfile, verified by `podman inspect`
  against `{{.Id}} {{.State.Pid}}` (read-only); never a bare PID.
- `teardown.stop_cid()` — `podman rm -f <cid>` with before/after `podman ps -a`
  proof. No `os.kill` on a container PID.
- `watch.watch_bound()` — sampled RSS watcher, fail closed on identity loss,
  unreadable snapshot, wall limit, disk measurement failure or RSS breach.
  `disk_path`/`disk_reserve_bytes` wire `disk.check_reserve()` into every sample
  (shortfall or unreadable disk is a terminal failure with teardown); teardown
  proof shape is validated on all exits and teardown faults come back as
  `GuardExceeded` carrying `teardown_error`/evidence.
- `build` — separate launcher-tree identity for builds (no CID); terminates via
  the exact launcher process group with proof.
- `p1_helper` — prospective P1 wrapper; not imported by the live controller.
- `lease` — durable append-only worker-lease/CID journal. Ownership is recorded
  before spawn and closed only after teardown proof; startup reconciliation is
  read-only with respect to containers and refuses admission while any prior
  owned container, process group or ambiguous identity is still alive. Actual
  teardown stays with the owning worker or operator, never with the guard.
  A foreign release (wrong owner or wrong CID) never closes a lease, so a dead
  controller's lease stays open and admission keeps failing closed.
- `stop.retire_stop()` — only the active lease owner may unlink a STOP sentinel,
  and only with a valid exact-CID fresh-absence proof.
- `terminal` — one durable terminal record per unique owner-bound STOP
  reservation (nonce + exact STOP digest + immutable outcome). Producers
  integrate through the CLI `arm`/`finish` (or the same in-process API);
  the one shared consumer (persistent PX supervisor at a natural boundary,
  or the tracked s6 STOP-wait branch) inspects only the current pointer and
  returns immediately when STOP is absent. It retires an idle STOP only after
  re-reading the pointer, record, prior audit, exact owner bytes, STOP file
  identity (dev/inode/ctime) and CURRENT lease journal under the existing
  worker lock. Stale/malformed historical records never block peers; a
  same-owner legacy STOP with no current terminal record, or a recreated
  same-owner STOP with identical bytes but a different file instance, is not
  auto-retired. Recovery writes a 0600 backup and one append-only audit. No
  second scheduler, no new gate, no live mutation.
  Each reservation has a bounded lifetime (`arm --max-seconds`, default 6 h,
  60 s..7 days; legacy records expire at `armed_at` + 6 h): an expired
  reservation that never got an outcome (its producer died) is completed as
  `failure`/`expired_without_outcome` and retired through the same checks.
  A STOP whose bytes and current pointer match but whose dev/inode/ctime
  changed because the folder was moved or copied is the same reservation
  (audit marks `stop_identity_moved: true`), unless that nonce was already
  retired. `scripts/core_parallel_campaign.py` calls `consume_all` before
  every grant and while it waits, so a consumer always runs before
  measurements; a refusal is only logged.
- `disk.check_reserve()` — fail-closed independent filesystem reserve check.
- `p1_harness.run_prospective()` — prospective P1 lifecycle: owner-bound STOP,
  durable lease + unique pinned cidfile, exclusive lock, watchdog
  identity/namespace readiness, absolute wall deadline and disk reserve are
  ALL verified BEFORE the caller's spawn; the exact CID
  from that cidfile is then bound to the SAME lease, watched with disk reserve,
  and followed by exact-CID teardown proof and owner-only STOP retirement.
  No foreign container name is accepted. Source-only: the adapter never starts
  a container or takes the PX lock itself.

Success is reported only after the bound monitor has stopped and proven removal
of the exact resource. The advisory `.global-worker.lock` protects a live
launcher; the durable lease covers the crash window between spawn and teardown.
Every record states `enforcement: userspace_observed`,
`kernel_enforcement: false`. Nothing here permits a hard-cap claim or changes
frozen MiCall, images, original evidence, acceptance thresholds or live jobs.
Deployment awaits Curtis's between-arm lock release and owner review.
