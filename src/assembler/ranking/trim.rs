use super::{rolling_canonical_kmers, K};
use std::collections::HashSet;

/// Shortest path kept after trimming so a contig still anchors local remap.
const MIN_KEEP: usize = 128;

/// Trim terminal k-mers that an earlier contig already carries.
///
/// Every removed k-mer stays in an earlier emitted contig, so the canonical
/// 31-mer union is unchanged by induction; only multi-mapping potential falls.
/// Protected seed paths are never shortened.
pub(crate) fn trim_shared(contigs: &mut [Vec<u8>], protected: usize) {
    let mut union = HashSet::new();
    let mut trimmed = 0usize;
    let mut removed = 0usize;
    for (index, seq) in contigs.iter_mut().enumerate() {
        if index >= protected {
            let kept = trimmed_sequence(seq, &union);
            if kept.len() < seq.len() {
                trimmed += 1;
                removed += seq.len() - kept.len();
            }
            *seq = kept;
        }
        union.extend(rolling_canonical_kmers(seq));
    }
    eprintln!("IVANKA_TRIM_SHARED protected={protected} trimmed={trimmed} removed_bases={removed}");
}

fn trimmed_sequence(seq: &[u8], union: &HashSet<u64>) -> Vec<u8> {
    let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
    if seq.len() <= MIN_KEEP || kmers.len() != seq.len().saturating_sub(K - 1) {
        return seq.to_vec();
    }
    let mut start = 0usize;
    while start + MIN_KEEP < seq.len() && union.contains(&kmers[start]) {
        start += 1;
    }
    let mut end = seq.len();
    while end - MIN_KEEP > start && union.contains(&kmers[end - K]) {
        end -= 1;
    }
    seq[start..end].to_vec()
}
