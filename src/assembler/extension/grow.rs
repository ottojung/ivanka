use super::path::{grow, Walk};
use super::Reads;

pub(crate) struct Extension {
    pub(crate) seq: Vec<u8>,
    pub(crate) support: usize,
    pub(crate) alternate: Option<(Vec<u8>, usize)>,
    #[cfg(feature = "dual-phase-branch-experiment")]
    pub(crate) sibling: Option<(Vec<u8>, usize)>,
    pub(crate) late_alternates: Vec<(Vec<u8>, usize)>,
}

/// Also grow one phase-preserving alternative. The branch inherits the reads
/// that matched its first allele, so later heterozygous sites keep that
/// haplotype instead of collapsing back to the majority.
pub(crate) fn extend_forked(
    seq: Vec<u8>,
    reads: &Reads,
    min_cov: usize,
    min_ratio: usize,
) -> Extension {
    let Walk {
        seq,
        fork,
        late_forks,
        support,
    } = grow(seq, reads, min_cov, min_ratio, None);
    let advance = |seq, blocked| grow(seq, reads, min_cov, min_ratio, Some(blocked));
    let alternate = fork.as_ref().map(|f| {
        let alt = advance(f.seq.clone(), f.blocked.clone());
        (alt.seq, alt.support)
    });
    #[cfg(feature = "dual-phase-branch-experiment")]
    let sibling = fork.as_ref().and_then(|f| {
        let (seq, blocked) = f.sibling.as_ref()?;
        let sib = advance(seq.clone(), blocked.clone());
        eprintln!("IVANKA_DUAL_BRANCH len={}", sib.seq.len());
        Some((sib.seq, sib.support))
    });
    let mut late_alternates = Vec::new();
    for f in late_forks {
        let alt: Walk = grow(f.seq, reads, min_cov, min_ratio, Some(f.blocked));
        eprintln!("IVANKA_LATE_ALTERNATE len={}", alt.seq.len());
        late_alternates.push((alt.seq, alt.support));
    }
    Extension {
        seq,
        support,
        alternate,
        #[cfg(feature = "dual-phase-branch-experiment")]
        sibling,
        late_alternates,
    }
}
