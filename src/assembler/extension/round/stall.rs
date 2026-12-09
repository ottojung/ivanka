use super::{probe, summarize};

pub(super) fn stalled(seq: &[u8], proposal: &probe::Probe) {
    if cfg!(debug_assertions) {
        let (right, _) = proposal.right_refs();
        let (left, _) = proposal.left_refs();
        eprintln!(
            "EXTENSION_STOP length={} right={}/{:?} left={}/{:?}",
            seq.len(),
            right.len(),
            summarize(right),
            left.len(),
            summarize(left)
        );
    }
}
