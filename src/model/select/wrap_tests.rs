use super::{add_unwrapped, near_wrap, wrap, MIN_WRAP};

#[test]
fn a_repeated_start_at_the_end_is_offered_without_it() {
    let mut x = 11u64;
    let core: Vec<u8> = (0..300)
        .map(|_| {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect();
    let wrapped = [&core[..], &core[..100]].concat();
    assert_eq!(wrap(&wrapped), Some(100));
    assert_eq!(wrap(&[&core[..], &core[..MIN_WRAP - 1]].concat()), None);
    let mut all = vec![wrapped, core.clone()];
    add_unwrapped(&mut all, false);
    // The trimmed copy is already there, so nothing is added twice.
    assert_eq!(all.len(), 2);
    let mut all = vec![[&core[..], &core[..100]].concat()];
    add_unwrapped(&mut all, false);
    assert_eq!(all[1], core);
}

#[test]
fn a_start_copied_with_one_change_in_fifty_is_a_near_wrap() {
    let mut x = 5u64;
    let core: Vec<u8> = (0..1200)
        .map(|_| {
            x = x.wrapping_mul(0x5851_F42D_4C95_7F2D).wrapping_add(1);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect();
    let mut copy = core[..500].to_vec();
    for i in (0..500).step_by(50) {
        copy[i] = if copy[i] == b'A' { b'C' } else { b'A' };
    }
    let wrapped = [&core[..], &copy[..]].concat();
    assert_eq!(wrap(&wrapped), None);
    assert_eq!(near_wrap(&wrapped), Some(500));
    let mut all = vec![wrapped.clone()];
    add_unwrapped(&mut all, true);
    assert_eq!(all[1], core);
    // One more change is too many.
    let mut worse = wrapped;
    worse[1200 + 25] = if worse[1225] == b'A' { b'C' } else { b'A' };
    assert_eq!(near_wrap(&worse).filter(|&n| n >= 490), None);
}
