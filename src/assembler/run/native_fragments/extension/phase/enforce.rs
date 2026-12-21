use super::{pairs, score, Reads};

/// Drop candidates whose junction to a contained contig is discordant.
/// Candidates containing no old contig have no junction to judge and pass.
pub(crate) fn retain(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
) -> Vec<(Vec<u8>, usize)> {
    candidates
        .iter()
        .filter(|(seq, _)| ok(contigs, seq, reads))
        .cloned()
        .collect()
}

fn ok(contigs: &[Vec<u8>], seq: &[u8], reads: &Reads) -> bool {
    let Some((oriented, spans)) = pairs::view(contigs, seq) else {
        return true;
    };
    let junctions = score::junctions(&spans, oriented.len());
    let mapped = pairs::mapped(&oriented, reads);
    junctions
        .iter()
        .all(|&j| !score::discordant(&score::profile(&oriented, j, &mapped)))
}

/// Split every non-protected contig in place. With `counts`, each parent
/// support count is duplicated onto its pieces so later selection keeps
/// aligned counts (pre-selection pass). Without counts, a split is taken
/// only while the list stays within `limit` (final-list pass).
pub(crate) fn split_list(
    contigs: &mut Vec<Vec<u8>>,
    counts: Option<&mut Vec<usize>>,
    reads: &Reads,
    protected: usize,
    limit: usize,
) {
    let mut old = std::mem::take(contigs);
    let old_counts: Vec<usize> = counts.as_ref().map_or_else(Vec::new, |c| (*c).to_vec());
    let mut new_counts: Option<Vec<usize>> = counts.as_ref().map(|_| Vec::new());
    let mut judged = super::group::judged(&old, protected, limit, reads).into_iter();
    let mut out: Vec<Vec<u8>> = Vec::with_capacity(old.len());
    for (i, seq) in old.drain(..).enumerate() {
        let pcs = judged.next().flatten().unwrap_or_default();
        let taken = !pcs.is_empty() && out.len() + pcs.len() <= limit;
        let pcs = if taken { pcs } else { vec![seq] };
        if let Some(cs) = &mut new_counts {
            let count = old_counts.get(i).copied().unwrap_or(0);
            cs.extend(std::iter::repeat_n(count, pcs.len()));
        }
        out.extend(pcs);
    }
    *contigs = out;
    if let (Some(counts), Some(cs)) = (counts, new_counts) {
        *counts = cs;
    }
}
