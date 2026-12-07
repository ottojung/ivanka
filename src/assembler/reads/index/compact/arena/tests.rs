use super::{Arena, HitArena, Layout};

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

#[test]
fn singleton_storage_omits_arena_slots_without_losing_hits() {
    let reads = vec![vec![b'A'; 31], vec![b'C'; 31], vec![b'A'; 31]];
    let a = Arena::<u32>::build(&reads, Layout::Compact(8)).unwrap();
    let HitArena::Compact(words, _) = &a.hits else {
        panic!("compact layout");
    };
    assert_eq!(words.len(), 2);
    let key = 0x1555_5555_5555_5555;
    let b = a.buckets.get(&key).unwrap();
    assert_eq!(b.len, 0);
    let mut hits = a.get(&key).unwrap();
    assert_eq!(hits.size_hint(), (1, Some(1)));
    let hit = hits.next().unwrap();
    assert_eq!((hit.read, hit.pos), (1, 0));
    assert_eq!(hits.len(), 0);
    assert!(hits.next().is_none());
    assert_eq!(
        a.get(&0).unwrap().map(|h| h.read).collect::<Vec<_>>(),
        [0, 2]
    );
}

#[test]
fn wide_hits_keep_original_arena_and_order() {
    let reads = vec![vec![b'A'; 31], vec![b'C'; 31], vec![b'A'; 31]];
    let a = Arena::<u32>::build(&reads, Layout::Wide).unwrap();
    let HitArena::Wide(words) = &a.hits else {
        panic!("wide layout");
    };
    assert_eq!(words.len(), 3);
    assert_eq!(
        a.get(&0).unwrap().map(|h| h.read).collect::<Vec<_>>(),
        [0, 2]
    );
    assert_eq!(
        a.get(&0x1555_5555_5555_5555).unwrap().next().unwrap().read,
        1
    );
}
