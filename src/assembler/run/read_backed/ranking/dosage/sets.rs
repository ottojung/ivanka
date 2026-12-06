use super::rolling_canonical_kmers;
use std::collections::HashSet;
pub(super) const WINDOW: usize = 200;
pub(super) const STEP: usize = 100;
const MIN_SEP: usize = 200;
const CONTAIN: f64 = 0.70;
pub(super) fn table(seq: &[u8]) -> Vec<HashSet<u64>> {
    let mut out = Vec::new();
    let mut start = 0;
    while start + WINDOW <= seq.len() {
        let window = &seq[start..start + WINDOW];
        out.push(rolling_canonical_kmers(window).collect());
        start += STEP;
    }
    out
}
pub(super) fn flagged(table: &[HashSet<u64>]) -> (Vec<bool>, usize) {
    let mut mark = vec![false; table.len()];
    let mut pairs = 0;
    for i in 0..table.len() {
        for j in (i + 1)..table.len() {
            if (j - i) * STEP < MIN_SEP {
                continue;
            }
            let (a, b) = (&table[i], &table[j]);
            let small = a.len().min(b.len()).max(1) as f64;
            let inter = if a.len() < b.len() {
                a.iter().filter(|k| b.contains(k)).count()
            } else {
                b.iter().filter(|k| a.contains(k)).count()
            } as f64;
            if inter / small >= CONTAIN {
                mark[i] = true;
                mark[j] = true;
                pairs += 1;
            }
        }
    }
    (mark, pairs)
}
