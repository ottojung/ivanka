//! The limits on which pool paths, and which pairs of them, the rescue may use.
#[cfg(test)]
use super::support::fit;
use super::support::Fit;
use super::K;

/// One output of at least 500 letters, and at least two paths in the pool.
pub(super) fn worth_rescuing(outputs: usize, pool: usize, len: usize) -> bool {
    !(outputs != 1 || pool < 2 || len < 500)
}

/// At least 95% of the path's windows are covered by read windows.
pub(super) fn covered(len: usize, coverage: usize) -> bool {
    coverage * 100 >= (len - K + 1) * 95
}

/// Two paths within 4:5 of each other's length.
pub(super) fn comparable(x: usize, y: usize) -> bool {
    x.min(y) * 5 >= x.max(y) * 4
}

/// The pair explains 90% of the placed pairs, and its smaller side alone 10% of all.
pub(super) fn explains(fit: &Fit, placed: usize, total: usize) -> bool {
    fit.union * 100 >= placed * 90 && fit.smaller * 100 >= total * 10
}

#[cfg(test)]
mod tests {
    use super::{comparable, covered, explains, fit, worth_rescuing, Fit};

    #[test]
    fn exactly_95_percent_of_the_windows_is_enough() {
        // 4,000 windows: 3,800 covered is exactly 95%; 3,799 is not.
        assert!(covered(4030, 3800));
        assert!(!covered(4030, 3799));
        // 4,001 windows: 3,800 covered falls short by under one window.
        assert!(!covered(4031, 3800));
        assert!(!covered(4030, 100));
    }

    #[test]
    fn pairs_at_exactly_four_fifths_and_ninety_percent_are_tried() {
        assert!(comparable(800, 1000) && comparable(1000, 800));
        let at = Fit {
            union: 90,
            smaller: 10,
            ..Fit::default()
        };
        assert!(explains(&at, 100, 100));
    }

    #[test]
    fn the_smaller_side_counts_the_pairs_only_one_path_holds() {
        // Pairs on path 1 only, on path 2 only, and on both.
        let f = fit(&[(0b010, 3), (0b100, 5), (0b110, 7)], 1, 2);
        assert_eq!((f.union, f.smaller), (15, 3));
    }

    #[test]
    fn one_output_of_500_letters_and_a_pool_of_two() {
        assert!(worth_rescuing(1, 2, 500));
        assert!(!worth_rescuing(1, 1, 9000) && !worth_rescuing(2, 5, 9000));
        assert!(!worth_rescuing(1, 5, 499) && !worth_rescuing(0, 5, 0));
    }
}
