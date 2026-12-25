use super::phase::block;
use super::{probe, rc, HashSet};

pub(super) struct Fork {
    pub(super) seq: Vec<u8>,
    pub(super) blocked: HashSet<u32>,
}

/// The credible fork retained during one primary walk: the first fork.
#[derive(Default)]
pub(super) struct ForkSet {
    pub(super) first: Option<Fork>,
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
    let (seq, blocked, _) = match (right, left) {
        (Some(a), Some(b)) if a.2 >= b.2 => a,
        (Some(_), Some(b)) => b,
        (a, b) => a.or(b)?,
    };
    Some(Fork { seq, blocked })
}
