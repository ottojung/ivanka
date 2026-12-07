use super::{choose, rc};

type View = (Vec<u8>, Vec<(usize, usize)>);

/// Oriented candidate view with every contained old span; prefer the
/// orientation that contains the most old bases.
pub(super) fn contained(contigs: &[Vec<u8>], seq: &[u8]) -> Option<View> {
    let mut best: Option<View> = None;
    for oriented in [seq.to_vec(), rc(seq)] {
        let spans = contigs
            .iter()
            .filter_map(|old| choose::position(old, &oriented).map(|at| (at, at + old.len())))
            .collect::<Vec<_>>();
        let cover = covered(&spans);
        if best.as_ref().is_none_or(|(_, b)| cover > covered(b)) {
            best = Some((oriented, spans));
        }
    }
    best.filter(|(_, spans)| !spans.is_empty())
}

fn covered(spans: &[(usize, usize)]) -> usize {
    spans.iter().map(|&(a, b)| b - a).sum()
}

/// Boundaries where a contiguous old span meets the rest of the candidate.
pub(super) fn junctions(spans: &[(usize, usize)], len: usize) -> Vec<usize> {
    let mut spans = spans.to_vec();
    spans.sort_unstable();
    let mut out = Vec::new();
    let mut end = 0;
    for (a, b) in spans {
        if a > end {
            out.extend([end, a]);
        }
        end = end.max(b);
    }
    out.push(end);
    out.retain(|&j| j > 0 && j < len);
    out.dedup();
    out
}
