use super::{sampled, visit, HashMap};

/// The seed floor for a sample too thin for any SOLID k-mer: about a third
/// of SOLID, since reads at 13-fold depth sample a k-mer only a few times.
pub(super) const FLOOR: u32 = 5;

/// Exact sampled counts of the k-mers that reach FLOOR.
pub(super) fn count(seqs: &[Vec<u8>]) -> HashMap<u64, u32> {
    let mut counts = HashMap::new();
    for s in sampled(seqs) {
        visit(s, |k| *counts.entry(k).or_insert(0) += 1);
    }
    counts.retain(|_, n| *n >= FLOOR);
    counts.shrink_to_fit();
    counts
}
