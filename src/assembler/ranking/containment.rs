use super::{rolling_canonical_kmers, HashSet};

/// A retained path that `seq` extends at one end with near-identical sequence.
///
/// Such a path is a k-mer shadow of the extension, not a competing haplotype.
/// Replacing it keeps supported terminal sequence without passing both
/// near-identical contigs downstream. Internal containment is not an
/// extension, so it keeps the ordinary haplotype-diversity rule.
pub(super) fn terminal_extension(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    retained_support: &[usize],
) -> Option<usize> {
    let target: HashSet<u64> = rolling_canonical_kmers(seq).collect();
    let first = rolling_canonical_kmers(seq).next();
    let last = rolling_canonical_kmers(seq).last();
    retained.iter().zip(retained_support).position(|(r, &prior)| {
        if r.len() >= seq.len() || support < prior {
            return false;
        }
        let keys: Vec<u64> = rolling_canonical_kmers(r).collect();
        let Some((&head, &tail)) = keys.first().zip(keys.last()) else {
            return false;
        };
        let shared = keys.iter().filter(|k| target.contains(k)).count();
        shared * 20 >= keys.len() * 19 && (Some(head) == first || Some(tail) == last)
    })
}
