use super::nesting::variant;
use super::{excess, haplotype, nest, polish, reads};

#[test]
fn alternate_already_inside_is_unchanged() {
    let h = haplotype(1200);
    let v = variant(&h);
    let reads = reads(&h, &[], 10);
    let alternate = v[100..1000].to_vec();
    let mut entries = vec![
        (">a".to_string(), h[..1150].to_vec()),
        (">b".to_string(), alternate.clone()),
    ];
    polish(&mut entries, &reads);
    assert_eq!(entries[1].1, alternate);
}

fn dna(len: usize, mut x: u64) -> Vec<u8> {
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
fn a_start_is_cut_back_only_by_less_than_300_letters() {
    let primary = dna(1000, 51);
    let start = |extra: usize| [dna(extra, 52), primary[..700].to_vec()].concat();
    assert_eq!(excess(&start(270), &primary), Some(290));
    assert_eq!(excess(&start(285), &primary), None);
}

#[test]
fn contigs_under_600_letters_are_not_nested() {
    let primary = dna(1000, 51);
    let short = [dna(10, 53), primary[..589].to_vec()].concat();
    let mut entries = vec![
        (">a".to_string(), primary.clone()),
        (">b".to_string(), short.clone()),
    ];
    nest(&mut entries, 0);
    assert_eq!(entries[1].1, short);
    let mut entries = vec![
        (">a".to_string(), primary[..599].to_vec()),
        (">b".to_string(), [dna(10, 53), primary.clone()].concat()),
    ];
    nest(&mut entries, 0);
    assert_eq!(entries[1].1.len(), 1010);
}
