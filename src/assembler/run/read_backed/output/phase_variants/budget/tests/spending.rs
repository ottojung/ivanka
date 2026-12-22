use super::select;
use super::{entries, seq};

#[test]
fn the_budget_bounds_total_unattributed_mass() {
    let a = seq(6, 3000);
    let b = seq(7, 3000);
    let first = {
        let mut s = a[..2400].to_vec();
        s.extend_from_slice(&b[..600]);
        s
    };
    let second = {
        let mut s = a[..1800].to_vec();
        s.extend_from_slice(&b[1300..2500]);
        s
    };
    let variants = vec![(first, true), (second, true)];
    let mask = select(&variants, &entries(&[a, b]), 8);
    assert_eq!(mask, vec![true, false]);
}

#[test]
fn a_half_attributed_candidate_fits_the_whole_budget() {
    let a = seq(10, 3000);
    let b = seq(11, 3000);
    let mut half = a[..1700].to_vec();
    half.extend_from_slice(&b[..1300]);
    let variants = vec![(half, true)];
    let mask = select(&variants, &entries(&[a, b]), 8);
    assert_eq!(mask, vec![true]);
}

#[test]
fn a_second_half_attributed_candidate_exceeds_the_budget() {
    let a = seq(12, 3000);
    let b = seq(13, 3000);
    let first = {
        let mut s = a[..1800].to_vec();
        s.extend_from_slice(&b[..1200]);
        s
    };
    let second = {
        let mut s = a[..1500].to_vec();
        s.extend_from_slice(&b[1300..2800]);
        s
    };
    let variants = vec![(first, true), (second, true)];
    let mask = select(&variants, &entries(&[a, b]), 8);
    assert_eq!(mask.iter().filter(|&&m| m).count(), 1);
}
