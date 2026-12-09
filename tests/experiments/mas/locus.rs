use super::seq::{find, rc};
use super::types::Params;

/// Exactly one maximal match of the mate (either orientation) in the
/// contig, with its start inside the insert-size window upstream of the
/// right end. Returns the anchor locus when unique.
pub(crate) fn unique_locus(seq: &[u8], mate: &[u8], params: &Params) -> Option<usize> {
    let reverse = rc(mate);
    let mut loci = Vec::new();
    for oriented in [mate.to_vec(), reverse] {
        for (pos, len) in maximal_matches(seq, &oriented, params.min_overlap) {
            if seq
                .len()
                .checked_sub(pos)
                .is_some_and(|d| d <= params.max_insert)
            {
                loci.push((pos, len));
            }
        }
    }
    loci.sort_unstable();
    loci.dedup();
    if loci.len() == 1 {
        Some(loci[0].0)
    } else {
        None
    }
}

/// Maximal exact matches of `pat` that start at `pat[0]`.
fn maximal_matches(seq: &[u8], pat: &[u8], min_overlap: usize) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    if pat.len() < min_overlap || seq.len() < min_overlap {
        return out;
    }
    let anchor = &pat[..min_overlap];
    let mut start = 0;
    while let Some(found) = find(&seq[start..], anchor) {
        let pos = start + found;
        let mut len = min_overlap;
        while pos + len < seq.len() && len < pat.len() && seq[pos + len] == pat[len] {
            len += 1;
        }
        out.push((pos, len));
        start = pos + 1;
    }
    out
}
