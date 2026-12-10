use super::containment::near_identical;

/// Highest read support among the near-identical component family of `short`.
///
/// A terminal extension is only preferred when it is the best-supported member
/// of its own component family, so a slightly longer but weakly supported path
/// cannot displace a better-supported near-identical haplotype.
pub(super) fn family_max_support(candidates: &[(usize, (Vec<u8>, usize))], short: &[u8]) -> usize {
    candidates
        .iter()
        .filter(|(_, (seq, _))| near_identical(short, seq))
        .map(|(_, (_, reads))| *reads)
        .max()
        .unwrap_or(0)
}
