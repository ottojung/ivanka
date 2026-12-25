#[cfg(test)]
use std::collections::HashSet;

/// Shared-sequence anchor for the description cost.
#[cfg(test)]
const A: usize = 21;

pub(super) fn rc(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => *other,
        })
        .collect()
}

/// Nats to describe `seq` given contigs already described: two bits per
/// base no shared anchor covers, a position for each novel stretch and for
/// each end, and a weight.
#[cfg(test)]
pub(super) fn description(seq: &[u8], known: &[&[u8]], pairs: usize) -> f64 {
    let mut shared: HashSet<&[u8]> = HashSet::new();
    let reverse: Vec<Vec<u8>> = known.iter().map(|s| rc(s)).collect();
    for s in known
        .iter()
        .copied()
        .chain(reverse.iter().map(Vec::as_slice))
    {
        shared.extend((0..s.len().saturating_sub(A - 1)).map(|i| &s[i..i + A]));
    }
    let mut covered = vec![false; seq.len()];
    for i in 0..seq.len().saturating_sub(A - 1) {
        if shared.contains(&seq[i..i + A]) {
            covered[i..i + A].iter_mut().for_each(|c| *c = true);
        }
    }
    let novel = covered.iter().filter(|c| !**c).count();
    let stretches = (0..seq.len())
        .filter(|&i| !covered[i] && (i == 0 || covered[i - 1]))
        .count();
    let len = (seq.len().max(2)) as f64;
    novel as f64 * 4f64.ln() + (stretches + 2) as f64 * len.ln() + 0.5 * (pairs.max(2) as f64).ln()
}
