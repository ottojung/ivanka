use super::{phase::block, probe, rc, HashSet};
#[cfg(any(
    feature = "dual-phase-branch-experiment",
    feature = "late-fork-append-experiment"
))]
mod extra;
#[cfg(feature = "late-fork-append-experiment")]
pub(super) use extra::collect_late;

pub(super) struct Fork {
    pub(super) seq: Vec<u8>,
    pub(super) blocked: HashSet<u32>,
    #[cfg(feature = "dual-phase-branch-experiment")]
    pub(super) sibling: Option<(Vec<u8>, HashSet<u32>)>,
}

/// Every credible fork retained during one primary walk: the first fork
/// plus any later forks an experiment chooses to grow separately.
#[derive(Default)]
pub(super) struct ForkSet {
    pub(super) first: Option<Fork>,
    pub(super) late: Vec<Fork>,
    #[cfg(feature = "late-fork-append-experiment")]
    pub(super) last_len: usize,
}

/// Build the alternative prefix and block every anchored read that carried a
/// different allele there. Reads anchored at this site are exactly the ones
/// that can be judged; reads starting later stay eligible.
pub(super) fn fork(seq: &[u8], proposal: &probe::Probe) -> Option<Fork> {
    let right = proposal.right_fork.as_ref().map(|f| {
        let mut alt = seq.to_vec();
        alt.extend_from_slice(&proposal.right[..f.at]);
        alt.push(f.base);
        (alt, block(proposal.right_refs(), f.at, f.base), f.support)
    });
    let left = proposal.left_fork.as_ref().map(|f| {
        let mut prefix = proposal.left_rc[..f.at].to_vec();
        prefix.push(f.base);
        let mut alt = rc(&prefix);
        alt.extend_from_slice(seq);
        (alt, block(proposal.left_refs(), f.at, f.base), f.support)
    });
    let (alt, blocked, _) = match (right, left) {
        (Some(a), Some(b)) if a.2 >= b.2 => a,
        (Some(_), Some(b)) => b,
        (a, b) => a.or(b)?,
    };
    #[cfg(feature = "dual-phase-branch-experiment")]
    let sibling = extra::sibling(seq, proposal);
    Some(Fork {
        seq: alt,
        blocked,
        #[cfg(feature = "dual-phase-branch-experiment")]
        sibling,
    })
}
