mod depth;
mod sets;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;
use super::{rolling_canonical_kmers, K};
use depth::ratio;
use sets::{flagged, table, STEP, WINDOW};
pub(super) fn collapsed(seq: &[u8], depth_values: &[u32]) -> bool {
    if seq.len() < 2000 || depth_values.len() + K - 1 < seq.len() {
        return false;
    }
    let windows = table(seq);
    if windows.len() < 10 {
        return false;
    }
    let (mark, pairs) = flagged(&windows);
    let dup = mark.iter().filter(|&&m| m).count();
    if pairs < 2 || dup * 100 < windows.len() * 3 {
        return false;
    }
    let mut rep = Vec::new();
    let mut uniq = Vec::new();
    for (w, &d) in mark.iter().enumerate() {
        let base = w * STEP;
        let end = (base + WINDOW - K + 1).min(depth_values.len());
        for locus in base..end {
            if d {
                rep.push(depth_values[locus]);
            } else {
                uniq.push(depth_values[locus]);
            }
        }
    }
    ratio(&mut rep, &mut uniq).is_some_and(|r| r >= 0.85 && r <= 1.15)
}
