#![cfg(feature = "phase-variant-append-experiment")]

use super::measure::CAP;
use super::select;

fn rc(seq: &[u8]) -> Vec<u8> {
    let comp = |b: &u8| match b {
        b'A' => b'T',
        b'C' => b'G',
        b'G' => b'C',
        _ => b'A',
    };
    seq.iter().rev().map(comp).collect()
}

fn seq(seed: u32, len: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(len);
    let mut x = seed | 1;
    for _ in 0..len {
        x = x.wrapping_mul(1664525).wrapping_add(1013904223);
        out.push(b"ACGT"[(x >> 16) as usize % 4]);
    }
    out
}

#[test]
fn divergent_variants_are_ordered_by_support() {
    let a = seq(1, 700);
    let b = seq(2, 700);
    let kept = select(&[(a.clone(), 10), (b.clone(), 30)], &[]);
    assert_eq!(kept, vec![(b, 30), (a, 10)]);
}

#[test]
fn near_copies_collapse_to_max_support() {
    let a = seq(3, 700);
    let near = a[..680].to_vec();
    let kept = select(&[(a.clone(), 10), (near, 40), (rc(&a), 20)], &[]);
    assert_eq!(kept.len(), 1);
    assert_eq!(kept[0].1, 40);
}

#[test]
fn emitted_copies_and_short_sequences_are_dropped() {
    let a = seq(4, 700);
    let short = seq(5, 100);
    assert!(select(&[(a.clone(), 9), (short, 99)], &[a]).is_empty());
}

#[test]
fn cap_limits_accepted_variants() {
    let all: Vec<_> = (0..CAP + 2)
        .map(|i| (seq(10 + 2 * i as u32, 700), 1))
        .collect();
    assert_eq!(select(&all, &[]).len(), CAP);
}
