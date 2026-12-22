use super::emit::{emit, noise};
use std::collections::HashMap;

/// Anchor length for placing reads.
const A: usize = 21;

/// Log-likelihood of each sampled pair under each contig it places on, and
/// under noise (every base uniform): `(entries, noise)` per pair.
pub(crate) type Table = Vec<(Vec<(usize, f64)>, f64)>;

pub(super) fn table(contigs: &[Vec<u8>], pairs: &[(&[u8], &[u8])]) -> Table {
    let mut index: HashMap<&[u8], Vec<(usize, usize)>> = HashMap::new();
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
                let fwd = best(&index, c, seq, r1) + best(&index, c, seq, &q2);
                let rev = best(&index, c, seq, r2) + best(&index, c, seq, &q1);
                let lp = super::em::log_add(fwd, rev) - 2f64.ln();
                if lp > noise {
                    entries.push((c, lp));
                }
            }
            (entries, noise)
        })
        .collect()
}

/// Best ungapped placement of `read` on contig `c` (forward strand), with
/// bases off the contig end emitted as noise; noise when it does not anchor.
fn best(index: &HashMap<&[u8], Vec<(usize, usize)>>, c: usize, seq: &[u8], read: &[u8]) -> f64 {
    let mut best = noise(read) - (seq.len() as f64).ln();
    for i in (0..read.len().saturating_sub(A - 1)).step_by(A) {
        for &(hit, pos) in index.get(&read[i..i + A]).map(Vec::as_slice).unwrap_or(&[]) {
            if hit == c && pos >= i {
                best = best.max(emit(seq, read, pos - i) - (seq.len() as f64).ln());
            }
        }
    }
    best
}
