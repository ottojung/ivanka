use super::{fasta_seeds, rolling_canonical_kmers};
use std::collections::HashSet;
use std::io;

pub(super) type Keys = HashSet<u64>;

pub(super) fn keys(seq: &[u8]) -> Keys {
    rolling_canonical_kmers(seq).collect()
}

pub(super) fn seed_sets(path: &str) -> io::Result<Vec<Keys>> {
    Ok(fasta_seeds(path)?.iter().map(|seq| keys(seq)).collect())
}

// A near-identical alternative is a possible haplotype, not a duplicate.
fn haplotype(a: &Keys, b: &Keys, a_seq: &[u8], b_seq: &[u8]) -> bool {
    let changes = (a_seq.len() == b_seq.len())
        .then(|| a_seq.iter().zip(b_seq).filter(|(x, y)| x != y).count())
        .unwrap_or(0);
    if (1..=2).contains(&changes) {
        return true;
    }
    let common = a.intersection(b).count();
    common * 100 >= a.len() * 95 && common < a.len()
}

pub(super) fn removable(
    i: usize,
    seqs: &[Vec<u8>],
    sets: &[Keys],
    alive: &[bool],
    seeds: &[Keys],
) -> bool {
    if seeds.iter().any(|seed| seed.is_subset(&sets[i])) {
        return false;
    }
    let union = sets
        .iter()
        .enumerate()
        .filter(|(j, _)| *j != i && alive[*j])
        .flat_map(|(_, set)| set)
        .copied()
        .collect::<Keys>();
    sets[i].is_subset(&union)
        && !(0..sets.len())
            .any(|j| j != i && alive[j] && haplotype(&sets[i], &sets[j], &seqs[i], &seqs[j]))
}
