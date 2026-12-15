# Historical evidence replay isolation

When a retained receipt refers to an earlier absolute workspace path, prefer
the existing retained-evidence APIs. If an exact historical path view is
unavoidable, construct it only inside a new private mount namespace:

```sh
scripts/with_private_replay_namespace.sh bash /absolute/replay-script.sh arg1
```

Rootless `podman unshare` by itself does **not** create a private mount
namespace for each invocation. On the benchmark host it enters the persistent
namespace also used by normal Podman commands. A mount over `/workspace` there
can make the live image/run store inaccessible, including to the independent
watchdog. A cleanup trap in that shared namespace is not sufficient: setup
errors, concurrent replays and terminated processes can leave stacked mounts.

The wrapper first checks that the ordinary host and shared Podman view refer
to the same workspace device and inode. It then uses
`unshare --mount --propagation private` and verifies that the child namespace
is distinct from both earlier namespaces and still starts with the correct
workspace. It refuses rather than executing in an ambiguous view. Only then
does it exec the requested replay command. Child mounts are private and
normally disappear when the last process in that namespace exits; do not leave
background descendants. Treat historical backup sources as read-only. Do not
run live benchmark services, create execution grants or modify frozen inputs
in this helper. All usual scientific provenance rules remain applicable.

For an operator investigating a storage-readiness incident, compare the
ordinary host workspace device/inode with the rootless pause process's view
and inspect its mount table. Do not blindly unmount a shared namespace,
force-detach container mounts, change a watchdog marker or relabel interrupted
runs. Restore only a proven accidental backup overmount, then let the normal
watchdog and exact claim-recovery mechanisms reconcile the affected arms.
Verify graphroot, fresh watchdog readiness and new indexed receipts.

On 2026-12-15 the live rootless Podman view had two stacked read-only historical
backup mounts above the correct workspace. The independent watchdog withdrew
readiness with `inspection_unavailable`. Removing just the two confirmed
backup mounts restored the exact graphroot, after which the watchdog retired
three stale claims. The origin of the two individual mounts was not established.
