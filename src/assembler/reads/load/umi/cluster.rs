//! UMI-error-aware molecule identity from exact read-pair co-occurrence.
//!
//! A UMI is copied with its fragment, but sequencing errors are independent
//! per read, so copies of one amplified molecule can carry several one-edit
//! UMIs. Those copies are byte-identical read pairs while independent
//! fragments are not, so exact-UMI groups seen on one pair are one molecule.
//! This is an experiment discriminator, not proof of molecule identity: two
//! colliding molecules that emitted identical reads would also merge.

use std::collections::HashMap;

fn find(parent: &mut [u32], mut id: u32) -> u32 {
    while parent[id as usize] != id {
        parent[id as usize] = parent[parent[id as usize] as usize];
        id = parent[id as usize];
    }
    id
}

fn union(parent: &mut [u32], left: u32, right: u32) {
    let (a, b) = (find(parent, left), find(parent, right));
    if a != b {
        let (keep, drop) = (a.min(b), a.max(b));
        parent[drop as usize] = keep;
    }
}

/// Replace every exact-UMI id by the id of its component. The component's
/// representative is its smallest exact id (first appearance), and the final
/// ids are renumbered in first-appearance order so a library without shared
/// pairs keeps exactly its ordinary ids.
pub(super) fn merge(exact: &[u32], seqs: &[Vec<u8>]) -> Vec<u32> {
    let ids = exact.iter().copied().max().map_or(0, |m| m as usize + 1);
    let mut parent: Vec<u32> = (0..ids as u32).collect();
    let mut first: HashMap<(&[u8], &[u8]), u32> = HashMap::new();
    for (pair, chunk) in seqs.as_chunks::<4>().0.iter().enumerate() {
        let key = (chunk[0].as_slice(), chunk[2].as_slice());
        match first.get(&key) {
            Some(&other) => union(&mut parent, exact[pair], other),
            None => {
                first.insert(key, exact[pair]);
            }
        }
    }
    let mut dense: HashMap<u32, u32> = HashMap::new();
    let mut out = Vec::with_capacity(exact.len());
    for &id in exact {
        let root = find(&mut parent, id);
        let next = dense.len() as u32;
        out.push(*dense.entry(root).or_insert(next));
    }
    #[cfg(feature = "umi-decision-trace")]
    for id in 0..ids as u32 {
        let root = find(&mut parent, id);
        if root != id {
            eprintln!("UMIMERGE {id} {root}");
        }
    }
    out
}

#[cfg(test)]
mod tests;
