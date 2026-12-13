use super::*;

fn trim(mut contigs: Vec<Vec<u8>>, protected: usize) -> Vec<Vec<u8>> {
    ranking::trim_shared(&mut contigs, protected);
    contigs
}

fn union(seqs: &[Vec<u8>]) -> std::collections::HashSet<u64> {
    seqs.iter()
        .flat_map(|s| s.windows(K).filter_map(ranking::canonical_kmer))
        .collect()
}

#[test]
fn guard_withholds_when_the_last_allele_would_be_erased() {
    let first = path(11, 400);
    let mut second = first.clone();
    second[200] = if second[200] == b'A' { b'C' } else { b'A' };
    let bridge = second[150..280].to_vec();
    assert_eq!(trim(vec![first, bridge, second.clone()], 0)[2], second);
}

#[test]
fn contained_and_diverse_contigs_still_trim() {
    let first = path(12, 500);
    assert_eq!(
        trim(vec![first.clone(), first[100..400].to_vec()], 0)[1].len(),
        128
    );
    let shared = path(13, 100);
    let a = [path(14, 300), shared.clone()].concat();
    let b = [path(15, 300), shared].concat();
    assert!(trim(vec![a, b], 0)[1].len() < 400);
}

#[test]
fn seed_protection_and_non_acgt_fail_open() {
    let seed = path(16, 300);
    let out = trim(vec![seed.clone(), seed], 1);
    assert!(out[0].len() == 300 && out[1].len() >= 128);
    let first = path(17, 300);
    let mut second = first.clone();
    second[10] = b'N';
    assert_eq!(trim(vec![first, second.clone()], 0)[1], second);
}

#[test]
fn canonical_union_is_invariant() {
    let first = path(18, 500);
    let mut second = first[120..380].to_vec();
    second.extend_from_slice(&path(19, 90));
    let inputs = vec![first, second, path(20, 200)];
    assert_eq!(union(&inputs), union(&trim(inputs, 0)));
}
