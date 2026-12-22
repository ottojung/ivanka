//! Radius-1 connected components over exact pair-prefix multiplicities.
use super::component::{find, union};
use super::neighbours::neighbours;
use super::{counts, Key, Summary};
use std::collections::HashMap;

pub(crate) fn summarize_tolerant(keys: impl Iterator<Item = Key>) -> Summary {
    let counts = counts(keys);
    let keys: Vec<Key> = counts.keys().copied().collect();
    let position: HashMap<Key, usize> = keys.iter().enumerate().map(|(i, &key)| (key, i)).collect();
    let mut parent: Vec<usize> = (0..keys.len()).collect();
    for (i, key) in keys.iter().enumerate() {
        for neighbour in neighbours(*key) {
            if let Some(&j) = position.get(&neighbour) {
                union(&mut parent, i, j);
            }
        }
    }
    let mut sizes = HashMap::<usize, usize>::new();
    for (i, key) in keys.iter().enumerate() {
        *sizes.entry(find(&mut parent, i)).or_default() += counts[key];
    }
    Summary::from_components(counts.values().sum(), sizes.values().copied())
}
