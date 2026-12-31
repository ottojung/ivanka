//! Which assemblies the complete-pair rules look at.

/// Two to sixteen contigs, with a primary of at least 2,500 nt.
// Kept as the three comparisons the audit changes one at a time.
#[allow(clippy::manual_range_contains)]
pub(super) fn considered(contigs: usize, primary_len: usize) -> bool {
    !(contigs < 2 || contigs > 16 || primary_len < 2500)
}

#[cfg(test)]
mod tests {
    use super::considered;

    #[test]
    fn each_limit_alone_rules_an_assembly_out() {
        assert!(considered(2, 2500) && considered(16, 2500));
        assert!(!considered(1, 9000));
        assert!(!considered(17, 9000));
        assert!(!considered(5, 2499));
    }
}
