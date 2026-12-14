use super::{block, probe, rc, Fork, ForkSet, HashSet};

/// Retain later credible forks, spaced by snapshot length, so the caller can
/// grow alternates whose first divergence is downstream of the first fork.
#[cfg(feature = "late-fork-append-experiment")]
pub(crate) fn collect_late(forks: &mut ForkSet, seq: &[u8], proposal: &probe::Probe) {
    if proposal.right_fork.is_none() && proposal.left_fork.is_none() {
        return;
    }
    let Some(f) = super::fork(seq, proposal) else {
        return;
    };
    if forks.first.is_none() {
        forks.last_len = f.seq.len();
        forks.first = Some(f);
        return;
    }
    super::super::phase::retain_late(forks, f);
}

/// Grow the complementary phase branch: the walk that keeps the consensus
/// allele at the fork and blocks reads carrying the minority one. Offering
/// both haplotypes to the variant pool is additive; the primary walk is
/// unchanged. The side choice mirrors the right-on-tie rule in `fork`.
#[cfg(feature = "dual-phase-branch-experiment")]
pub(super) fn sibling(seq: &[u8], proposal: &probe::Probe) -> Option<(Vec<u8>, HashSet<u32>)> {
    let right = proposal.right_fork.as_ref()?;
    if proposal
        .left_fork
        .as_ref()
        .is_some_and(|l| l.support > right.support)
    {
        left(seq, proposal)
    } else {
        right_side(seq, proposal)
    }
}

#[cfg(feature = "dual-phase-branch-experiment")]
fn right_side(seq: &[u8], proposal: &probe::Probe) -> Option<(Vec<u8>, HashSet<u32>)> {
    let f = proposal.right_fork.as_ref()?;
    let mut sib = seq.to_vec();
    sib.extend_from_slice(&proposal.right[..=f.at]);
    Some((
        sib,
        block(proposal.right_refs(), f.at, proposal.right[f.at]),
    ))
}

#[cfg(feature = "dual-phase-branch-experiment")]
fn left(seq: &[u8], proposal: &probe::Probe) -> Option<(Vec<u8>, HashSet<u32>)> {
    let f = proposal.left_fork.as_ref()?;
    let prefix = proposal.left_rc[..=f.at].to_vec();
    let mut sib = rc(&prefix);
    sib.extend_from_slice(seq);
    Some((
        sib,
        block(proposal.left_refs(), f.at, proposal.left_rc[f.at]),
    ))
}
