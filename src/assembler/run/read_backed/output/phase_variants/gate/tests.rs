use super::{near_copy, rc, two_haplotypes};

/// A deterministic pseudo-random sequence, so k-mers do not repeat.
fn seq(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(state >> 62) as usize]
        })
        .collect()
}

/// Copy of `base` with a substitution every `step` bases.
fn mutate(base: &[u8], step: usize) -> Vec<u8> {
    let mut out = base.to_vec();
    out.iter_mut()
        .step_by(step)
        .for_each(|b| *b = if *b == b'A' { b'C' } else { b'A' });
    out
}

fn entries(seqs: &[Vec<u8>]) -> Vec<(String, Vec<u8>)> {
    seqs.iter().map(|s| (">c".to_string(), s.clone())).collect()
}

#[test]
fn two_distinct_full_contigs_skip_novels() {
    let a = seq(1, 2000);
    assert!(two_haplotypes(&entries(&[a.clone(), mutate(&a, 40)]), &[a]));
}

#[test]
fn one_full_contig_keeps_novels() {
    let a = seq(2, 2000);
    let short = mutate(&a[..900], 40);
    assert!(!two_haplotypes(
        &entries(&[a.clone(), short]),
        &[mutate(&a, 40)]
    ));
}

#[test]
fn reverse_duplicate_is_not_a_second_haplotype() {
    let a = seq(3, 2000);
    assert!(!two_haplotypes(
        &entries(&[a.clone(), rc(&a)]),
        &[mutate(&a, 40)]
    ));
}

#[test]
fn near_copy_distinguishes_a_copy_from_a_diverged_path() {
    let a = seq(4, 2000);
    assert!(near_copy(&a, &entries(&[mutate(&a, 200)])));
    assert!(!near_copy(&a, &entries(&[seq(5, 2000)])));
}
