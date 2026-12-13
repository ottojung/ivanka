use super::pair_shadow::count_unexplained;

/// Remove non-seed contigs whose original read pairs are already explained by
/// the other kept contigs and whose support is strictly below the best other
/// support. Without the support condition a low-support mosaic could displace
/// a higher-support parent. Seeds occupy the protected prefix and the last
/// contig is never removed. Absent reads leave the selection unchanged.
pub(super) fn read_explained(
    retained: &mut Vec<Vec<u8>>,
    retained_support: &mut Vec<usize>,
    protected: usize,
    read_seqs: Option<&[Vec<u8>]>,
) {
    let Some(reads) = read_seqs.filter(|reads| !reads.is_empty()) else {
        return;
    };
    let first = protected.min(retained.len());
    while let Some(index) = removable(retained, retained_support, first, reads) {
        let len = retained[index].len();
        retained.remove(index);
        retained_support.remove(index);
        let kept = retained.len();
        eprintln!("IVANKA_PAIR_EXPLAINED_REMOVED len={len} remaining={kept}");
    }
}

fn removable(
    retained: &[Vec<u8>],
    support: &[usize],
    first: usize,
    reads: &[Vec<u8>],
) -> Option<usize> {
    if retained.len() <= 1 {
        return None;
    }
    let mut order = (first..retained.len()).collect::<Vec<_>>();
    order.sort_by(|&a, &b| {
        (retained[a].len(), &retained[a]).cmp(&(retained[b].len(), &retained[b]))
    });
    order.into_iter().find(|&index| {
        let ceiling = support
            .iter()
            .enumerate()
            .filter(|&(other, _)| other != index)
            .map(|(_, value)| *value)
            .max()
            .unwrap_or(0);
        let others = retained
            .iter()
            .enumerate()
            .filter(|&(other, _)| other != index)
            .map(|(_, seq)| seq.clone())
            .collect::<Vec<_>>();
        support[index] < ceiling && count_unexplained(&retained[index], &others, reads) == 0
    })
}
