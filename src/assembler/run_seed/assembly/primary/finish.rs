use super::alternative;

/// Close the primary pass: append one clearly distinct alternative to the
/// primary.
pub(super) fn finish(
    alternates: &[(Vec<u8>, usize)],
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
) {
    if let Some((seq, support)) = contigs
        .iter()
        .max_by_key(|c| c.len())
        .and_then(|primary| alternative(alternates, primary))
    {
        contigs.push(seq);
        supporting_counts.push(support);
    }
}
