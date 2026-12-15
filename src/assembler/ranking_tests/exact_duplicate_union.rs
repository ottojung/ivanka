use super::*;
use std::collections::HashSet;

// The withheld copy is identical, so the canonical 31-mer set of the selected
// contigs is unchanged: only multiplicity can differ downstream.
#[test]
fn exact_duplicate_suppression_preserves_canonical_kmer_union() {
    let a = path(0x0e0d_0004, 310);
    let mut b = a.clone();
    b[155] = if b[155] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&b);
    let input = vec![a.clone(), b, a];
    let union = |seqs: &[Vec<u8>]| {
        seqs.iter()
            .flat_map(|seq| seq.windows(K))
            .filter_map(ranking::canonical_kmer)
            .collect::<HashSet<_>>()
    };
    let before = union(&input);
    let (kept, _) =
        select_supported_contigs_with_kmers(input, vec![600, 300, 150], 16, 0, &sampled, None);
    assert_eq!(before, union(&kept));
}

// Negative: a genuine two-SNV read-supported haplotype is not an exact
// duplicate and stays in the output.
#[test]
fn true_two_snv_haplotype_is_not_suppressed() {
    let major = path(0x0e0d_0003, 310);
    let mut minor = major.clone();
    [100, 200]
        .iter()
        .for_each(|&pos| minor[pos] = if minor[pos] == b'A' { b'C' } else { b'A' });
    let sampled = sampled(&minor);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, minor],
        vec![600, 300],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 2);
}
