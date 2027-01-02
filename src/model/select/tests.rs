use super::{description, rc, Shared};

fn seq(len: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

#[test]
fn shared_rows_give_the_direct_description_cost() {
    let a = seq(900, 3);
    let b = [&a[200..700], &seq(300, 4)[..]].concat();
    let c = rc(&a[100..400]);
    let d = seq(40, 5);
    let all = vec![a, b, c, d];
    let shared = Shared::new(&all);
    for i in 0..all.len() {
        for mask in 0..16usize {
            let known: Vec<usize> = (0..all.len())
                .filter(|&j| mask >> j & 1 == 1 && j != i)
                .collect();
            let refs: Vec<&[u8]> = known.iter().map(|&j| all[j].as_slice()).collect();
            assert_eq!(
                shared.description(i, &known, 123),
                description(&all[i], &refs, 123)
            );
        }
    }
}

#[test]
fn a_start_copied_with_a_deletion_every_hundred_letters_is_a_gapped_wrap() {
    let core = seq(1400, 9);
    let copy: Vec<u8> = (0..600)
        .filter(|i| i % 100 != 50)
        .map(|i| core[i])
        .collect();
    // A contig shorter than the least wrap has none (and must not panic).
    assert_eq!(super::wrap::gapped(&core[..100], 256, 50), None);
    let found = super::wrap::gapped(&[&core[..], &copy[..]].concat(), 256, 50);
    assert_eq!(found, Some(copy.len()));
    // A tail that only starts like the contig is no wrap.
    let other = [&core[..31], &core[700..1000]].concat();
    assert_eq!(
        super::wrap::gapped(&[&core[..], &other[..]].concat(), 256, 50),
        None
    );
}

