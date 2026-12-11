use super::{Hits, K};

/// Loci per candidate hit by either mate of one pair.
pub(crate) fn matched(
    hits: &Hits,
    oriented: &[Vec<u8>],
) -> std::collections::HashMap<usize, std::collections::HashSet<usize>> {
    let mut matched = std::collections::HashMap::<usize, std::collections::HashSet<usize>>::new();
    for read in [&oriented[0], &oriented[2]] {
        if read.len() < K {
            continue;
        }
        for pos in (0..=read.len() - K).step_by(2) {
            if let Some(locations) = hits.get(&read[pos..pos + K]) {
                for &(candidate, locus) in locations {
                    matched.entry(candidate).or_default().insert(locus);
                }
            }
        }
    }
    matched
}
