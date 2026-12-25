use super::*;

// The guard is exactly Hamming-1: a two-SNV neighbour stays in the existing
// suppression path because no phase can be inferred from unphased evidence.
#[test]
fn two_snv_neighbour_is_not_kept_by_the_hamming1_guard() {
    let major = path(0x0bad_c0de_0000_0023, 310);
    let mut minor = major.clone();
    for pos in [5, 6] {
        minor[pos] = if minor[pos] == b'A' { b'C' } else { b'A' };
    }
    let sampled = sampled(&minor);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, minor],
        vec![300, 150],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 1);
}

// Seed protection is unchanged: the second protected seed is kept even though
// the guard rejects it (support 12 is below both abundance floors).
#[test]
fn protected_seed_is_kept_below_the_guard_floors() {
    let (seqs, counts, sampled) = hamming1(0x0bad_c0de_0000_0024, 5, [300, 12]);
    let (kept, _) = select_supported_contigs_with_kmers(seqs, counts, 16, 2, &sampled, None);
    assert_eq!(kept.len(), 2);
}

// The empty sampled map is a test-only wrapper: without read evidence the guard
// cannot claim an auditable omission, so the neighbour stays suppressed.
#[test]
fn empty_sampled_map_never_keeps() {
    let (seqs, counts, _) = hamming1(0x0bad_c0de_0000_0025, 5, [300, 150]);
    let kept = select_supported_contigs(seqs, counts, 16, 0);
    assert_eq!(kept.len(), 1);
}

// Below the audit length floor the guard stays silent: a 100-nt pos-0
// Hamming-1 neighbour remains suppressed despite strong read support.
#[test]
fn short_fragment_hamming1_is_not_kept_by_the_guard() {
    let major = path(0x0bad_c0de_0000_0026, 100);
    let mut minor = major.clone();
    minor[0] = if minor[0] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&minor);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, minor],
        vec![300, 150],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 1);
}
