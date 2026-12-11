use super::helpers::{entry, mutate, rand_seq};
use super::trim_repeat;

#[test]
fn leaves_strain_pair_unchanged() {
    // Exact shared terminal repeat, but the bodies are the same
    // sequence at 1% divergence: shared k-mers throughout must
    // trip the guard and refuse the join.
    let body = rand_seq(5, 4000);
    let repeat = rand_seq(6, 560);
    let mut x = body.clone();
    x.extend_from_slice(&repeat);
    let mut y = repeat.clone();
    y.extend_from_slice(&mutate(&body, 41, 100));
    let mut entries = vec![entry(x), entry(y)];
    let before = entries.clone();
    trim_repeat(&mut entries);
    assert_eq!(entries, before);
}
