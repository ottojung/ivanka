use super::branch::Fork;
use super::round::Round;
use super::{HashSet, Reads};

pub(super) struct Walk {
    pub(super) seq: Vec<u8>,
    pub(super) fork: Option<Fork>,
    pub(super) late_forks: Vec<Fork>,
    pub(super) support: usize,
}

pub(super) enum Step {
    Continue,
    Stop,
    Reject,
}

/// One greedy consensus walk. Without an inherited phase set, remember the
/// first credible alternative allele so the caller can grow it separately.
/// With one, the walk is the branch: reads contradicting it are blocked.
pub(super) fn grow(
    mut seq: Vec<u8>,
    reads: &Reads,
    min_cov: usize,
    min_ratio: usize,
    blocked: Option<HashSet<u32>>,
) -> Walk {
    let mut round = Round::new(blocked);
    for _ in 0..600 {
        match round.step(&mut seq, reads, min_cov, min_ratio) {
            Step::Continue => {}
            Step::Stop => break,
            Step::Reject => {
                return Walk {
                    seq: Vec::new(),
                    fork: None,
                    late_forks: Vec::new(),
                    support: 0,
                }
            }
        }
    }
    Walk {
        seq,
        fork: round.forked.first,
        late_forks: round.forked.late,
        support: round.supporting.len(),
    }
}

#[cfg(feature = "phase-lock-primary-experiment")]
pub(super) fn lock(blocked: &mut Option<HashSet<u32>>, first: Option<&HashSet<u32>>) {
    if blocked.is_none() {
        *blocked = first.cloned();
    }
}
