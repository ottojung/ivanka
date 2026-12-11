use super::helpers::{entry, rand_seq, repeat_pair};
use super::trim_repeat;

#[test]
fn trims_repeat_collapsed_pair() {
    let (high, low, _) = repeat_pair();
    let mut entries = vec![entry(high), entry(low)];
    trim_repeat(&mut entries);
    assert_eq!(entries.len(), 2);
    let total: usize = entries.iter().map(|e| e.1.len()).sum();
    assert!(total < 8400 - 100 && total > 8400 - 255, "total {total}");
}

#[test]
fn leaves_disjoint_pair_unchanged() {
    let mut entries = vec![entry(rand_seq(1, 4000)), entry(rand_seq(2, 4000))];
    let before = entries.clone();
    trim_repeat(&mut entries);
    assert_eq!(entries, before);
}

#[test]
fn leaves_strong_overlap_unchanged() {
    // An exact terminal overlap is genuine shared sequence, not a repeat
    // artifact: truncating it would discard alignable bases.
    let repeat = rand_seq(6, 560);
    let mut x = rand_seq(1, 4000);
    x.extend_from_slice(&repeat);
    let mut y = repeat;
    y.extend(rand_seq(2, 4000));
    let mut entries = vec![entry(x), entry(y)];
    let before = entries.clone();
    trim_repeat(&mut entries);
    assert_eq!(entries, before);
}

#[test]
fn leaves_three_contigs_unchanged() {
    let (high, low, _) = repeat_pair();
    let mut entries = vec![entry(high), entry(low), entry(rand_seq(3, 3000))];
    let before = entries.clone();
    trim_repeat(&mut entries);
    assert_eq!(entries, before);
}
