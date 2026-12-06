use super::graph;
use std::collections::HashSet;

/// Sample residual solid-edge depths and spatially distributed anchors.
pub(super) fn select(g: &graph::Graph, base: &[u8], alt: &[u8]) -> Vec<(usize, u32)> {
    let base: HashSet<_> = graph::canonical(base).map(|(_, w)| w).collect();
    let residual: Vec<_> = graph::canonical(alt)
        .filter_map(|(i, w)| {
            if base.contains(&w) {
                return None;
            }
            let n = g.get(&w).copied().unwrap_or(0);
            (n >= 5).then_some((i, n))
        })
        .collect();
    if residual.len() < 20 {
        return Vec::new();
    }
    let mut depths: Vec<_> = residual.iter().map(|&(_, n)| n).collect();
    depths.sort_unstable();
    let mut targets: Vec<_> = (1..4).map(|i| depths[depths.len() * i / 4]).collect();
    targets.dedup();
    let mut out = Vec::new();
    for t in targets {
        let indices: Vec<_> = residual
            .iter()
            .filter(|&&(_, n)| (n as u64) * 4 >= t as u64 * 3 && (n as u64) * 4 <= t as u64 * 5)
            .map(|&(i, _)| i)
            .collect();
        if indices.is_empty() {
            continue;
        }
        for i in 0..8 {
            out.push((indices[i * (indices.len() - 1) / 7], t));
        }
    }
    out.sort_unstable();
    out.dedup();
    out
}
