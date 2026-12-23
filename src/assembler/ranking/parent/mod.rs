use super::{canonical_kmer, HashMap, HashSet, K};

// A near-identical candidate is redundant when one retained contig explains at
// least 85% of its k-mers, the candidate carries under 15% of that parent's
// read support, and none of its parent-unseen k-mers occur in the read sample.
// The support share preserves every >=15% abundant truth; sampled unique
// content preserves a distinct haplotype even below that share. The extra
// suppression is compiled in only for the experiment feature.
pub(super) fn low_share(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    supports: &[usize],
    sampled: &HashMap<u64, u32>,
) -> bool {
    if !cfg!(feature = "parent-share-experiment") || sampled.is_empty() || retained.is_empty() {
        return false;
    }
    let kmers = seq
        .windows(K)
        .filter_map(canonical_kmer)
        .collect::<Vec<_>>();
    let mut parent_support = 0;
    let mut best_shared = 0;
    for (contig, &prior) in retained.iter().zip(supports) {
        let parent = contig
            .windows(K)
            .filter_map(canonical_kmer)
            .collect::<HashSet<_>>();
        let shared = kmers.iter().filter(|k| parent.contains(k)).count();
        if shared > best_shared {
            best_shared = shared;
            parent_support = prior;
        } else if shared == best_shared {
            parent_support = parent_support.max(prior);
        }
    }
    let union = retained
        .iter()
        .flat_map(|c| c.windows(K).filter_map(canonical_kmer))
        .collect::<HashSet<_>>();
    let unique_supported = kmers
        .iter()
        .filter(|k| !union.contains(k))
        .any(|k| sampled.get(k).copied().unwrap_or(0) > 0);
    !kmers.is_empty()
        && best_shared * 20 >= kmers.len() * 17
        && parent_support > 0
        && !unique_supported
        && support.saturating_mul(100) < parent_support.saturating_mul(15)
}

#[cfg(test)]
mod tests;
