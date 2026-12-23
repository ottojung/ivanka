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
# It enters the rootless-podman user namespace (podman unshare), so podman
# keeps working inside with the same stores and identities, and then a new
# private mount namespace, so the mounts are seen only by this command and its
# children: never by other podman users on the machine.
set -eu
CONF=${IVANKA_STORAGE_CONF:-$HOME/.config/ivanka/storage.conf}
case "${IVANKA_STORAGE_NS:-}" in
  "")
    export IVANKA_STORAGE_CONF="$CONF"
    export IVANKA_STORAGE_HOST="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ivanka-storage-ns-host"
    IVANKA_STORAGE_NS=user exec podman unshare "$0" "$@" ;;
  user)
    IVANKA_STORAGE_NS=mount exec unshare --mount --propagation private "$0" "$@" ;;
  mount) ;;
  *) echo "storage_ns: bad IVANKA_STORAGE_NS" >&2; exit 2 ;;
esac
export IVANKA_STORAGE_NS=done
root=$(sed -n 's/^root=//p' "$CONF" | tail -1)
case "$root" in /*) ;; *) echo "storage_ns: no absolute root= in $CONF" >&2; exit 2 ;; esac
[ -d "$root" ] || { echo "storage_ns: root $root is not a directory" >&2; exit 2; }
if [ "$(readlink -f -- "$root")" != "$root" ]; then
  echo "storage_ns: root $root must not go through a link" >&2; exit 2
fi
host=$IVANKA_STORAGE_HOST
mkdir -p "$host"
mount --bind /workspace "$host"
mount --bind "$root" /workspace
for name in $(sed -n 's/^fast=//p' "$CONF"); do
  case "$name" in */*|.|..|"") echo "storage_ns: bad fast entry $name" >&2; exit 2 ;; esac
  if [ -d "$host/$name" ] && [ -d "/workspace/$name" ]; then
    mount --bind "$host/$name" "/workspace/$name"
  fi
done
# Inside the user namespace we run as uid 0, and OpenSSH looks for its keys in
# the passwd home of that uid, not in $HOME. Point git's ssh at the real ones.
if [ -z "${GIT_SSH_COMMAND:-}" ] && [ -d "${HOME:-}/.ssh" ]; then
  ssh="ssh -o UserKnownHostsFile=$HOME/.ssh/known_hosts"
  [ -f "$HOME/.ssh/config" ] && ssh="$ssh -F $HOME/.ssh/config"
  for key in "$HOME"/.ssh/id_ed25519 "$HOME"/.ssh/id_ecdsa "$HOME"/.ssh/id_rsa; do
    [ -f "$key" ] && ssh="$ssh -i $key"
  done
  export GIT_SSH_COMMAND="$ssh"
fi
exec "$@"
