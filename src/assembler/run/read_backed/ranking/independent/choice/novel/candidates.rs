/// Rank eligible non-primary paths by pair identities that exclude the primary.
pub(super) fn ranked(
    contigs: &[Vec<u8>],
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
) -> Vec<(usize, usize)> {
    // Exact pair placement must reach a fifth of distinct pairs before its
    // counts can stand for the sample; sparser placement ranks nothing.
    let placed = masks.iter().filter(|&&mask| mask != 0).count();
    if placed * 5 < masks.len() {
        return Vec::new();
    }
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
