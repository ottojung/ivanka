use super::repeat::represented;

const LEFT: &[u8] = b"ACGTTGCAAGTCCTAGCTAGCTAGGCTAACG";
const RIGHT: &[u8] = b"TTGACCGTATCGGATCCGATCGATCGGATCA";

#[test]
fn only_an_equivalent_contig_represents_a_join() {
    let mut joined = LEFT.to_vec();
    joined.extend_from_slice(b"GG");
    joined.extend_from_slice(RIGHT);
    assert!(represented(&joined, &joined));
    // Neither parent alone covers both halves.
    assert!(!represented(&joined, LEFT));
    assert!(!represented(&joined, RIGHT));
}
