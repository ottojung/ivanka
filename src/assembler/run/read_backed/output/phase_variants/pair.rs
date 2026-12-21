use super::gate;

/// Append pair witnesses additively; the cap still bounds the output.
/// An empty family (the default build) leaves the selection unchanged.
///
/// A witness that is a near-copy of an emitted contig adds no haplotype.
/// The k-mer test is rotation-invariant, so a rotated duplicate of the same
/// circular molecule is rejected here instead of being handed to the
/// downstream stitcher as one more long contig.
pub(crate) fn append_pair(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<Vec<u8>>,
    cap: usize,
) {
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        if contigs.iter().any(|(_, other)| other == &seq) {
            continue;
        }
        if gate::near_copy(&seq, contigs) {
            eprintln!("IVANKA_AUGMENT_APPEND near_copy len={}", seq.len());
            continue;
        }
        eprintln!("IVANKA_AUGMENT_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_augment len={}", seq.len()), seq));
    }
}

#[cfg(test)]
mod tests;
