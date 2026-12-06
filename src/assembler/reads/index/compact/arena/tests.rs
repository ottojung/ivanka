use super::{Arena, Layout};

#[test]
fn narrow_bucket_or_total_overflow_never_truncates() {
    let r = vec![vec![b'A'; 150]; 30];
    assert!(Arena::<u8>::build(&r, Layout::Compact(8)).is_none());
    let wide = Arena::<usize>::build(&r, Layout::Compact(8)).unwrap();
    let hits: Vec<_> = wide.get(&0).unwrap().collect();
    assert_eq!(hits.first().unwrap().read, 0);
    assert_eq!(hits.last().unwrap().read, 29);
    assert!(hits.len() > 255);
}
