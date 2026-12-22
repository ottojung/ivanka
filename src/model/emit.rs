/// Per-base substitution rate of the read model.
const ERROR: f64 = 0.01;

/// Every base uniform.
pub(super) fn noise(read: &[u8]) -> f64 {
    read.len() as f64 * 0.25f64.ln()
}

/// Ungapped emission of `read` from `seq` starting at `start`; bases past
/// the contig end are noise.
pub(super) fn emit(seq: &[u8], read: &[u8], start: usize) -> f64 {
    let (hit, miss) = ((1.0 - ERROR).ln(), (ERROR / 3.0).ln());
    read.iter()
        .enumerate()
        .map(|(j, &b)| match seq.get(start + j) {
            Some(&s) if s == b => hit,
            Some(_) => miss,
            None => 0.25f64.ln(),
        })
        .sum()
}
