//! Counts at each possible full-window start and on the two outer flanks.
pub(super) struct Counts {
    pub(super) windows: Vec<i64>,
    pub(super) left: Vec<usize>,
    pub(super) right: Vec<usize>,
}

pub(super) fn build(spans: &[(usize, usize)], length: usize, width: usize) -> Counts {
    let mut windows = vec![0i64; length + 2];
    let mut left = vec![0usize; length + 2];
    let mut right = vec![0usize; length + 2];
    for &(lo, hi) in spans {
        if lo >= hi || hi > length {
            continue;
        }
        left[hi] += 1;
        right[lo] += 1;
        if hi - lo >= width {
            windows[lo] += 1;
            windows[hi - width + 1] -= 1;
        }
    }
    for i in 1..=length {
        windows[i] += windows[i - 1];
        left[i] += left[i - 1];
    }
    for i in (0..length).rev() {
        right[i] += right[i + 1];
    }
    Counts {
        windows,
        left,
        right,
    }
}
