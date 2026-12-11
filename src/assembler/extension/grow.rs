use super::path::{grow, Walk};
use super::Reads;

pub(crate) struct Extension {
    pub(crate) seq: Vec<u8>,
    pub(crate) support: usize,
    pub(crate) alternate: Option<(Vec<u8>, usize)>,
    pub(crate) late_alternates: Vec<(Vec<u8>, usize)>,
}

/// Grow a contig from the same paired reads until coverage, length, or
/// cycle constraints stop it. Supporting-read IDs are deduplicated across
/// extension rounds; they are not evidence of independent molecules.
pub(crate) fn extend(
    seq: Vec<u8>,
    reads: &Reads,
    min_cov: usize,
    min_ratio: usize,
) -> (Vec<u8>, usize) {
    let done = extend_forked(seq, reads, min_cov, min_ratio);
    (done.seq, done.support)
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
    let alternate = fork.map(|f| {
        let alt: Walk = grow(f.seq, reads, min_cov, min_ratio, Some(f.blocked));
        (alt.seq, alt.support)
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
        late_alternates,
    }
}
