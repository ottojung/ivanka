//! The two limits that decide whether the complete-pair rules look at a primary.
use super::K;
use std::collections::HashSet;

/// At least 2% of the primary's windows repeat an earlier window.
pub(super) fn repeated(seq: &[u8]) -> bool {
    let windows = seq.len().saturating_sub(K - 1);
    let unique = seq.windows(K).collect::<HashSet<_>>().len();
    windows > 0 && (windows - unique) * 100 >= windows * 2
}

/// A competitor of at least four fifths of the primary's length whose
/// windows are at least 95% covered.
pub(super) fn eligible(len: usize, primary_len: usize, coverage: usize) -> bool {
    len * 5 >= primary_len * 4 && coverage * 100 >= (len - K + 1) * 95
}

#[cfg(test)]
mod tests {
    use super::{eligible, repeated};

    fn dna(mut x: u64, len: usize) -> Vec<u8> {
        let mut next = || {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        };
        (0..len).map(|_| next()).collect()
    }

    #[test]
    fn each_eligibility_limit_admits_its_exact_value() {
        // Exactly four fifths of the primary, every window covered.
        assert!(eligible(4000, 5000, 3970));
        // 4,000 windows: exactly 95% covered passes, one window fewer fails.
        assert!(eligible(4030, 5000, 3800));
        assert!(!eligible(4030, 5000, 3799));
    }

    #[test]
    fn a_primary_repeats_from_exactly_two_percent_of_its_windows() {
        // 4,900 nt then a copy of its first 130 nt: 100 of 5,000 windows repeat.
        let base = dna(29, 4900);
        let at_two = [base.as_slice(), &base[..130]].concat();
        assert!(repeated(&at_two));
        // A 105-nt copy repeats 75 of 4,975 windows (1.5%), not enough.
        let under = [base.as_slice(), &base[..105]].concat();
        assert!(!repeated(&under));
    }
}
