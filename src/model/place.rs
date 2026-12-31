use super::anchor::{best, noise, Index, A};
use std::collections::HashMap;

/// Log-likelihood of each sampled pair under each contig it places on, with
/// the span it covers there, and under noise (every base uniform):
/// `(entries of (contig, log-likelihood, start, end), noise)` per pair.
pub(crate) type Table = Vec<(Vec<(usize, f64, usize, usize)>, f64)>;

pub(super) fn table(contigs: &[Vec<u8>], pairs: &[(&[u8], &[u8])]) -> Table {
    let mut index: Index = HashMap::new();
    for (c, seq) in contigs.iter().enumerate() {
        for i in 0..seq.len().saturating_sub(A - 1) {
            index.entry(&seq[i..i + A]).or_default().push((c, i));
        }
    }
    pairs
        .iter()
        .map(|(r1, r2)| {
            let noise = noise(r1) + noise(r2);
            let (q1, q2) = (super::cost::rc(r1), super::cost::rc(r2));
            let mut entries = Vec::new();
            for (c, seq) in contigs.iter().enumerate() {
                let fwd = [best(&index, c, seq, r1), best(&index, c, seq, &q2)];
                let rev = [best(&index, c, seq, r2), best(&index, c, seq, &q1)];
                // Each mate's placement pays for its start on the contig; a
                // pair pays that once (its mate lies an insert away), as it
                // pays its mixture weight once.
                let once = (seq.len().max(1) as f64).ln();
                let (f, r) = (fwd[0].0 + fwd[1].0 + once, rev[0].0 + rev[1].0 + once);
                let lp = super::em::log_add(f, r) - 2f64.ln();
                let starts = if f >= r { fwd } else { rev }.map(|(_, at)| at);
                let lo = starts.iter().flatten().min().copied();
                let hi = starts
                    .iter()
                    .flatten()
                    .max()
                    .map(|&s| (s + r1.len().max(r2.len())).min(seq.len()));
                if let (true, Some(lo), Some(hi)) = (lp > noise, lo, hi) {
                    entries.push((c, lp, lo, hi));
                }
            }
            (entries, noise)
        })
        .collect()
}
