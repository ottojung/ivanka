use super::{path, rc, select_supported_contigs_with_kmers};

fn pair(read: &[u8], mate: &[u8]) -> Vec<Vec<u8>> {
    vec![read.to_vec(), rc(read), mate.to_vec(), rc(mate)]
}

fn select(major: Vec<u8>, candidate: Vec<u8>, reads: Option<&[Vec<u8>]>) -> usize {
    select_supported_contigs_with_kmers(
        vec![major, candidate],
        vec![100, 10],
        16,
        0,
        &Default::default(),
        reads,
    )
    .0
    .len()
}

#[test]
fn haplotype_with_a_unique_spanning_pair_is_kept() {
    let major = path(21, 310);
    let mut alt = major[..155].to_vec();
    alt.extend(path(23, 40));
    alt.extend_from_slice(&major[155..]);
    let spanning = pair(&alt[120..220], &major[60..160]);
    assert_eq!(select(major, alt, Some(&spanning)), 2);
}

#[test]
fn absent_reads_fail_open() {
    let major = path(31, 310);
    let mut candidate = major.clone();
    candidate.extend(path(37, 40));
    assert_eq!(select(major, candidate, None), 2);
}

#[test]
fn one_snv_haplotype_with_unique_spanning_read_is_kept() {
    let major = path(81, 310);
    let mut alt = major.clone();
    alt[155] = if alt[155] == b'A' { b'C' } else { b'A' };
    let spanning = pair(&alt[120..220], &major[20..120]);
    assert_eq!(select(major, alt, Some(&spanning)), 2);
}

#[test]
fn two_snv_haplotype_with_unique_spanning_read_is_kept() {
    let major = path(91, 310);
    let mut alt = major.clone();
    for at in [100, 200] {
        alt[at] = if alt[at] == b'A' { b'C' } else { b'A' };
    }
    let spanning = pair(&alt[60..270], &major[20..100]);
    assert_eq!(select(major, alt, Some(&spanning)), 2);
}
