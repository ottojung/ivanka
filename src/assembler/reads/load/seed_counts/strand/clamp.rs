//! Cap-semantics experiment: an over-cap placement stays evidence with its
//! copy count clamped to the cap instead of being rejected entirely.

use super::support::COPY_CAP;

/// Copies that count as evidence: raw by default, clamped under
/// `umi-copy-clamp`.
pub(super) fn evidence(copies: u32) -> u32 {
    if cfg!(feature = "umi-copy-clamp") {
        copies.min(COPY_CAP)
    } else {
        copies
    }
}

#[cfg(test)]
use super::support::Coordinates;
#[cfg(test)]
use super::HashMap;

#[cfg(all(test, feature = "umi-copy-clamp"))]
mod tests {
    use super::*;

    fn coordinates(entries: &[(u32, u64, u32)]) -> Coordinates {
        let support = entries.iter().map(|&(m, a, _)| (m, a)).collect();
        let copies = entries.iter().map(|&(m, a, c)| ((m, a), c)).collect();
        Coordinates::new(HashMap::from([(0u64, support)]), copies)
    }

    #[test]
    fn clamp_keeps_over_cap_placements_as_evidence() {
        assert_eq!(evidence(COPY_CAP + 1), COPY_CAP);
        assert!(coordinates(&[(3, 10, COPY_CAP + 1), (4, 11, 1)]).admissible(0));
        assert!(!coordinates(&[(3, 10, COPY_CAP + 1)]).admissible(0));
        assert!(!coordinates(&[(3, 10, COPY_CAP + 1), (4, 10, 1)]).admissible(0));
        assert!(!coordinates(&[(3, 10, COPY_CAP + 1), (3, 11, 1)]).admissible(0));
    }
}
