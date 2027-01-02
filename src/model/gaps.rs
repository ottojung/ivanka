use super::place::Table;

/// Log-probability, under the fitted model, of the stretches of each contig
/// that no read pair it explains covers: a contig that the reads produce
/// at rate `n / length` leaves a gap of `g` bases with probability about
/// `exp(-g * n / length)`.
pub(super) fn gaps(all: &[Vec<u8>], table: &Table, set: &[usize], owner: &[Option<usize>]) -> f64 {
    let mut covered: Vec<Vec<bool>> = set.iter().map(|&c| vec![false; all[c].len()]).collect();
    let mut counts = vec![0usize; set.len()];
    for ((entries, _), slot) in table.iter().zip(owner) {
        let Some(slot) = *slot else { continue };
        counts[slot] += 1;
        for &(c, _, lo, hi) in entries.iter().filter(|e| e.0 == set[slot]) {
            covered[slot][lo..hi].iter_mut().for_each(|b| *b = true);
            let _ = c;
        }
    }
    let mut total = 0.0;
    for (slot, bases) in covered.iter().enumerate() {
        let gap = bases.iter().filter(|b| !**b).count() as f64;
        total -= gap * counts[slot] as f64 / bases.len().max(1) as f64;
    }
    total
}
