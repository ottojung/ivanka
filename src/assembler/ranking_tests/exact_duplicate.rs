use super::*;

// Positive: a non-seed exact duplicate adds no sequence and is withheld even
// when it is an auditable Hamming-1 neighbour of a different retained contig.
#[test]
fn exact_duplicate_is_suppressed_even_when_unauditable() {
    let a = path(0x0e0d_0001, 310);
    let mut b = a.clone();
    b[5] = if b[5] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&b);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![a.clone(), b, a.clone()],
        vec![600, 300, 150],
        16,
        0,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 2);
    assert_eq!(kept.iter().filter(|seq| **seq == a).count(), 1);
}

// Negative: supplied seeds are never withheld, duplicates included.
#[test]
fn exact_duplicate_seed_is_kept() {
    let a = path(0x0e0d_0002, 310);
    let sampled = sampled(&a);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![a.clone(), a],
        vec![600, 150],
        16,
        2,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 2);
}

// Negative: a genuine two-SNV read-supported haplotype is not an exact
// duplicate and stays in the output.
#[test]
fn true_two_snv_haplotype_is_not_suppressed() {
    let major = path(0x0e0d_0003, 310);
    let mut minor = major.clone();
    for pos in [100, 200] {
        minor[pos] = if minor[pos] == b'A' { b'C' } else { b'A' };
    }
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
