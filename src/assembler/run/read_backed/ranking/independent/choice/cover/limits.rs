//! Which paths may form a pair cover, and when one is tried at all.
use super::K;

/// At least 500 letters (the primary counts its output length), and 95% of
/// the path's words covered by reads.
pub(super) fn qualified(len: usize, coverage: usize, contig_len: usize) -> bool {
    len >= 500 && coverage * 100 >= (contig_len - K + 1) * 95
}

/// The primary carries at least 15% of all pairs.
pub(super) fn primary_share(masks: &[u16], primary: usize) -> bool {
    masks.iter().filter(|&&m| m & (1 << primary) != 0).count() * 100 >= masks.len() * 15
}

#[cfg(test)]
mod tests {
    use super::{primary_share, qualified, K};

    #[test]
    fn a_component_of_exactly_500_letters_qualifies() {
        assert!(qualified(500, 470, 500) && !qualified(499, 470, 499));
        // 95% of 1,000 words covered, and one short.
        assert!(qualified(1030, 950, 1000 + K - 1) && !qualified(1030, 949, 1000 + K - 1));
    }

    #[test]
    fn a_primary_holding_exactly_15_percent_of_the_pairs_is_enough() {
        let masks = |on: usize| [vec![1u16; on], vec![2; 100 - on]].concat();
        assert!(primary_share(&masks(15), 0) && !primary_share(&masks(14), 0));
    }
}
