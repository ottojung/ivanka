use super::ranking::count_unexplained as unexplained;
use super::{path, rc};

fn pair_reads(pairs: &[(Vec<u8>, Vec<u8>)]) -> Vec<Vec<u8>> {
    let mut seqs = Vec::new();
    for (a, b) in pairs {
        seqs.extend([a.clone(), rc(a), b.clone(), rc(b)]);
    }
    seqs
}

#[test]
fn spanning_mate_marks_a_union_shadow_as_explained() {
    let a = path(871, 600);
    let b = path(493, 600);
    let composite = [a.as_slice(), b.as_slice()].concat();
    let spanning = composite[550..700].to_vec();
    let reads = pair_reads(&[
        (a[300..450].to_vec(), b[300..450].to_vec()),
        (spanning, b[100..250].to_vec()),
        (a[0..150].to_vec(), path(1631, 150)),
    ]);
    assert_eq!(unexplained(&composite, &[a, b], &reads), 1);
}

#[test]
fn mates_in_different_retained_contigs_are_still_explained() {
    let a = path(871, 600);
    let b = path(493, 600);
    let composite = [a.as_slice(), b.as_slice()].concat();
    let reads = pair_reads(&[(a[100..250].to_vec(), b[300..450].to_vec())]);
    assert_eq!(unexplained(&composite, &[a, b], &reads), 0);
}

#[test]
fn pair_with_a_mate_outside_the_candidate_is_not_counted() {
    let a = path(871, 600);
    let b = path(493, 600);
    let composite = [a.as_slice(), b.as_slice()].concat();
    let reads = pair_reads(&[
        (composite[550..700].to_vec(), path(1631, 150)),
        (composite[550..700].to_vec(), b[100..250].to_vec()),
    ]);
    assert_eq!(unexplained(&composite, &[a, b], &reads), 1);
}

#[test]
fn ambiguous_candidate_base_uses_exact_containment() {
    let a = path(871, 600);
    let b = path(493, 600);
    let composite = [a.as_slice(), b"N", b.as_slice()].concat();
    let spanning = composite[550..720].to_vec();
    let reads = pair_reads(&[(spanning, b[100..250].to_vec())]);
    assert_eq!(unexplained(&composite, &[a, b], &reads), 1);
}
