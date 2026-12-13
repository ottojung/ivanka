use super::*;
use std::collections::HashSet;

fn kmers(seq: &[u8]) -> HashSet<u64> {
    seq.windows(K)
        .filter_map(super::ranking::canonical_kmer)
        .collect()
}

fn trim(mut contigs: Vec<Vec<u8>>, protected: usize) -> Vec<Vec<u8>> {
    ranking::trim_shared(&mut contigs, protected);
    contigs
}

#[test]
fn distinguishing_alleles_survive_hamming1_and_contained_pairs() {
    let first = path(6, 500);
    let mut hamming = first.clone();
    hamming[200] = if hamming[200] == b'A' { b'C' } else { b'A' };
    let mut contained = first[100..400].to_vec();
    contained[150] = if contained[150] == b'A' { b'C' } else { b'A' };
    let out = trim(vec![first.clone(), hamming, contained], 0);
    let first_kmers = kmers(&first);
    for seq in &out[1..] {
        assert!(seq.len() >= 128);
        assert!(kmers(seq).iter().any(|k| !first_kmers.contains(k)));
    }
}

#[test]
fn canonical_union_is_invariant() {
    let first = path(7, 500);
    let mut second = first[120..380].to_vec();
    second.extend_from_slice(&path(8, 90));
    let inputs = vec![first, second, path(9, 200)];
    let before: HashSet<u64> = inputs.iter().flat_map(|s| kmers(s)).collect();
    let out = trim(inputs, 0);
    assert_eq!(before, out.iter().flat_map(|s| kmers(s)).collect());
}
