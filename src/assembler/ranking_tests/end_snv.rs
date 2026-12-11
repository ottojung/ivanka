use super::*;

// RED before the port: a supported end-proximal SNV neighbour has no audit row
// (pos < 31) yet the 95% overlap rule suppresses it silently.
#[test]
fn end_proximal_supported_snv_neighbour_is_kept() {
    let (seqs, counts, sampled) = hamming1(0x0bad_c0de_0000_0020, 5, [300, 150]);
    let (kept, audit) = select_supported_contigs_with_kmers(seqs, counts, 16, 0, &sampled, None);
    assert_eq!((kept.len(), audit.len()), (2, 0));
}

#[test]
fn end_proximal_low_absolute_support_is_still_suppressed() {
    let (seqs, counts, sampled) = hamming1(0x0bad_c0de_0000_0021, 5, [300, 12]);
    let (kept, _) = select_supported_contigs_with_kmers(seqs, counts, 16, 0, &sampled, None);
    assert_eq!(kept.len(), 1);
}

#[test]
fn end_proximal_low_relative_abundance_is_still_suppressed() {
    let (seqs, counts, sampled) = hamming1(0x0bad_c0de_0000_0022, 5, [300, 60]);
    let (kept, _) = select_supported_contigs_with_kmers(seqs, counts, 16, 0, &sampled, None);
    assert_eq!(kept.len(), 1);
}
