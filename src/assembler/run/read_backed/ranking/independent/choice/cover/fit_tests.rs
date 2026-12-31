//! The two-path cover's limits at their exact values (output lock, audit B).
use super::Fit;

fn fit(first_only: usize, second_only: usize, novel: usize, union: usize) -> Fit {
    Fit {
        union,
        first_only,
        second_only,
        novel,
        lost_primary: 0,
    }
}

#[test]
fn with_two_thirds_placed_the_shares_are_of_the_placed_pairs() {
    // 100 of 120 pairs placed: each 15% share is of the 100 placed.
    assert!(fit(15, 15, 15, 95).admissible(120, 100));
    // 79 of 120 placed (under two thirds): the same counts fall short of 15% of 120.
    assert!(!fit(15, 15, 15, 95).admissible(120, 79));
    assert!(fit(18, 18, 18, 76).admissible(120, 79));
}

#[test]
fn each_side_counts_the_pairs_only_it_holds() {
    // Masks: path 1 only, path 2 only, both, the primary (path 0) only.
    let f = Fit::count(&[(0b010, 3), (0b100, 5), (0b110, 7), (0b001, 2)], 1, 2, 0);
    assert_eq!((f.union, f.first_only, f.second_only), (15, 3, 5));
    assert_eq!((f.novel, f.lost_primary), (15, 2));
}
