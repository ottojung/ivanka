#!/bin/sh
# s6 run script for the permanent independent fail-closed watchdog.
#
# Source-only until an operator installs and arms it. It discovers active
# leases from the durable journal itself, never holds the PX/P1 worker lock,
# and writes only an append-only evidence journal. STOP requests a boundary
# between arms; live arms keep being monitored. It changes no Linux control
# group, grants no privilege and publishes no benchmark receipt. Podman is
# pinned to the project storage namespace and re-verified before any action.
set -eu

ROOT="${WATCHDOG_ROOT:-}"
CODE="${WATCHDOG_CODE:-}"
STORAGE_CONF="${WATCHDOG_STORAGE_CONF:-}"
GRAPHROOT="${WATCHDOG_GRAPHROOT:-}"
STOP="${WATCHDOG_STOP:-}"
. "${PX_SERVICE_LOG_LIB:-$(dirname "$0")/px_service_log.sh}"

if [ "${WATCHDOG_ARMED:-0}" != "1" ]; then
    px_log px_watchdog_not_armed "idle_seconds=60"
    sleep 60
    exit 0
fi

if [ -z "$ROOT" ] || [ -z "$CODE" ] || [ -z "$STORAGE_CONF" ] || \
   [ -z "$GRAPHROOT" ]; then
    px_log px_watchdog_pins_incomplete "idle_seconds=60"
    sleep 60
    exit 0
fi

# Dedicated advisory lock: never the PX/P1 exclusive worker lock.
exec 9>"$ROOT/.watchdog.lock"
if ! flock -n 9; then
    px_log px_watchdog_another_owner "root=$ROOT idle_seconds=60"
    sleep 60
    exit 0
fi

set --
set -- "$@" --root "$ROOT"
set -- "$@" --storage-conf "$STORAGE_CONF" --graphroot "$GRAPHROOT"
if [ -n "$STOP" ]; then
    set -- "$@" --stop "$STOP"
fi
# Founder Intent 018: available-space gating removed. Ignore stale env vars.
if [ -n "${WATCHDOG_RSS_LIMIT:-}" ]; then
    set -- "$@" --rss-limit "$WATCHDOG_RSS_LIMIT"
fi
if [ -n "${WATCHDOG_WALL_SECONDS:-}" ]; then
    set -- "$@" --wall-seconds "$WATCHDOG_WALL_SECONDS"
fi
if [ -n "${WATCHDOG_MAX_AGE:-}" ]; then
    set -- "$@" --max-age "$WATCHDOG_MAX_AGE"
fi

cd "$ROOT"
px_log px_watchdog_starting "root=$ROOT graphroot=$GRAPHROOT"
exec env PYTHONPATH="$CODE:$CODE/benchmarks" python3 \
    -m fail_closed_guard.watchdog_cli "$@"
