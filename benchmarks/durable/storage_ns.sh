#!/bin/sh
# Run a command with the benchmark storage root mounted at /workspace.
#
# Benchmark records pin evidence by absolute /workspace/... paths, and the
# services refuse any path that goes through a link (that refusal protects
# evidence against redirection, so it stays).  When the storage itself moves,
# this runner shows the configured root at /workspace inside a private mount
# namespace, so every record and every check keeps working, nothing is stored
# on the host's /workspace and no link is made.  Moving the storage again is a
# one-line change in the configuration file.
#
# Configuration: ${IVANKA_STORAGE_CONF:-$HOME/.config/ivanka/storage.conf}
#   root=/mnt/slow-drive/workspace     (required; a real directory)
#   fast=NAME                          (optional, repeatable: also mount the
#                                       host's /workspace/NAME over
#                                       /workspace/NAME when it exists, for
#                                       data that must sit on the fast disk)
# Usage: storage_ns.sh COMMAND [ARGS...]
#
# The namespace is the rootless-podman user namespace (podman unshare), so
# podman keeps working inside with the same stores and identities.
set -eu
CONF=${IVANKA_STORAGE_CONF:-$HOME/.config/ivanka/storage.conf}
if [ "${IVANKA_STORAGE_NS:-}" != 1 ]; then
  IVANKA_STORAGE_NS=1 IVANKA_STORAGE_CONF=$CONF exec podman unshare "$0" "$@"
fi
root=$(sed -n 's/^root=//p' "$CONF" | tail -1)
case "$root" in /*) ;; *) echo "storage_ns: no absolute root= in $CONF" >&2; exit 2 ;; esac
[ -d "$root" ] || { echo "storage_ns: root $root is not a directory" >&2; exit 2; }
if [ "$(readlink -f -- "$root")" != "$root" ]; then
  echo "storage_ns: root $root must not go through a link" >&2; exit 2
fi
host=${XDG_RUNTIME_DIR:-/run/user/$(stat -c %u "$CONF")}/ivanka-storage-ns-host
mkdir -p "$host"
mountpoint -q "$host" || mount --bind /workspace "$host"
mount --bind "$root" /workspace
for name in $(sed -n 's/^fast=//p' "$CONF"); do
  case "$name" in */*|.|..|"") echo "storage_ns: bad fast entry $name" >&2; exit 2 ;; esac
  if [ -d "$host/$name" ] && [ -d "/workspace/$name" ]; then
    mount --bind "$host/$name" "/workspace/$name"
  fi
done
exec "$@"
