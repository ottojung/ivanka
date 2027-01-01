use super::{drop_held, Fork};

fn fork(at: usize) -> Option<Fork> {
    let base = b'C';
    Some(Fork {
        at,
        base,
        support: 6,
    })
}

#[test]
fn an_end_whose_next_bases_the_contig_holds_stops() {
    let seq: Vec<u8> = (0..200).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect();
    // Right: the next 31 bases are bases 50..81 of the contig itself.
    let mut right = (seq[50..90].to_vec(), fork(12));
    let mut left_rc = (b"GGGGCCCCAAAATTTTGGGGCCCCAAAATTTT".to_vec(), fork(3));
    drop_held(&seq, &mut right, &mut left_rc);
    assert!(right.0.is_empty());
    // The cleared end has no fork left to follow into an empty extension.
    assert!(right.1.is_none());
    assert_eq!(left_rc.0.len(), 32);
    assert!(left_rc.1.is_some());
}

#[test]
fn a_short_or_new_extension_is_kept() {
    let seq: Vec<u8> = (0..200).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect();
    let mut right = (seq[50..60].to_vec(), fork(4));
    drop_held(&seq, &mut right, &mut (Vec::new(), None));
    assert_eq!(right.0.len(), 10);
    assert!(right.1.is_some());
}
