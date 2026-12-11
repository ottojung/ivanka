use super::{admissible, collect};

fn pair(first: &[u8], second: &[u8]) -> Vec<Vec<u8>> {
    vec![
        first.to_vec(),
        vec![b'T'; 150],
        second.to_vec(),
        vec![b'T'; 150],
    ]
}

fn read(seed: u64) -> Vec<u8> {
    let mut state = seed;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    };
    (0..150).map(|_| b"ACGT"[(next() % 4) as usize]).collect()
}

#[test]
fn same_placement_of_two_molecules_is_one_coordinate() {
    let (a, b) = (read(17391), read(24680));
    let seqs = [pair(&a, &b), pair(&a, &b)].concat();
    let support = collect(&seqs, &[0, 1]);
    assert!(!support.is_empty());
    assert!(support.values().all(|at| !admissible(at)), "{support:?}");
}

#[test]
fn one_molecule_at_many_offsets_is_still_one_molecule() {
    let (a, b) = (read(17391), read(24680));
    let support = collect(&pair(&a, &b), &[0]);
    assert!(!support.is_empty());
    assert!(support.values().all(|at| !admissible(at)), "{support:?}");
}

#[test]
fn shifted_shared_segment_is_two_molecules_at_distinct_coordinates() {
    let shared = read(7);
    let mut first = read(17391);
    let mut second = read(99991);
    first[81..141].copy_from_slice(&shared[..60]);
    second[..60].copy_from_slice(&shared[..60]);
    let seqs = [pair(&first, &read(24680)), pair(&second, &read(424243))].concat();
    let support = collect(&seqs, &[0, 1]);
    assert!(support.values().any(|at| admissible(at)), "{support:?}");
}
