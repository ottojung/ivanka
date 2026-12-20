// Read-pair shadow decision: a candidate is suppressed when it is k-mer
// redundant, or when every original read pair it contains is already
// explained by the retained contigs. Seeds, unauditable haplotypes and
// candidates with no retained overlap are never suppressed.
pub(super) fn kmer(
    is_seed: bool,
    valid: usize,
    unauditable: bool,
    shared: usize,
    short_shadow: bool,
) -> bool {
    !is_seed && valid > 0 && !unauditable && (shared * 20 >= valid * 19 || short_shadow)
}

#[cfg(not(feature = "pair-explained-experiment"))]
pub(super) fn explained(
    seq: &[u8],
    retained: &[Vec<u8>],
    read_seqs: Option<&[Vec<u8>]>,
    is_seed: bool,
    valid: usize,
    unauditable: bool,
) -> bool {
    let _ = (seq, retained, read_seqs, is_seed, valid, unauditable);
    false
}

#[cfg(feature = "pair-explained-experiment")]
pub(super) fn explained(
    seq: &[u8],
    retained: &[Vec<u8>],
    read_seqs: Option<&[Vec<u8>]>,
    is_seed: bool,
    valid: usize,
    unauditable: bool,
) -> bool {
    !is_seed
        && valid > 0
        && !unauditable
        && super::pair_shadow::explained::explained(seq, retained, read_seqs.unwrap_or(&[]))
}
