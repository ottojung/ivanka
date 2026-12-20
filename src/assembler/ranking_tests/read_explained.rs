use super::{path, rc, select_supported_contigs_with_kmers};

fn pair(read: &[u8], mate: &[u8]) -> Vec<Vec<u8>> {
    vec![read.to_vec(), rc(read), mate.to_vec(), rc(mate)]
}

fn shared_reads(major: &[u8]) -> Vec<Vec<u8>> {
    [
        pair(&major[40..140], &major[120..220]),
        pair(&major[60..160], &major[140..240]),
    ]
    .concat()
}

#[test]
fn read_explained_extension_is_suppressed_below_the_kmer_rule() {
    let major = path(7, 310);
    let mut candidate = major.clone();
    candidate.extend(path(11, 40));
    let reads = shared_reads(&major);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, candidate],
        vec![100, 10],
        16,
        0,
        &Default::default(),
        Some(&reads),
    );
    assert_eq!(kept.len(), 1);
}

#[test]
fn protected_seed_is_never_read_explained_away() {
    let major = path(9, 310);
    let mut seed = major.clone();
    seed.extend(path(13, 40));
    let reads = shared_reads(&major);
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, seed],
        vec![100, 10],
        16,
        2,
        &Default::default(),
        Some(&reads),
    );
    assert_eq!(kept.len(), 2);
}
