use super::{canonical_kmer, HashMap, HashSet, K};

/// Log-only reach funnel for the near-identical alternative class. It never
/// changes selection: every equal-length Hamming-1 comparison the existing
/// floors see is recorded so a zero-reach result can be attributed to one floor.
#[allow(clippy::too_many_arguments)]
pub(super) fn note(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    retained_support: &[usize],
    sampled: &HashMap<u64, u32>,
    snv: bool,
    unauditable: bool,
) {
    for (prior, &prior_support) in retained.iter().zip(retained_support) {
        let diffs = prior.iter().zip(seq).filter(|(a, b)| a != b).count();
        if prior.len() != seq.len() || diffs != 1 {
            continue;
        }
        let pos = prior.iter().zip(seq).position(|(a, b)| a != b).unwrap_or(0);
        let original = prior
            .windows(K)
            .filter_map(canonical_kmer)
            .collect::<HashSet<_>>();
        let novel = seq
            .windows(K)
            .filter_map(canonical_kmer)
            .filter(|k| !original.contains(k) && sampled.get(k).copied().unwrap_or(0) >= 5)
            .take(3)
            .count();
        eprintln!(
            "IVANKA_REACH len={} sup={support} prior={prior_support} pos={pos} samp={} novel={novel} snv={snv} unaud={unauditable}",
            seq.len(),
            !sampled.is_empty()
        );
    }
}
