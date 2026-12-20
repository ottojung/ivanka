//! Maximum matching between molecules and fragment coordinates.
//!
//! Each distinct (molecule, coordinate) placement is one edge. A matching
//! chooses edges with distinct molecules and distinct coordinates, which is
//! exactly the number of placements that independently vouch for a k-mer.

/// Size of a maximum matching between the molecules and coordinates of
/// distinct placements.
pub(super) fn matching(entries: &[(u32, u64)]) -> u32 {
    let mut molecules: Vec<u32> = entries.iter().map(|entry| entry.0).collect();
    molecules.sort_unstable();
    molecules.dedup();
    let mut coordinates: Vec<u64> = entries.iter().map(|entry| entry.1).collect();
    coordinates.sort_unstable();
    coordinates.dedup();
    let mut edges = vec![Vec::new(); molecules.len()];
    for &(molecule, at) in entries {
        let from = molecules.binary_search(&molecule).unwrap();
        edges[from].push(coordinates.binary_search(&at).unwrap());
    }
    let mut owner: Vec<Option<usize>> = vec![None; coordinates.len()];
    let mut size = 0;
    for molecule in 0..molecules.len() {
        let mut seen = vec![false; coordinates.len()];
        if augment(molecule, &edges, &mut owner, &mut seen) {
            size += 1;
        }
    }
    size
}

/// Kuhn augmenting path from one molecule.
fn augment(
    molecule: usize,
    edges: &[Vec<usize>],
    owner: &mut [Option<usize>],
    seen: &mut [bool],
) -> bool {
    for &coordinate in &edges[molecule] {
        if seen[coordinate] {
            continue;
        }
        seen[coordinate] = true;
        match owner[coordinate] {
            None => {
                owner[coordinate] = Some(molecule);
                return true;
            }
            Some(other) => {
                if augment(other, edges, owner, seen) {
                    owner[coordinate] = Some(molecule);
                    return true;
                }
            }
        }
    }
    false
}
