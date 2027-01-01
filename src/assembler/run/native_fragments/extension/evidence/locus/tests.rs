//! The MAS mate window at its exact size (output lock, beta.1 sample).
#[test]
fn a_mate_may_start_exactly_1000_letters_from_the_end() {
    let mut x = 81u64;
    let contig: Vec<u8> = (0..1500)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect();
    assert_eq!(super::unique(&contig, &contig[500..560]), Some(500));
    assert_eq!(super::unique(&contig, &contig[499..559]), None);
}
