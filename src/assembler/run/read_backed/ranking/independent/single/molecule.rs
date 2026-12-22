//! Original-molecule multiplicity of one supplementary component.
//!
//! PCR copies of one molecule can contribute many distinct read-pair
//! identities. Counting molecules next to identities separates independent
//! fragment evidence from amplification bias.
use super::{Index, Reads};
use std::collections::{HashMap, HashSet};
use std::hash::Hash;

pub(super) struct Support {
    pub(super) molecules: usize,
    pub(super) identities: usize,
    pub(super) max_identities: usize,
}

fn summarize<T: Eq + Hash>(entries: impl Iterator<Item = (u32, T)>) -> Support {
    let (mut seen, mut per) = (HashSet::new(), HashMap::new());
    for (molecule, identity) in entries {
        if seen.insert(identity) {
            *per.entry(molecule).or_insert(0usize) += 1;
        }
    }
    Support {
        molecules: per.len(),
        identities: per.values().sum(),
        max_identities: per.values().copied().max().unwrap_or(0),
    }
}

pub(super) fn support(component: &Index<'_>, reads: &Reads) -> Support {
    let pairs = reads.seqs.as_chunks::<4>().0.iter().take(80_000);
    let entries = pairs.enumerate().filter_map(|(i, pair)| {
        let molecule = *reads.molecules.get(i)?;
        if !component.member_pair(pair) {
            return None;
        }
        let left = pair[0].as_slice().min(pair[1].as_slice());
        let right = pair[2].as_slice().min(pair[3].as_slice());
        Some((molecule, (left.min(right), left.max(right))))
    });
    summarize(entries)
}

#[cfg(test)]
mod tests {
    use super::summarize;

    #[test]
    fn copies_of_one_molecule_count_once() {
        let s = summarize([(7u32, 1u64), (7, 2), (7, 1)].into_iter());
        assert_eq!((s.molecules, s.max_identities), (1, 2));
    }

    #[test]
    fn independent_molecules_are_each_counted() {
        let s = summarize([(7u32, 1u64), (8, 2), (9, 3)].into_iter());
        assert_eq!((s.molecules, s.max_identities), (3, 1));
    }
}
