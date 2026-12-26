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
pub(super) fn crop(q: &[u8], p: &[u8], words: &HashMap<&[u8], usize>) -> Option<Vec<u8>> {
    let points: Vec<_> = q
        .windows(15)
        .enumerate()
        .step_by(5)
        .filter_map(|(i, w)| words.get(w).map(|&j| (i, j)))
        .collect();
    let path = chain::longest(&points)?; let (f, l) = (path[0], path[path.len()-1]); eprintln!("IVANKA_RG crop points={} chain={} q={}..{} of {} p={}..{} of {}", points.len(), path.len(), f.0, l.0, q.len(), f.1, l.1, p.len());
    let (lo, hi) = bounds::interval(&path, p.len(), q.len())?;
    Some(q[lo..hi].to_vec())
}

#[cfg(test)]
mod tests;
