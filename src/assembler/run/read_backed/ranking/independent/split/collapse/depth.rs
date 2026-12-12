//! How many placed pairs bracket each point with margin, and how many
//! pairs lie wholly on each side of it.
use super::MARGIN;

pub(super) struct Profile {
    pub(super) depth: Vec<usize>,
    /// Pairs ending at or before each point.
    pub(super) ends: Vec<usize>,
    /// Pairs starting at or after each point.
    pub(super) starts: Vec<usize>,
}

impl Profile {
    pub(super) fn new(spans: &[(usize, usize)], length: usize) -> Self {
        let mut delta = vec![0i64; length + 2];
        let (mut ends, mut starts) = (vec![0usize; length + 2], vec![0usize; length + 2]);
        for &(lo, hi) in spans.iter().filter(|&&(lo, hi)| lo < hi && hi <= length) {
            ends[hi] += 1;
            starts[lo] += 1;
            if lo + 2 * MARGIN <= hi {
                delta[lo + MARGIN] += 1;
                delta[hi - MARGIN + 1] -= 1;
            }
        }
        let mut running = 0i64;
        let depth = delta[..length]
            .iter()
            .map(|d| {
                running += d;
                running as usize
            })
            .collect();
        for i in 1..=length {
            ends[i] += ends[i - 1];
        }
        for i in (0..length).rev() {
            starts[i] += starts[i + 1];
        }
        Self {
            depth,
            ends,
            starts,
        }
    }

    pub(super) fn mean(&self, from: usize, width: usize) -> usize {
        self.depth[from..from + width].iter().sum::<usize>() / width
    }
}
