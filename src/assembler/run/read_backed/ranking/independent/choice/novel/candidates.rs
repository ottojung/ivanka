/// Rank eligible non-primary paths by pair identities that exclude the primary.
pub(super) fn ranked(
    contigs: &[Vec<u8>],
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
) -> Vec<(usize, usize)> {
    let mut candidates: Vec<(usize, usize)> = (0..contigs.len())
        .filter(|&i| i != primary && eligible[i])
        .filter_map(|i| {
            let bit = 1u16 << i;
            let support = masks
                .iter()
                .filter(|&&mask| mask & bit != 0 && mask & (1 << primary) == 0)
                .count();
            (support >= super::MIN_SUPPORT).then_some((support, i))
        })
        .collect();
    candidates.sort_unstable_by(|a, b| b.cmp(a));
    candidates
}
