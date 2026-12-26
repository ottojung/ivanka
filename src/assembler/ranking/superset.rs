#[cfg(test)]
use super::select_supported_contigs;
use super::{rolling_canonical_kmers, HashSet};

/// Least new terminal 31-mers that let a redundant candidate stand in for a
/// retained contig it wholly contains.
pub(super) const MIN_NEW: usize = 100;

/// A redundant candidate that holds every 31-mer of one retained, non-seed
/// contig and adds a single dense run of new 31-mers at one of its ends
/// carries the same path plus sequence the retained contig never reached
/// (a genome end the cycle walk skipped past a short terminal repeat, for
/// example). Returns that contig's index so the caller swaps the two:
/// the output gains the end without gaining a contig. New 31-mers spread
/// through the candidate (another strain's variants) or inside it (a join)
/// never qualify.
pub(super) fn replaced(seq: &[u8], retained: &[Vec<u8>], seeds: &[bool]) -> Option<usize> {
    let sets: Vec<HashSet<u64>> = retained
        .iter()
        .map(|c| rolling_canonical_kmers(c).collect())
        .collect();
    let kmers: Vec<u64> = rolling_canonical_kmers(seq).collect();
    let new: Vec<usize> = (0..kmers.len())
        .filter(|&i| sets.iter().all(|set| !set.contains(&kmers[i])))
        .collect();
    let (&first, &last) = (new.first()?, new.last()?);
    let terminal = first == 0 || last + 1 == kmers.len();
    let dense = new.len() * 10 >= (last - first + 1) * 9;
    if new.len() < MIN_NEW || !terminal || !dense {
        return None;
    }
    let mine: HashSet<u64> = kmers.into_iter().collect();
    (0..sets.len()).find(|&j| !seeds[j] && sets[j].iter().all(|k| mine.contains(k)))
}

#[cfg(test)]
#[path = "superset_tests.rs"]
mod tests;
