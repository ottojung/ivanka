use super::test_fork_library::mixed_reads;
pub(super) use super::{extend_forked, rc, Reads};
mod fragments;
mod mate;
mod mixture;
mod switches;

fn haplotypes(len: usize, sites: &[usize]) -> (Vec<u8>, Vec<u8>) {
    let mut x = 0x2545F4914F6CDD1D_u64;
    let mut h0 = Vec::with_capacity(len);
    for _ in 0..len {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        h0.push(b"ACGT"[(x & 3) as usize]);
    }
    let mut h1 = h0.clone();
    for &site in sites {
        h1[site] = if h0[site] == b'A' { b'C' } else { b'A' };
    }
    (h0, h1)
}

#[test]
fn fork_preserves_minority_haplotype() {
    let (h0, h1) = haplotypes(200, &[70, 110, 150]);
    let reads = mixed_reads(&h0, &h1);
    let done = extend_forked(h0[..31].to_vec(), &reads, 4, 1);
    assert_eq!(done.seq, h0[..done.seq.len()], "primary stays majority");
    let (alternate, support) = done.alternate.expect("minority allele must fork");
    assert!(support > 0);
    for site in [70, 110, 150] {
        assert_eq!(
            alternate[site], h1[site],
            "alt keeps minority phase at {site}"
        );
    }
    assert!(alternate.len() >= 180);
}

#[cfg(feature = "late-fork-append-experiment")]
#[test]
fn late_forks_grow_downstream_alternates() {
    let (h0, h1) = haplotypes(3000, &[500, 1500, 2500]);
    let reads = mixed_reads(&h0, &h1);
    let done = extend_forked(h0[..31].to_vec(), &reads, 4, 1);
    assert!(!done.late_alternates.is_empty());
    let late: Vec<&Vec<u8>> = done.late_alternates.iter().map(|(s, _)| s).collect();
    assert!(late.iter().any(|a| a.get(1500) == h1.get(1500)));
    assert!(late.iter().any(|a| a.get(2500) == h1.get(2500)));
}
