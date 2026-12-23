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
    IVANKA_GPG_SOCKETDIR=$(gpgconf --list-dirs socketdir 2>/dev/null || true)
    export IVANKA_GPG_SOCKETDIR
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
# Inside the user namespace we run as uid 0, which has no passwd entry, and
# OpenSSH refuses to run without one. Send git's GitHub ssh remotes over https
# instead; git then uses the user's own credential helper from $HOME/.gitconfig.
n=${GIT_CONFIG_COUNT:-0}
for prefix in git@github.com: ssh://git@github.com/; do
  export "GIT_CONFIG_KEY_$n=url.https://github.com/.insteadOf" "GIT_CONFIG_VALUE_$n=$prefix"
  n=$((n + 1))
done
export GIT_CONFIG_COUNT=$n
# GnuPG picks its socket directory by uid; as uid 0 it falls back to the home
# directory. Redirect files there lead it to the user's running agent and
# keyboxd (the user's own processes keep using their usual sockets).
gpghome=${GNUPGHOME:-${HOME:-}/.gnupg}
if [ -n "${IVANKA_GPG_SOCKETDIR:-}" ] && [ -d "$gpghome" ] && [ "$IVANKA_GPG_SOCKETDIR" != "$gpghome" ]; then
  for sock in S.gpg-agent S.keyboxd; do
    want=$(printf '%%Assuan%%\nsocket=%s/%s\n' "$IVANKA_GPG_SOCKETDIR" "$sock")
    if [ -S "$IVANKA_GPG_SOCKETDIR/$sock" ] && [ ! -S "$gpghome/$sock" ] && [ "$(cat "$gpghome/$sock" 2>/dev/null)" != "$want" ]; then
      printf '%s\n' "$want" > "$gpghome/$sock.tmp" && mv "$gpghome/$sock.tmp" "$gpghome/$sock"
    fi
  done
fi
exec "$@"
