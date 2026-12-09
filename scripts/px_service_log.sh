#!/bin/sh
# Timestamped, reason-coded, rate-limited logging for PX s6 service scripts.
#
# Source this from a POSIX shell run script. Every emitted line carries a UTC
# timestamp and a stable reason code, so an append-only service log can be
# reconstructed without inferring time from message order. Repeated identical
# states are summarized instead of re-printed on every poll, which keeps a
# bounded pause or barrier wait from flooding the log.
#
# Override PX_LOG_REPEAT_SECONDS to change the summary interval.

PX_LOG_REPEAT_SECONDS="${PX_LOG_REPEAT_SECONDS:-300}"
_px_log_reason=
_px_log_epoch=0
_px_log_suppressed=0


px_log_utc() {
    date -u +%Y-%m-%dT%H:%M:%SZ
}


px_log_epoch() {
    date -u +%s
}


# px_log <reason-code> [detail...]
px_log() {
    _px_log_code=$1
    shift
    printf '%s px_service %s %s\n' "$(px_log_utc)" "$_px_log_code" "$*" >&2
}


# px_log_state <reason-code> [detail...]
# Emit immediately on a reason change, otherwise at most once per interval.
px_log_state() {
    _px_log_code=$1
    shift
    _px_log_now=$(px_log_epoch)
    if [ "$_px_log_code" = "$_px_log_reason" ] && \
       [ $((_px_log_now - _px_log_epoch)) -lt "$PX_LOG_REPEAT_SECONDS" ]; then
        _px_log_suppressed=$((_px_log_suppressed + 1))
        return 0
    fi
    if [ "$_px_log_code" = "$_px_log_reason" ] && [ "$_px_log_suppressed" -gt 0 ]; then
        px_log "$_px_log_code" "$* repeats=$_px_log_suppressed"
    else
        px_log "$_px_log_code" "$*"
    fi
    _px_log_reason=$_px_log_code
    _px_log_epoch=$_px_log_now
    _px_log_suppressed=0
}


# px_age_seconds <path>: whole seconds since the path's last modification.
px_age_seconds() {
    [ -e "$1" ] || { echo unknown; return 0; }
    _px_log_mtime=$(date -u -r "$1" +%s 2>/dev/null) || { echo unknown; return 0; }
    _px_log_now=$(px_log_epoch)
    echo $((_px_log_now - _px_log_mtime))
}


# px_mtime_utc <path>: UTC timestamp of the path's last modification.
px_mtime_utc() {
    [ -e "$1" ] || { echo unknown; return 0; }
    date -u -r "$1" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || echo unknown
}
