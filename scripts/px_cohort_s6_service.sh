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
case "${PX_PARALLEL:-0}" in
    0) probe=-x; set -- ;;
    1) probe=-s; set -- --parallel ;;
    *) echo "Invalid PX_PARALLEL setting" >&2; exit 1 ;;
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
        echo "PX STOP present; waiting for worker handoff" >&2
        sleep 2
        continue
    fi
    if [ -e "$PX_ROOT/P1_BOUNDARY_CLAIM" ]; then
        echo "PX maintenance claim present; waiting for worker handoff" >&2
        sleep 2
        continue
    fi
    if flock "$probe" -n 9; then
        flock -u 9
        cd "$PX_ROOT"
        if PYTHONPATH="$PX_CODE:$PX_CODE/benchmarks" python3 \
            -m assembler_bench.px_execution \
            --registry "$PX_REGISTRY" --root "$PX_ROOT" --check-ready --check-admission "$@"; then
            PYTHONPATH="$PX_CODE:$PX_CODE/benchmarks" exec python3 \
                -m assembler_bench.px_execution \
                --registry "$PX_REGISTRY" --root "$PX_ROOT" \
                --supervise --armed "$@"
        fi
        echo "PX images, handoffs, or admission not ready; retrying in 5s" >&2
    else
        echo "PX maintenance barrier held; retrying in 5s" >&2
    fi
    sleep 5
done
