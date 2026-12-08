#!/bin/sh
# s6 service run script for the PX cohort supervisor.
# Explicit opt-in requires the provisioned shared resource budget. Legacy
# operation stays exclusive. Both modes respect the maintenance barrier.
set -eu
PX_ROOT="${PX_ROOT:-/workspace/ivanka-exploratory-ten-20261121}"
PX_REGISTRY="${PX_REGISTRY:-/workspace/ivanka-px-batch-runner-20261123/benchmarks/assembler_bench/exploratory_candidates.json}"
PX_CODE="${PX_CODE:-/workspace/ivanka-px-batch-runner-20261123}"
LOCK="$PX_ROOT/.global-worker.lock"
STOP="$PX_ROOT/STOP"
CLAIM="$PX_ROOT/P1_BOUNDARY_CLAIM"
. "${PX_SERVICE_LOG_LIB:-$(dirname "$0")/px_service_log.sh}"
case "${PX_PARALLEL:-0}" in
    0) probe=-x; set -- ;;
    1) probe=-s; set -- --parallel ;;
    *) px_log px_service_invalid_parallel_setting "PX_PARALLEL=$PX_PARALLEL"; exit 1 ;;
esac
exec 9>"$LOCK"
while :; do
    if [ -f "$STOP" ]; then
        # Before waiting: retire a TERMINAL campaign reservation through the
        # same worker lock / zero-lease / exact-owner guard, so a failed
        # one-shot cannot leave an idle STOP blocking this service. A live
        # campaign is deferred, never preempted. No signal, no new gate.
        PYTHONPATH="$PX_CODE:$PX_CODE/benchmarks" python3 \
            -m fail_closed_guard.terminal consume --root "$PX_ROOT" \
            >/dev/null 2>&1 || true
        px_log_state px_service_waiting_stop "stop=$STOP retry_seconds=2"
        sleep 2
        continue
    fi
    if [ -e "$CLAIM" ]; then
        px_log_state px_service_waiting_maintenance_claim \
            "claim=$CLAIM mtime=$(px_mtime_utc "$CLAIM") age_seconds=$(px_age_seconds "$CLAIM") retry_seconds=2"
        sleep 2
        continue
    fi
    if flock "$probe" -n 9; then
        flock -u 9
        cd "$PX_ROOT"
        if PYTHONPATH="$PX_CODE:$PX_CODE/benchmarks" python3 \
            -m assembler_bench.px_execution \
            --registry "$PX_REGISTRY" --root "$PX_ROOT" --check-ready --check-admission "$@"; then
            px_log px_service_starting_supervisor "parallel=${PX_PARALLEL:-0}"
            PYTHONPATH="$PX_CODE:$PX_CODE/benchmarks" exec python3 \
                -m assembler_bench.px_execution \
                --registry "$PX_REGISTRY" --root "$PX_ROOT" \
                --supervise --armed "$@"
        fi
        px_log_state px_service_admission_not_ready "retry_seconds=5"
    else
        px_log_state px_service_maintenance_barrier_held "retry_seconds=5"
    fi
    sleep 5
done
