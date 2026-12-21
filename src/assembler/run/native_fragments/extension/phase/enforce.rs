use super::Reads;

/// Split every non-protected contig in place. With `counts`, each parent
/// support count is duplicated onto its pieces so later selection keeps
/// aligned counts (pre-selection pass). Without counts, a split is taken
/// only while the list stays within `limit` (final-list pass).
///
/// Returns one parent index per output piece, so a caller can recognise
/// the exact siblings produced by one armed split.
pub(crate) fn split_list(
    contigs: &mut Vec<Vec<u8>>,
    counts: Option<&mut Vec<usize>>,
    reads: &Reads,
    protected: usize,
    limit: usize,
) -> Vec<usize> {
    let old = std::mem::take(contigs);
    let old_counts: Vec<usize> = counts.as_ref().map_or_else(Vec::new, |c| (*c).to_vec());
    let mut new_counts: Option<Vec<usize>> = counts.as_ref().map(|_| Vec::new());
    let (mut out, mut parents) = (Vec::with_capacity(old.len()), Vec::with_capacity(old.len()));
    for (i, seq) in old.into_iter().enumerate() {
        let pcs = (i >= protected && out.len() < limit)
            .then(|| super::split::pieces(&seq, reads))
            .unwrap_or_default();
        let pcs = if !pcs.is_empty() && out.len() + pcs.len() <= limit {
            pcs
        } else {
            vec![seq]
        };
        if let Some(cs) = &mut new_counts {
            cs.extend(std::iter::repeat_n(
                old_counts.get(i).copied().unwrap_or(0),
                pcs.len(),
            ));
        }
        parents.extend(std::iter::repeat_n(i, pcs.len()));
        out.extend(pcs);
    }
    *contigs = out;
    if let (Some(counts), Some(cs)) = (counts, new_counts) {
        *counts = cs;
    }
    parents
}
