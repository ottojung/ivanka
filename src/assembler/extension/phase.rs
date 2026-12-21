use super::branch::ForkSet;
use super::probe::Probe;
use super::HashSet;

pub(super) fn block(view: (&[&[u8]], &[u32]), at: usize, keep: u8) -> HashSet<u32> {
    let mut blocked = HashSet::new();
    refine(&mut blocked, view, at, keep);
    blocked
}

/// Block anchored reads whose allele at `at` differs from the chosen one.
pub(super) fn refine(blocked: &mut HashSet<u32>, view: (&[&[u8]], &[u32]), at: usize, chosen: u8) {
    for (suffix, id) in view.0.iter().zip(view.1) {
        if suffix.get(at).is_some_and(|base| *base != chosen) {
            blocked.insert(*id);
        }
    }
}

/// Keep the branch phase: at each heterozygous site the consensus allele is
/// the branch allele, so anchored reads carrying another allele are blocked.
pub(super) fn track(blocked: &mut HashSet<u32>, proposal: &Probe) {
    if let Some(f) = &proposal.right_fork {
        refine(blocked, proposal.right_refs(), f.at, proposal.right[f.at]);
    }
    if let Some(f) = &proposal.left_fork {
        refine(blocked, proposal.left_refs(), f.at, proposal.left_rc[f.at]);
    }
}

/// Record the phase decision of one round: the branch inherits the allele it
/// forked on, while the primary path only remembers its first fork.
pub(super) fn decide(
    blocked: &mut Option<HashSet<u32>>,
    forked: &mut ForkSet,
    seq: &[u8],
    proposal: &Probe,
) {
    match blocked {
        Some(set) => track(set, proposal),
        None => {
            #[cfg(feature = "late-fork-append-experiment")]
            super::branch::collect_late(forked, seq, proposal);
            #[cfg(not(feature = "late-fork-append-experiment"))]
            if forked.first.is_none() {
                forked.first = super::branch::fork(seq, proposal);
            }
            #[cfg(feature = "phase-lock-primary-experiment")]
            super::path::lock(blocked, forked.first.as_ref().map(|f| &f.blocked));
        }
    }
}

/// Keep a later fork only when it is spaced at least 1000 nt beyond the last
/// retained fork snapshot; at most two later forks are kept per walk.
#[cfg(feature = "late-fork-append-experiment")]
pub(super) fn retain_late(forks: &mut ForkSet, f: super::branch::Fork) {
    if forks.late.len() < 2 && f.seq.len() >= forks.last_len + 1000 {
        forks.last_len = f.seq.len();
        forks.late.push(f);
    }
}
