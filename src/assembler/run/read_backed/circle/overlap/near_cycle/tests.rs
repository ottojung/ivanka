use super::{period::period, rotation::rotate};

fn sequence(mut x: u64, length: usize) -> Vec<u8> {
    (0..length)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

#[test]
fn unique_exact_prefix_supports_imperfect_tail() {
    let core = sequence(713, 3600);
    let mut extended = core.clone();
    extended.extend_from_slice(&core[..300]);
    extended.extend_from_slice(&sequence(919, 500));
    assert_eq!(period(&extended), Some(core.len()));
    let depth = (0..extended.len() - 30)
        .map(|i| i as u32)
        .collect::<Vec<_>>();
    let (s, d) = rotate(&extended, &depth, core.len(), 2000, 31).unwrap();
    assert_eq!(s, [&core[2000..], &core[..2000]].concat());
    assert_eq!(d[1600], depth[0]);
    assert_eq!(d[1590], depth[3590]);
    assert_eq!(period(&core), None);
}

#[test]
fn ambiguous_period_or_unproven_seam_rejected() {
    let core = sequence(713, 3600);
    let mut extended = [&core[..], &core[..], &core[..600]].concat();
    assert_eq!(period(&extended), None);
    extended.truncate(4400);
    extended[3600] = if core[0] == b'A' { b'C' } else { b'A' };
    assert!(rotate(&extended, &vec![1; extended.len() - 30], 3600, 2000, 31).is_none());
}
