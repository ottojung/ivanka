use super::*;

#[test]
fn exact_order_across_slabs_including_empty_reads() {
    let mut store = ReadStore::default();
    let mut original = Vec::new();
    for i in 0..100 {
        let n = if i % 7 == 0 { 0 } else { 65535 };
        let read = vec![b"ACGT"[i % 4]; n];
        store.push(&read);
        original.push(read);
    }
    assert!(store.slabs.len() > 1);
    assert_eq!(store.iter().collect::<Vec<_>>(), original);
    assert_eq!(store.len(), 100);
    assert!(store.get(100).is_none());
    assert!(store.pair(25).is_none());
    for (i, pair) in store.pairs().enumerate() {
        assert_eq!(pair, original[i * 4..i * 4 + 4]);
    }
}

#[test]
fn empty_read_at_exact_slab_boundary_retains_valid_id() {
    let mut store = ReadStore::default();
    let read = vec![b'A'; 32768];
    for _ in 0..32 {
        store.push(&read);
    }
    assert_eq!(store.slabs.len(), 1);
    store.push(b"");
    assert_eq!(store.get(32), Some(b"".as_slice()));
    store.push(b"ACGT");
    assert_eq!(store.get(33), Some(b"ACGT".as_slice()));
    assert_eq!(store.get(31), Some(read.as_slice()));
}
