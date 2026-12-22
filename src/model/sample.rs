/// At most this many original pairs, taken evenly across the input.
pub(super) const SAMPLE: usize = 2000;

/// Mates of evenly spaced original pairs. The loader stores each pair as
/// read 1, its reverse complement, read 2, its reverse complement.
pub(super) fn pairs(seqs: &[Vec<u8>]) -> Vec<(&[u8], &[u8])> {
    let total = seqs.len() / 4;
    let step = total.div_ceil(SAMPLE).max(1);
    (0..total)
        .step_by(step)
        .map(|p| (seqs[4 * p].as_slice(), seqs[4 * p + 2].as_slice()))
        .collect()
}
