use super::{locus, rc};

/// Minimum exact overlap for an extending mate, matching the sealed MAS
/// prototype's contig-end criterion.
pub(super) const MIN_OVERLAP: usize = 25;

/// Longest exact overlap of `read` (either orientation) with the contig
/// end, leaving an extending suffix.
pub(super) fn extending(contig: &[u8], read: &[u8]) -> Option<usize> {
    let reverse = rc(read);
    let mut best: Option<usize> = None;
    for oriented in [read.to_vec(), reverse] {
        let mut o = contig.len().min(oriented.len());
        while o >= MIN_OVERLAP && contig[contig.len() - o..] != oriented[..o] {
            o -= 1;
        }
        if o >= MIN_OVERLAP && o < oriented.len() && best.is_none_or(|b| o > b) {
            best = Some(o);
        }
    }
    best
}

/// First mate extending a contained contig end at its unique maximal
/// match. Complete joined witnesses already pin both mates, so this locus
/// is the molecule-distinguishing placement; left-end extensions are not
/// anchored and fail closed.
pub(super) fn extender(
    contigs: &[Vec<u8>],
    joined: &[u8],
    a: &[u8],
    b: &[u8],
) -> Option<(usize, usize)> {
    for (slot, contig) in contigs.iter().enumerate() {
        if offset(joined, contig).is_none() {
            continue;
        }
        for read in [a, b] {
            let Some(overlap) = extending(contig, read) else {
                continue;
            };
            let locus = contig.len() - overlap;
            if locus::unique(contig, read) == Some(locus) {
                return Some((slot, overlap));
            }
        }
    }
    None
}

/// Offset of the contig in a joined witness, in either orientation.
pub(super) fn offset(seq: &[u8], old: &[u8]) -> Option<usize> {
    let reversed = rc(old);
    (old.len() <= seq.len())
        .then(|| {
            seq.windows(old.len())
                .position(|w| w == old || w == reversed.as_slice())
        })
        .flatten()
}

#[cfg(test)]
mod tests;
