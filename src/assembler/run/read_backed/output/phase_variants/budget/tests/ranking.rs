use super::select;
use super::{entries, seq};

#[test]
fn a_low_attribution_candidate_is_rejected() {
    let a = seq(1, 3000);
    let b = seq(2, 3000);
    let c = seq(3, 3000);
    let mut mosaic = a[..1200].to_vec();
    mosaic.extend_from_slice(&b[..1200]);
    mosaic.extend_from_slice(&c[..600]);
    let variants = vec![(mosaic, true)];
    let mask = select(&variants, &entries(&[a, b, c]), 8);
    assert!(!mask[0]);
}

#[test]
fn the_better_attributed_candidate_wins_the_only_slot() {
    let a = seq(4, 3000);
    let b = seq(5, 3000);
    let weak = {
        let mut s = a[..1500].to_vec();
        s.extend_from_slice(&b[..1500]);
        s
    };
    let strong = a[100..2900].to_vec();
    let variants = vec![(weak, true), (strong, true)];
    let mask = select(&variants, &entries(&[a]), 1);
    assert_eq!(mask, vec![false, true]);
}

#[test]
fn a_chained_candidate_is_rejected() {
    let a = seq(8, 3000);
    let better = a.clone();
    let worse = {
        let mut s = a.clone();
        for i in (0..s.len()).step_by(40) {
            s[i] = if s[i] == b'A' { b'C' } else { b'A' };
        }
        s
    };
    let variants = vec![(worse, true), (better, true)];
    let mask = select(&variants, &entries(&[a]), 8);
    assert_eq!(mask, vec![false, true]);
}

#[test]
fn no_slots_admits_nothing() {
    let a = seq(9, 3000);
    let variants = vec![(a[50..2950].to_vec(), true)];
    let mask = select(&variants, &entries(&[a]), 0);
    assert_eq!(mask, vec![false]);
}
