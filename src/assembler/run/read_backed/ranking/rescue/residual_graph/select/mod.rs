use super::{paths::Candidate, span, support};
use std::collections::BTreeMap;
use support::Fit;
mod fit;

pub(super) fn choose(seqs: &[&[u8]], paths: &[Candidate], masks: &[u64]) -> Option<(usize, usize)> {
    let n = seqs.len() - paths.len();
    // Shares are over exactly placed pairs, as in admission.
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let baseline = masks.iter().filter(|&&m| m & 1 != 0).count();
    if baseline == 0 {
        return None;
    }
    let mut hist = BTreeMap::new();
    for &m in masks {
        *hist.entry(m).or_insert(0usize) += 1;
    }
    let hist: Vec<_> = hist.into_iter().collect();
    let mut best = None;
    for (j, path) in paths.iter().enumerate() {
        let b = n + j;
        for a in 0..n {
            if path.scaffolds & (1 << a) == 0 {
                continue;
            }
            let (x, y) = (seqs[a].len(), seqs[b].len());
            if !span::comparable(seqs[a], seqs[b]) { eprintln!("IVANKA_RG incomparable a={a} b={b} {} {}", span::span(seqs[a]), span::span(seqs[b]));
                continue;
            }
            let f = fit::fit(&hist, a, b); eprintln!("IVANKA_RG fit a={a} b={b} placed={placed} baseline={baseline} union={} smaller={} novel={} lost={}", f.union, f.smaller, f.novel, f.lost);
            if !fit::accepted(&f, placed, placed, baseline, a == 0) {
                continue;
            }
            let key = (
                f.union,
                f.smaller,
                std::cmp::Reverse(x + y),
                std::cmp::Reverse(a),
                std::cmp::Reverse(b),
            );
            if best.is_none_or(|old| key > old) {
                best = Some(key);
            }
        }
    }
    best.map(|(_, _, _, std::cmp::Reverse(a), std::cmp::Reverse(b))| (a, b))
}

#[cfg(test)]
mod tests;
