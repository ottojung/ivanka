use super::nest::{excess, nest};
use super::{polish, rc, Reads};

mod caps;
mod controls;
mod library;
mod nested_controls;
mod nesting;
mod repeat;
use library::reads;

fn haplotype(len: usize) -> Vec<u8> {
    let mut x = 0x2545F4914F6CDD1D_u64;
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
fn extends_unanimous_terminal_overhang() {
    let h = haplotype(1200);
    let reads = reads(&h, &[], 10);
    let mut entries = vec![(">a".to_string(), h[..1100].to_vec())];
    polish(&mut entries, &reads);
    assert_eq!(entries.len(), 1);
    assert!(
        entries[0].1.len() > 1150,
        "terminal polish recovers the tail"
    );
    assert!(
        h.starts_with(&entries[0].1),
        "extension stays on the haplotype"
    );
}
