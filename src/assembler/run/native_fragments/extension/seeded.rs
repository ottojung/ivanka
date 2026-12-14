use super::residual;

/// Sequence-only entry point for the seeded path, whose FASTA headers are
/// generated later by the writer. The residual labels are not retained.
pub(crate) fn residual_sequences(
    output: &mut Vec<Vec<u8>>,
    reads: &super::super::Reads,
    max: usize,
) -> usize {
    let mut labelled = output
        .drain(..)
        .map(|seq| (String::new(), seq))
        .collect::<Vec<_>>();
    let added = residual(&mut labelled, reads, max);
    output.extend(labelled.into_iter().map(|(_, seq)| seq));
    added
}
