use super::branch::Fork;
use super::path::{grow, Walk};
use super::Reads;

pub(crate) struct Extension {
    pub(crate) seq: Vec<u8>,
    pub(crate) support: usize,
    pub(crate) alternate: Option<(Vec<u8>, usize)>,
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
        placed,
    } = grow(seq, reads, min_cov, min_ratio, None, None);
    let branch = |f: Fork| {
        grow(
            f.seq,
            reads,
            min_cov,
            min_ratio,
            Some(f.blocked),
            Some(&placed),
        )
    };
    let alternate = fork.map(|f| {
        let alt = branch(f);
        (alt.seq, alt.support)
    });
    let mut late_alternates = Vec::new();
    for f in late_forks {
        let alt = branch(f);
        eprintln!("IVANKA_LATE_ALTERNATE len={}", alt.seq.len());
        late_alternates.push((alt.seq, alt.support));
    }
    Extension {
        seq,
        support,
        alternate,
        late_alternates,
    }
}
