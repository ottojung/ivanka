use super::{rc, Fork};

/// A thin end whose next bases the contig already holds has run round a
/// repeat, so it stops there. In a 500-pair HIV mixture the reads of one
/// long terminal repeat carried the other's end on into the genome again
/// (a 0.86 case fell to 0.65). In a genome whose own ends repeat, an end
/// keeps at most about a round of the second repeat copy and loses the
/// rest. A cleared end drops its fork
/// too: a fork into an empty extension has nothing to phase.
pub(super) type End = (Vec<u8>, Option<Fork>);

pub(super) fn drop_held(seq: &[u8], right: &mut End, left_rc: &mut End) {
    let held = |next: &[u8]| next.len() >= 20 && seq.windows(next.len()).any(|w| w == next);
    if held(&right.0[..right.0.len().min(31)]) {
        right.0.clear();
        right.1 = None;
    }
    if held(&rc(&left_rc.0[..left_rc.0.len().min(31)])) {
        left_rc.0.clear();
        left_rc.1 = None;
    }
}

#[cfg(test)]
#[path = "wrap_tests.rs"]
mod tests;
