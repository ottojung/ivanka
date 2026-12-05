use super::Index;

fn sequence(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

#[test]
fn repeated_position_is_not_component_ambiguity() {
    let seq = sequence(713, 600);
    let read = &seq[20..170];
    let duplicated = [seq.clone(), seq.clone()].concat();
    let idx = Index::new(&duplicated);
    assert_eq!(idx.unique(read), None);
    assert!(idx.supports_read(read));
}

#[test]
fn terminal_overhang_is_not_required_to_match() {
    let seq = sequence(918, 600);
    let read = [vec![b'N'; 26], seq[..124].to_vec()].concat();
    assert!(Index::new(&seq).supports_read(&read));
    let read = [seq[476..].to_vec(), vec![b'N'; 26]].concat();
    assert!(Index::new(&seq).supports_read(&read));
}

#[test]
fn inconsistent_anchors_and_unrelated_reads_do_not_vote() {
    let seq = sequence(1289, 600);
    let bad = [seq[..60].to_vec(), seq[300..390].to_vec()].concat();
    let idx = Index::new(&seq);
    assert!(!idx.supports_read(&bad));
    assert!(!idx.supports_read(&sequence(32, 150)));
    assert!(!idx.supports_read(&seq[..40]));
}
