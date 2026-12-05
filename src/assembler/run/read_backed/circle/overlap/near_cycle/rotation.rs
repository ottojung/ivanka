// Map each rotated k-mer to its first-copy coordinate, not to an
// unrelated alternative in the redundant tail.
pub(super) fn rotate(
    sequence: &[u8],
    depth: &[u32],
    period: usize,
    cut: usize,
    k: usize,
) -> Option<(Vec<u8>, Vec<u32>)> {
    if cut >= period || period < k || depth.len() != sequence.len().checked_sub(k - 1)? {
        return None;
    }
    let core = sequence.get(..period)?;
    let linear = [&core[cut..], &core[..cut]].concat();
    let mut scores = Vec::with_capacity(period - k + 1);
    for i in 0..=period - k {
        let origin = (cut + i) % period;
        if sequence.get(origin..origin + k)? != &linear[i..i + k] {
            return None;
        }
        scores.push(*depth.get(origin)?);
    }
    Some((linear, scores))
}
