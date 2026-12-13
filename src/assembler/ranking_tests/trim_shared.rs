use super::*;

fn trim(mut contigs: Vec<Vec<u8>>, protected: usize) -> Vec<Vec<u8>> {
    ranking::trim_shared(&mut contigs, protected);
    contigs
}

#[test]
fn shared_ends_are_trimmed_but_the_extension_is_kept() {
    let first = path(1, 400);
    let mut second = first.clone();
    second.extend_from_slice(&path(2, 200));
    let out = trim(vec![first, second], 0);
    assert!(out[1].len() < 600 && out[1].ends_with(&path(2, 200)));
}

#[test]
fn fully_shared_non_seed_keeps_the_minimum() {
    let first = path(3, 400);
    let out = trim(vec![first.clone(), first], 0);
    assert_eq!(out[1].len(), 128);
}

#[test]
fn protected_seed_is_never_trimmed() {
    let seed = path(4, 300);
    let out = trim(vec![seed.clone(), seed.clone()], 1);
    assert!(out[0] == seed && out[1].len() >= 128);
}

#[test]
fn non_acgt_fails_open() {
    let first = path(5, 300);
    let mut second = first.clone();
    second[10] = b'N';
    let out = trim(vec![first, second.clone()], 0);
    assert_eq!(out[1], second);
}
