#!/bin/sh
# Launch the neutral publisher supervisor with cycle attribution enabled.
#
# The deployment owns the publication environment (registry pins, caches and
# staging root) and the branch-service checkout. This launcher adds only the
# three observation inputs, so a cycle killed by the kernel records its
# terminating signal, the memory cgroup delta and the stage named by the last
# publisher log line. Explicit arguments such as --once are forwarded to the
# supervisor unchanged.
set -eu
: "${IVANKA_PUBLISHER_STAGE:?missing publisher staging root}"
: "${IVANKA_PUBLISHER_SCRIPT:?missing publisher cycle script}"
: "${IVANKA_PUBLISHER_STATUS:?missing publisher status path}"
: "${IVANKA_PUBLISHER_MEMORY_CGROUP:?missing publisher memory cgroup}"
: "${IVANKA_PUBLISHER_LOG:?missing publisher log path}"

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=${IVANKA_PUBLISHER_PYTHON:-python3}
supervisor=${IVANKA_PUBLISHER_BRANCH_SERVICE:-"$here/neutral_bench_publish_branch_service.py"}

exec "$python" "$supervisor" \
    --script "$IVANKA_PUBLISHER_SCRIPT" \
    --stage-parent "$IVANKA_PUBLISHER_STAGE" \
    --status "$IVANKA_PUBLISHER_STATUS" \
    --memory-cgroup "$IVANKA_PUBLISHER_MEMORY_CGROUP" \
    --publisher-log "$IVANKA_PUBLISHER_LOG" \
    "$@"
