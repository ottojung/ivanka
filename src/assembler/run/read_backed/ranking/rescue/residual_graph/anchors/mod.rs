use std::collections::HashMap;
mod bounds;
mod chain;

pub(super) fn unique(p: &[u8]) -> HashMap<&[u8], usize> {
    let mut words = HashMap::new();
    for (i, w) in p.windows(15).enumerate() {
        if w.iter().all(|b| matches!(b, b'A' | b'C' | b'G' | b'T')) {
            words.entry(w).and_modify(|v| *v = usize::MAX).or_insert(i);
        }
    }
    words.retain(|_, v| *v != usize::MAX);
    words
}

/// A bounded-gap collinear chain on the de novo scaffold, not a reference
/// alignment. Return only a contiguous interval of the observed graph walk.
/// Anchors place `q` on `p`; the crop may run on to `extent`, the length of
/// the scaffold that `p` begins.
pub(super) fn crop(
    q: &[u8],
    p: &[u8],
    extent: usize,
    words: &HashMap<&[u8], usize>,
) -> Option<Vec<u8>> {
    let points: Vec<_> = q
        .windows(15)
        .enumerate()
        .step_by(5)
        .filter_map(|(i, w)| words.get(w).map(|&j| (i, j)))
        .collect();
    let path = chain::longest(&points)?;
    let (lo, hi) = bounds::interval(&path, p.len(), extent, q.len())?;
    Some(q[lo..hi].to_vec())
}

#[cfg(test)]
mod tests;
