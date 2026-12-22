use super::propose::rank;
use super::scan::proposals;
use super::K;

const LEFT: &[u8] = b"ACGTTGCAAGTCCTAGCTAGCTAGGCTAACG";
const RIGHT: &[u8] = b"TTGACCGTATCGGATCCGATCGATCGGATCA";

fn records() -> Vec<(String, Vec<u8>)> {
    vec![
        ("left".into(), LEFT.to_vec()),
        ("right".into(), RIGHT.to_vec()),
    ]
}

fn reads(gap: &[u8], count: u32) -> impl Fn(&[u8]) -> Vec<(Vec<u8>, u32)> {
    let mut suffix = gap.to_vec();
    suffix.extend_from_slice(&RIGHT[..K]);
    move |contig: &[u8]| {
        if contig != LEFT {
            return Vec::new();
        }
        (0..count).map(|id| (suffix.clone(), id)).collect()
    }
}

#[test]
fn observes_a_gap() {
    let found = rank(proposals(&records(), 96, reads(b"GG", 5)));
    assert_eq!(found.len(), 1);
    assert_eq!((found[0].left, found[0].right, found[0].support), (0, 1, 5));
    assert_eq!(found[0].gap, b"GG");
}

#[test]
fn rejects_few_reads_and_long_gaps() {
    assert!(proposals(&records(), 96, reads(b"GG", 4)).is_empty());
    assert!(proposals(&records(), 1, reads(b"GG", 5)).is_empty());
}
