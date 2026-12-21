use super::append_pair;

fn emitted() -> Vec<(String, Vec<u8>)> {
    vec![(
        ">primary".to_string(),
        b"ACGTACGTACGTACGTACGTACGTACGTACGT".repeat(40),
    )]
}

#[test]
fn rejects_a_rotated_near_copy() {
    let mut contigs = emitted();
    let original = contigs[0].1.clone();
    let rotated = [&original[400..], &original[..400]].concat();
    append_pair(&mut contigs, vec![rotated], 10);
    assert_eq!(
        contigs.len(),
        1,
        "a rotation of an emitted contig adds no haplotype"
    );
}

#[test]
fn keeps_a_distinct_sequence() {
    let mut contigs = emitted();
    let distinct = b"TTGACCGATTACGATCGGATCCGATTACGATTGCAGCTA".repeat(40);
    append_pair(&mut contigs, vec![distinct.clone()], 10);
    assert_eq!(contigs.len(), 2);
    assert_eq!(contigs[1].1, distinct);
}

#[test]
fn respects_the_cap() {
    let mut contigs = emitted();
    let distinct = b"TTGACCGATTACGATCGGATCCGATTACGATTGCAGCTA".repeat(40);
    append_pair(&mut contigs, vec![distinct], 1);
    assert_eq!(contigs.len(), 1);
}
