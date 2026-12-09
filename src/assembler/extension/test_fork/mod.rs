use super::extend_forked;
use super::test_fork_library::mixed_reads;

#[test]
fn fork_preserves_minority_haplotype() {
    let mut x = 0x2545F4914F6CDD1D_u64;
    let h0 = (0..200)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect::<Vec<_>>();
    let mut h1 = h0.clone();
    for site in [70, 110, 150] {
        h1[site] = match h0[site] {
            b'A' => b'C',
            _ => b'A',
        };
    }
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
