use super::prune;
use super::tests::e;

#[test]
fn hamming1_and_two_snv_haplotypes_survive() {
    let a = "ACGT".repeat(20);
    let mut one = a.clone().into_bytes();
    one[10] = if one[10] == b'A' { b'C' } else { b'A' };
    let mut two = one.clone();
    two[30] = if two[30] == b'A' { b'C' } else { b'A' };
    let out = prune(&[
        e(&a),
        e(&String::from_utf8(one).unwrap()),
        e(&String::from_utf8(two).unwrap()),
    ]);
    assert_eq!(out.len(), 3);
}

#[test]
fn unique_kmer_low_abundance_truth_survives() {
    let parent = "ACGT".repeat(20);
    let child = format!("{}{}", "ACGT".repeat(10), "TTTT".repeat(10));
    assert_eq!(prune(&[e(&parent), e(&child)]).len(), 2);
}

#[test]
fn contained_seed_sequence_stays_in_kept_union() {
    let seed = "ACGT".repeat(10);
    let parent = format!("TTTT{seed}GGGG");
    let out = prune(&[e(&parent), e(&seed)]);
    assert_eq!(out.len(), 1);
    assert!(out[0].1.windows(31).any(|w| w == &seed.as_bytes()[..31]));
}
