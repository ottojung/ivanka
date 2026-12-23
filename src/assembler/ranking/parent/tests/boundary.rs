use super::helpers::{near_child, path, sampled};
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

#[cfg(feature = "parent-share-experiment")]
#[test]
fn parent_support_is_the_maximum_among_best_explaining_parents() {
    let child = path(50, 570);
    let low = child[..540].to_vec();
    let mut high = child[..540].to_vec();
    high.extend(path(51, 360));
    let s = sampled(&child[..540]);
    assert!(low_share(&child, 14, &[low, high], &[70, 100], &s));
}
