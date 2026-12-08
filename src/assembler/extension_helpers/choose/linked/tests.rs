use super::choose_extension;
use super::choose_linked_extension;
use std::collections::HashSet;

#[test]
fn prior_mate_not_same_read_breaks_raw_tie() {
    let suffixes = [b"AC", b"AC", b"TC", b"TG"];
    let ids = [0, 2, 4, 6];
    assert_eq!(choose_extension(&suffixes, 1, 1, 2), b"AC");
    assert_eq!(
        choose_linked_extension(&suffixes, &ids, &HashSet::from([5, 7]), 1, 1, 2),
        b"TC"
    );
    assert_eq!(
        choose_linked_extension(&suffixes, &ids, &HashSet::from([4, 6]), 1, 1, 2),
        b"AC"
    );
}

#[test]
fn raw_majority_coverage_ratio_and_length_are_unchanged() {
    let suffixes = [b"AC", b"AC", b"AC", b"TC", b"TC"];
    let ids = [0, 2, 4, 6, 8];
    let history = HashSet::from([7, 9]);
    for (cov, ratio, max) in [(3, 1, 2), (4, 1, 2), (1, 2, 2), (1, 1, 1)] {
        assert_eq!(
            choose_linked_extension(&suffixes, &ids, &history, cov, ratio, max),
            choose_extension(&suffixes, cov, ratio, max)
        );
    }
}

#[test]
fn no_linkage_matches_default_for_varied_suffixes_and_gates() {
    let suffixes = [b"ATN".as_slice(), b"GT", b"ACGA", b"TC", b"", b"GN"];
    let ids = [0, 1, 2, 3, 4, 5];
    for cov in 1..=4 {
        for ratio in 1..=4 {
            for max in 0..=5 {
                assert_eq!(
                    choose_linked_extension(&suffixes, &ids, &HashSet::new(), cov, ratio, max),
                    choose_extension(&suffixes, cov, ratio, max)
                );
            }
        }
    }
}
