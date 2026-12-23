use super::helpers::{near_child, sampled};
use super::*;

#[cfg(feature = "parent-share-experiment")]
#[test]
fn fifteen_percent_of_parent_is_kept_and_fourteen_is_suppressed() {
    let (parent, child) = near_child(40, 540);
    let s = sampled(&parent);
    assert!(!low_share(
        &child,
        15,
        std::slice::from_ref(&parent),
        &[100],
        &s
    ));
    assert!(low_share(&child, 14, &[parent], &[100], &s));
}

#[cfg(feature = "parent-share-experiment")]
#[test]
fn sampled_unique_content_and_empty_sample_fail_open() {
    let (parent, child) = near_child(41, 540);
    let union = parent
        .windows(K)
        .filter_map(canonical_kmer)
        .collect::<HashSet<_>>();
    let unique = child
        .windows(K)
        .filter_map(canonical_kmer)
        .find(|k| !union.contains(k))
        .unwrap();
    let mut s = sampled(&parent);
    s.insert(unique, 1);
    assert!(!low_share(
        &child,
        5,
        std::slice::from_ref(&parent),
        &[100],
        &s
    ));
    assert!(!low_share(&child, 5, &[parent], &[100], &HashMap::new()));
}
