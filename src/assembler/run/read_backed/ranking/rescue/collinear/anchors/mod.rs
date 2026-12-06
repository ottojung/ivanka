use super::rc;
use std::collections::HashMap;
mod chain;
mod coverage;

const K: usize = 15;

fn unique(seq: &[u8]) -> HashMap<&[u8], usize> {
    let mut out = HashMap::new();
    for (i, word) in seq.windows(K).enumerate() {
        if word.iter().all(|b| matches!(b, b'A' | b'C' | b'G' | b'T')) {
            out.entry(word).and_modify(|p| *p = usize::MAX).or_insert(i);
        }
    }
    out.retain(|_, v| *v != usize::MAX);
    out
}

fn oriented(a: &HashMap<&[u8], usize>, b: &[u8], la: usize) -> (usize, (usize, usize)) {
    let m = unique(b);
    let mut points: Vec<_> = a
        .iter()
        .filter_map(|(w, &i)| m.get(w).map(|&j| (i, j)))
        .collect();
    points.sort_unstable();
    let chosen = chain::longest(&points);
    (chosen.len(), coverage::measure(&chosen, la, b.len()))
}

pub(super) fn describe(a: &[u8], b: &[u8]) -> (usize, usize) {
    let m = unique(a);
    let forward = oriented(&m, b, a.len());
    let reverse = oriented(&m, &rc(b), a.len());
    if forward.0 >= reverse.0 {
        forward.1
    } else {
        reverse.1
    }
}

pub(super) fn related(a: &[u8], b: &[u8]) -> bool {
    let (span, windows) = describe(a, b);
    span >= 9000 && windows >= 9
}

#[cfg(test)]
mod tests;
