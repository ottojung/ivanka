#!/bin/sh
# Host-side historical evidence replay ONLY. Never launch benchmark arms here.
# podman unshare alone joins a persistent mount namespace shared by other
# rootless Podman calls. Clone it before the caller can mount anything.
set -eu
if [ "$#" -eq 0 ]; then
    echo "usage: $0 COMMAND [ARG ...]" >&2
    exit 2
fi
workspace=$(stat -c '%d:%i' /workspace)
host_ns=$(readlink /proc/self/ns/mnt)
child='
    workspace=$1; host_ns=$2; shared_ns=$3; shift 3
    actual=$(readlink /proc/self/ns/mnt)
    if [ "$actual" = "$host_ns" ] || [ "$actual" = "$shared_ns" ] ||
       [ "$(stat -c "%d:%i" /workspace)" != "$workspace" ]; then
        echo "historical replay refused: mount namespace or workspace identity" >&2
        exit 2
    fi
    exec "$@"
'
exec podman unshare sh -eu -c '
    workspace=$1; host_ns=$2; child=$3; shift 3
    if [ "$(stat -c "%d:%i" /workspace)" != "$workspace" ]; then
        echo "historical replay refused: shared Podman workspace differs from host" >&2
        exit 2
    fi
    shared_ns=$(readlink /proc/self/ns/mnt)
    exec unshare --mount --propagation private -- sh -eu -c "$child" sh         "$workspace" "$host_ns" "$shared_ns" "$@"
' sh "$workspace" "$host_ns" "$child" "$@"
