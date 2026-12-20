use super::{path, rc, select_supported_contigs_with_kmers};

#[test]
fn reads_that_do_not_cover_the_candidate_fail_open() {
    let major = path(41, 310);
    let mut candidate = major.clone();
    candidate.extend(path(43, 40));
    let unrelated = vec![path(47, 100), path(53, 100), path(59, 100), path(61, 100)];
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![major, candidate],
        vec![100, 10],
        16,
        0,
        &Default::default(),
        Some(&unrelated),
    );
    assert_eq!(kept.len(), 2);
}

#[test]
fn first_contig_with_reads_is_never_suppressed() {
    let only = path(71, 200);
    let reads = vec![
        only[20..120].to_vec(),
        rc(&only[20..120]),
        only[60..160].to_vec(),
        rc(&only[60..160]),
    ];
    let (kept, _) = select_supported_contigs_with_kmers(
        vec![only],
        vec![50],
        16,
        0,
        &Default::default(),
        Some(&reads),
    );
    assert_eq!(kept.len(), 1);
}
