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
#   ro=REL:/SOURCE                     (optional, repeatable: show the real
#                                       directory SOURCE, read-only, at
#                                       /workspace/REL; for inputs kept on
#                                       another disk, such as the backup)
#   rw=REL:/SOURCE                     (optional, repeatable: show the real
#                                       directory SOURCE, writable, at
#                                       /workspace/REL; for what must run on
#                                       the fast disk, such as the podman
#                                       image store. A missing SOURCE is an
#                                       error, never a silent fallback to the
#                                       copy under the root)
# IVANKA_STORAGE_FAST=REL[:REL...]       (optional: paths relative to the root,
#                                       which may be nested, that this one run
#                                       needs from the host's /workspace; both
#                                       directories must exist, else it fails)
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
    export IVANKA_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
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
bad_rel() {
  case "/$1/" in //|*/../*|*/./*|*//*) return 0 ;; esac
  return 1
}
sed -n 's/^ro=//p' "$CONF" | while IFS= read -r entry; do
  rel=${entry%%:*}; src=${entry#*:}
  if [ "$rel" = "$entry" ] || bad_rel "$rel"; then echo "storage_ns: bad ro entry $entry" >&2; exit 2; fi
  case "$src" in /*) ;; *) echo "storage_ns: ro source must be absolute: $entry" >&2; exit 2 ;; esac
  if [ ! -d "$src" ] || [ "$(readlink -f -- "$src")" != "$src" ]; then
    echo "storage_ns: ro source $src must be a real directory" >&2; exit 2
  fi
  if [ -L "/workspace/$rel" ]; then echo "storage_ns: /workspace/$rel is a link" >&2; exit 2; fi
  mkdir -p "/workspace/$rel"
  mount --bind "$src" "/workspace/$rel"
  mount -o remount,bind,ro "/workspace/$rel"
done || exit 2
sed -n 's/^rw=//p' "$CONF" | while IFS= read -r entry; do
  rel=${entry%%:*}; src=${entry#*:}
  if [ "$rel" = "$entry" ] || bad_rel "$rel"; then echo "storage_ns: bad rw entry $entry" >&2; exit 2; fi
  case "$src" in /*) ;; *) echo "storage_ns: rw source must be absolute: $entry" >&2; exit 2 ;; esac
  if [ ! -d "$src" ] || [ "$(readlink -f -- "$src")" != "$src" ]; then
    echo "storage_ns: rw source $src must be a real directory" >&2; exit 2
  fi
  if [ -L "/workspace/$rel" ]; then echo "storage_ns: /workspace/$rel is a link" >&2; exit 2; fi
  mkdir -p "/workspace/$rel"
  mount --bind "$src" "/workspace/$rel"
done || exit 2
old_ifs=$IFS; IFS=:
for rel in ${IVANKA_STORAGE_FAST:-}; do
  IFS=$old_ifs
  if bad_rel "$rel"; then echo "storage_ns: bad fast path $rel" >&2; exit 2; fi
  if [ ! -d "$host/$rel" ] || [ ! -d "/workspace/$rel" ] ||
     [ "$(readlink -f -- "$host/$rel")" != "$host/$rel" ]; then
    echo "storage_ns: fast path $rel needs a real directory on both sides" >&2; exit 2
  fi
  mount --bind "$host/$rel" "/workspace/$rel"
done
IFS=$old_ifs
# Inside the user namespace we run as uid 0, which has no passwd entry, and
# OpenSSH refuses to run without one. Send git's GitHub ssh remotes over https
# instead; git then uses the user's own credential helper from $HOME/.gitconfig.
n=${GIT_CONFIG_COUNT:-0}
for prefix in git@github.com: ssh://git@github.com/; do
  export "GIT_CONFIG_KEY_$n=url.https://github.com/.insteadOf" "GIT_CONFIG_VALUE_$n=$prefix"
  n=$((n + 1))
done
export GIT_CONFIG_COUNT=$n
# Programs that pick per-user runtime directories by uid (GnuPG's agent and
# keyboxd sockets, for one) look in /run/user/0 inside the namespace. Show the
# user's own runtime directory there too, in this namespace only.
if [ -n "${IVANKA_RUNTIME_DIR:-}" ] && [ -d "$IVANKA_RUNTIME_DIR" ] && [ "$IVANKA_RUNTIME_DIR" != /run/user/0 ]; then
  keep=/tmp/.ivanka-storage-ns-runtime
  mkdir -p "$keep"
  mount --bind "$IVANKA_RUNTIME_DIR" "$keep"
  mount -t tmpfs -o mode=755 tmpfs /run/user
  mkdir -p "$IVANKA_RUNTIME_DIR" /run/user/0
  mount --bind "$keep" "$IVANKA_RUNTIME_DIR"
  mount --bind "$keep" /run/user/0
fi
here=$(cd "$(dirname "$0")" && pwd)
if command -v python3 >/dev/null 2>&1; then
  exec python3 -I "$here/reap.py" "$@"
fi
exec "$@"
