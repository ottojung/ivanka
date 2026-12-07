// Pure observability gate for unattended PX/publication liveness.
// Never queries free space (Intent 018), never stops arms, never retries.
pub(crate) const RECEIPT_STALL_THRESHOLD_SECS: u64 = 3600;

pub(crate) fn is_receipt_stalled(unchanged_secs: u64) -> bool {
    // Inclusive limit, matching the operator observer's stale-age check.
    unchanged_secs >= RECEIPT_STALL_THRESHOLD_SECS
}

pub(crate) fn snapshot_progressed(before: &str, after: &str) -> bool {
    before != after
}

pub(crate) fn safe_recovery_admitted(
    supervisor_up: bool,
    active_arm: bool,
    has_grant: bool,
) -> bool {
    !supervisor_up && !active_arm && has_grant
}

pub(crate) fn attention_needed(queued: u64, cached_awaiting: u64, is_io_error: bool) -> bool {
    queued > 0 || cached_awaiting > 0 || is_io_error
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stall_below_threshold_is_live() {
        assert!(!is_receipt_stalled(3599));
    }
    #[test]
    fn stall_at_or_above_threshold_is_stalled() {
        assert!(is_receipt_stalled(3600));
        assert!(is_receipt_stalled(3601));
        assert!(is_receipt_stalled(38957));
    }
    #[test]
    fn snapshot_delta_detection() {
        assert!(snapshot_progressed("8413ac0", "bca544a"));
        assert!(!snapshot_progressed("8413ac0", "8413ac0"));
    }
    #[test]
    fn recovery_never_admits_live_arm() {
        assert!(!safe_recovery_admitted(true, true, true));
        assert!(!safe_recovery_admitted(true, false, true));
        assert!(!safe_recovery_admitted(false, true, true));
        assert!(!safe_recovery_admitted(false, false, false));
        assert!(safe_recovery_admitted(false, false, true));
    }
    #[test]
    fn backlog_or_io_needs_attention() {
        assert!(attention_needed(2, 0, false) && attention_needed(11, 0, false)); // cb31904 queued 11
        assert!(attention_needed(0, 5, false) && attention_needed(0, 0, true));
        assert!(!attention_needed(0, 0, false)); // d56a4d99 drained
    }
}
