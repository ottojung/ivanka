use super::helpers::{haplotype, reads};
use super::novel;

#[cfg(feature = "haplotype-owner-novelty")]
#[test]
fn one_owner_novel_contig_per_round() {
    // Two rearrangements of the same two owners: each is novel against every
    // owner, and neither adds sequence to their union. One round admits one.
    let (a, b) = (haplotype(1, 600), haplotype(2, 600));
    let split = |start: usize, seed: u64| {
        let mut seq = a[start..start + 200].to_vec();
        seq.extend_from_slice(&b[start..start + 200]);
        seq.extend(haplotype(seed, 100));
        seq
    };
    let fresh = vec![split(0, 3), split(250, 4)];
    let mut contigs = vec![a, b];
    let mut support = vec![10, 10];
    let added = novel(
        &reads(vec![]),
        &mut contigs,
        &mut support,
        fresh,
        vec![9, 8],
    );
    assert_eq!(added, 1);
}
