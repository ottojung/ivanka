/// Rank original contigs by extension support, then length; ties stay stable
/// by index so the peeling order is deterministic. Support is in the units of
/// the read set that produced each contig; only original contigs are ranked,
/// before any residual contig exists (see `driver`).
pub(super) fn ranked(contigs: &[Vec<u8>], support: &[usize]) -> Vec<usize> {
    let mut order: Vec<usize> = (0..contigs.len()).collect();
    order.sort_unstable_by(|&a, &b| {
        support[b]
            .cmp(&support[a])
            .then_with(|| contigs[b].len().cmp(&contigs[a].len()))
            .then_with(|| a.cmp(&b))
    });
    order
}

/// Copy the first `limit` ranked contigs for the exact-containment filter.
pub(super) fn explaining(contigs: &[Vec<u8>], order: &[usize], limit: usize) -> Vec<Vec<u8>> {
    order
        .iter()
        .take(limit)
        .map(|&i| contigs[i].clone())
        .collect()
}
