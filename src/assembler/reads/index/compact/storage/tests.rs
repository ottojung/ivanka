use super::{Hit, HitArena, Layout, WideHit};
#[test]
fn adaptive_layout_and_full_width_round_trip() {
    assert_eq!(std::mem::size_of::<WideHit>(), 6);
    for (id, pos, bits) in [
        (0, 0, 1),
        (0x00ff_ffff, 255, 8),
        (0x007f_ffff, 511, 9),
        (65535, 65535, 16),
    ] {
        let l = Layout::for_bounds(id as usize, pos as usize);
        assert_eq!(l, Layout::Compact(bits));
        let mut a = HitArena::new(3, l);
        a.set(1, Hit { read: id, pos });
        let mut h = a.range(1, 2);
        assert_eq!(h.len(), 2);
        let x = h.next().unwrap();
        assert_eq!((x.read, x.pos), (id, pos));
        assert_eq!(h.len(), 1);
    }
    let l = Layout::for_bounds(u32::MAX as usize, u16::MAX as usize);
    assert_eq!(l, Layout::Wide);
    let mut a = HitArena::new(1, l);
    a.set(
        0,
        Hit {
            read: u32::MAX,
            pos: u16::MAX,
        },
    );
    let x = a.range(0, 1).next().unwrap();
    assert_eq!((x.read, x.pos), (u32::MAX, u16::MAX));
}

#[test]
fn inline_word_can_use_every_bit_including_zero_and_max() {
    let a = HitArena::new(0, Layout::Compact(16));
    for (id, pos) in [(0, 0), (65535, 65535)] {
        let word = a.inline_word(Hit { read: id, pos }).unwrap();
        let mut iter = a.bucket(word, 0);
        assert_eq!(iter.len(), 1);
        let hit = iter.next().unwrap();
        assert_eq!((hit.read, hit.pos), (id, pos));
        assert_eq!(iter.len(), 0);
        assert!(iter.next().is_none());
    }
}
