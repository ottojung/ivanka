//! Canonical 31-mer measures shared by the H4 append policy.
use super::rc;
use std::collections::HashSet;

pub(super) const NEAR: f64 = 0.95;

pub(super) fn containment(a: &HashSet<u64>, b: &HashSet<u64>) -> f64 {
    if a.is_empty() {
        return 0.0;
    }
    a.intersection(b).count() as f64 / a.len() as f64
}

pub(super) fn jaccard(a: &HashSet<u64>, b: &HashSet<u64>) -> f64 {
    let common = a.intersection(b).count();
    let union = a.len() + b.len() - common;
    if union == 0 {
        0.0
    } else {
        common as f64 / union as f64
    }
}

pub(super) fn canonical(seq: &[u8]) -> Vec<u8> {
    let reverse = rc(seq);
    if seq <= reverse.as_slice() {
        seq.to_vec()
    } else {
        reverse
    }
}
