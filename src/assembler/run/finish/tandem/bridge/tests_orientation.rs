use super::scan::proposals;
use super::{rc, K};

const LEFT: &[u8] = b"ACGTTGCAAGTCCTAGCTAGCTAGGCTAACG";
const RIGHT: &[u8] = b"TTGACCGTATCGGATCCGATCGATCGGATCA";

#[test]
fn finds_the_other_orientation() {
    let flipped = rc(&RIGHT[..K]);
    let overhangs = move |contig: &[u8]| {
        if contig != LEFT {
            return Vec::new();
        }
        (0..5)
            .map(|id| {
                let mut suffix = b"T".to_vec();
                suffix.extend_from_slice(&flipped);
                (suffix, id)
            })
            .collect()
    };
    let records = vec![
        ("left".into(), LEFT.to_vec()),
        ("right".into(), RIGHT.to_vec()),
    ];
    let found = proposals(&records, 96, overhangs);
    assert_eq!(found.len(), 1);
    assert!(found[0].flipped);
    assert_eq!(found[0].gap, b"T");
}
