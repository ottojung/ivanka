use super::helpers::{cover, path, sampled};
use super::*;

#[test]
fn committee_union_is_not_one_parent() {
    let a = path(46, 600);
    let b = path(47, 600);
    let c = [a[..300].to_vec(), b[..200].to_vec(), a[..50].to_vec()].concat();
    let v = c.windows(K).filter_map(canonical_kmer).count();
    let (max, union) = (cover(&c, &[&a]).max(cover(&c, &[&b])), cover(&c, &[&a, &b]));
    assert!(max * 20 < v * 17, "max {max} valid {v}");
    assert!(
        union * 20 >= v * 17 && union * 20 < v * 19,
        "union {union} valid {v}"
    );
    let s = sampled(&path(49, 600));
    assert!(!low_share(&c, 5, &[a, b], &[100, 100], &s));
}
