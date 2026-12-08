use super::fixtures::sequence;
use super::library::{library, mutated};
use super::{evidence, extend, represent, retain, verified};
use std::collections::HashSet;

#[test]
fn mixed_phase_junction_is_dropped() {
    let old = sequence(120, 3);
    let tail = mutated(&old);
    let candidate = [old.clone(), tail.clone()].concat();
    let data = library(&old, &tail);
    assert!(retain(&[old], &[(candidate, 20)], &data).is_empty());
}

#[test]
fn single_phase_junction_is_kept() {
    let old = sequence(120, 3);
    let tail = sequence(120, 99);
    let candidate = [old.clone(), tail.clone()].concat();
    let data = library(&old, &tail);
    assert_eq!(retain(&[old], &[(candidate, 20)], &data).len(), 1);
}

#[test]
fn floor_accepts_but_phase_veto_prevents_extension() {
    let old = sequence(120, 3);
    let tail = mutated(&old);
    let candidate = [old.clone(), tail.clone()].concat();
    let data = library(&old, &tail);
    let candidates = vec![(candidate, 20usize)];
    let eligible = evidence::eligible(std::slice::from_ref(&old), &candidates, &data);
    assert_eq!(eligible.len(), 1, "the existing extension floor accepts it");
    assert_eq!(eligible[0].0, candidates[0].0);
    let mut keys = HashSet::new();
    represent::cover(&mut keys, &old);
    let mut paths = vec![old.clone()];
    verified(&mut paths, &mut keys, &candidates, &data);
    assert_eq!(paths, vec![old.clone()], "phase veto keeps the old contig");
    let mut keys = HashSet::new();
    represent::cover(&mut keys, &old);
    let mut paths = vec![old];
    extend(&mut paths, &mut keys, &candidates);
    assert!(
        paths[0].len() > 120,
        "without the veto the extension happens"
    );
}
