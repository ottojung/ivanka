use super::Arena;

#[test]
fn overflow_rebuild_retains_full_counts() {
    let reads = vec![vec![b'A'; 31]; 256];
    assert!(Arena::<u8>::build(&reads).is_none());
    let wide = Arena::<usize>::build(&reads).unwrap();
    assert_eq!(wide.get(&0).unwrap().len(), 256);
    let reads = vec![vec![b'A'; 31]; 255];
    assert_eq!(
        Arena::<u8>::build(&reads).unwrap().get(&0).unwrap().len(),
        255
    );
}

#[test]
fn total_overflow_across_buckets_is_detected() {
    let mut reads = vec![vec![b'A'; 31]; 128];
    reads.extend(vec![vec![b'T'; 31]; 128]);
    assert!(Arena::<u8>::build(&reads).is_none());
    let narrow = Arena::<u32>::build(&reads).unwrap();
    let wide = Arena::<usize>::build(&reads).unwrap();
    assert_eq!(narrow.len(), wide.len());
    for key in narrow.buckets.keys() {
        let a = narrow.get(key).unwrap();
        let b = wide.get(key).unwrap();
        assert_eq!(a.len(), b.len());
        for (x, y) in a.iter().zip(b) {
            assert_eq!((x.read(), x.pos()), (y.read(), y.pos()));
        }
    }
}
