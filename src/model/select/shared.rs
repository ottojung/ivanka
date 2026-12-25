use super::rc;
use std::collections::HashSet;

/// Shared-sequence anchor, as in `cost::description`.
const A: usize = 21;

/// For every contig `i` and every contig `j`, the windows of `i` whose
/// `A`-mer occurs in `j` or its reverse complement, as bit sets. The
/// description cost of `i` given earlier contigs is then an OR of rows
/// instead of a fresh hash of their sequence, with exactly the value of
/// `cost::description`.
pub(super) struct Shared {
    windows: Vec<Vec<Vec<u64>>>,
    lens: Vec<usize>,
}

impl Shared {
    pub(super) fn new(all: &[Vec<u8>]) -> Self {
        let reverse: Vec<Vec<u8>> = all.iter().map(|s| rc(s)).collect();
        let both: Vec<HashSet<&[u8]>> = all
            .iter()
            .zip(&reverse)
            .map(|(f, r)| [f, r].iter().flat_map(|s| s.windows(A)).collect())
            .collect();
        let row = |seq: &[u8], j: usize| {
            let mut bits = vec![0u64; seq.len().saturating_sub(A - 1).div_ceil(64)];
            for (i, w) in seq.windows(A).enumerate() {
                bits[i / 64] |= u64::from(both[j].contains(w)) << (i % 64);
            }
            bits
        };
        let windows = all
            .iter()
            .map(|s| (0..all.len()).map(|j| row(s, j)).collect())
            .collect();
        let lens = all.iter().map(Vec::len).collect();
        Shared { windows, lens }
    }

    /// `cost::description(all[i], known, pairs)` for `known` given by index.
    pub(super) fn description(&self, i: usize, known: &[usize], pairs: usize) -> f64 {
        let len = self.lens[i];
        let hit = |w: &usize| {
            known
                .iter()
                .any(|&j| self.windows[i][j][w / 64] >> (w % 64) & 1 == 1)
        };
        let mut covered = vec![false; len];
        for w in (0..len.saturating_sub(A - 1)).filter(hit) {
            covered[w..w + A].iter_mut().for_each(|c| *c = true);
        }
        let novel = covered.iter().filter(|c| !**c).count();
        let stretches = (0..len)
            .filter(|&i| !covered[i] && (i == 0 || covered[i - 1]))
            .count();
        let l = (len.max(2)) as f64;
        novel as f64 * 4f64.ln()
            + (stretches + 2) as f64 * l.ln()
            + 0.5 * (pairs.max(2) as f64).ln()
    }
}
