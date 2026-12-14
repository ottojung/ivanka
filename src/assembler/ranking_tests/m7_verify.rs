use super::*;

// Independent M7 verification (not part of the reviewed branch): withholding
// an exact duplicate must preserve the UNION of canonical 31-mers of the
// selected contigs. The duplicate contributes no k-mer that the retained
// identical copy does not already contain.
#[test]
fn exact_duplicate_suppression_preserves_canonical_kmer_union() {
    let a = path(0x0e0d_0004, 310);
    let mut b = a.clone();
    b[5] = if b[5] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&b);
    let input = vec![a.clone(), b, a.clone()];
    let expected: std::collections::HashSet<u64> = input
        .iter()
        .flat_map(|seq| seq.windows(super::K))
        .filter_map(super::super::ranking::canonical_kmer)
        .collect();
    let (kept, _) =
        select_supported_contigs_with_kmers(input, vec![600, 300, 150], 16, 0, &sampled, None);
    let got: std::collections::HashSet<u64> = kept
        .iter()
        .flat_map(|seq| seq.windows(super::K))
        .filter_map(super::super::ranking::canonical_kmer)
        .collect();
    assert_eq!(got, expected);
    assert_eq!(kept.iter().filter(|seq| **seq == a).count(), 1);
}
