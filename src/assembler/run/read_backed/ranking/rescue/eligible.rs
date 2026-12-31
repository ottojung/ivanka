//! Which pool paths the rescue may pair with the emitted contig.
use super::K;

/// At least 95% of the path's windows are covered by read windows.
pub(super) fn covered(len: usize, coverage: usize) -> bool {
    coverage * 100 >= (len - K + 1) * 95
}

#[cfg(test)]
mod tests {
    use super::covered;

    #[test]
    fn exactly_95_percent_of_the_windows_is_enough() {
        // 4,000 windows: 3,800 covered is exactly 95%; 3,799 is not.
        assert!(covered(4030, 3800));
        assert!(!covered(4030, 3799));
        // 4,001 windows: 3,800 covered falls short by under one window.
        assert!(!covered(4031, 3800));
        assert!(!covered(4030, 100));
    }
}
