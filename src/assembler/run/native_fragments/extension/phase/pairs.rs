use super::alleles::Alleles;
use super::rolling_canonical_kmers;
use std::collections::HashMap;

pub(super) const MATCH: u8 = 1;
pub(super) const ALT: u8 = 2;

/// Per side, which allele classes a pair's two reads support. Exact matches
/// anchor a read to a window; one-substitution hits show it carries the other
/// haplotype's allele there.
pub(super) fn sides(
    read: &[u8],
    mate: &[u8],
    alleles: &Alleles,
    memo: &mut HashMap<u64, Option<(bool, u8)>>,
) -> (u8, u8) {
    let mut classes = [0u8; 2];
    for k in [read, mate].into_iter().flat_map(rolling_canonical_kmers) {
        let got = *memo.entry(k).or_insert_with(|| {
            alleles
                .classify(k)
                .map(|(right, alt)| (right, if alt { ALT } else { MATCH }))
        });
        if let Some((right, class)) = got {
            classes[usize::from(right)] |= class;
        }
    }
    (classes[0], classes[1])
}
