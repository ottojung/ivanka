mod alleles;
#[cfg(test)]
mod fixtures;
mod junction;
#[cfg(test)]
mod library;
mod pairs;
mod spans;
#[cfg(test)]
mod tests;

use super::{choose, rc, rolling_canonical_kmers, Reads, K};

#[cfg(test)]
pub(super) use super::{evidence, extend, represent, verified};

/// Drop candidates whose junction to a contained contig changes phase.
/// A candidate with no contained contig has no junction to judge.
pub(in super::super) fn retain(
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
    let Some((oriented, spans)) = spans::contained(contigs, seq) else {
        return true;
    };
    spans::junctions(&spans, oriented.len())
        .into_iter()
        .all(|j| junction::ok(reads, &oriented, j))
}
