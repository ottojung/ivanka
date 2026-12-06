use super::{encode, rc, Graph, HashSet};
const MASK: u64 = (1 << 62) - 1;

fn directional(graph: &Graph, seed: &[u8], target: u32) -> Vec<u8> {
    let Some(mut f) = encode(seed) else {
        return Vec::new();
    };
    let Some(mut r) = encode(&rc(seed)) else {
        return Vec::new();
    };
    let mut out = seed.to_vec();
    let mut seen = HashSet::from([f]);
    let mut previous = target as f64;
    while out.len() < 25000 {
        let mut best = None;
        for b in 0..4u64 {
            let edge = (f << 2) | b;
            let rev = r | ((3 - b) << 62);
            let n = graph.get(&edge.min(rev)).copied().unwrap_or(0);
            if n < 4 || n as u64 * 100 < (target as u64) * 15 || seen.contains(&(edge & MASK)) {
                continue;
            }
            let cost =
                (n as f64 / target as f64).ln().abs() + 0.25 * (n as f64 / previous).ln().abs();
            let key = (cost, std::cmp::Reverse(n), b);
            if best.is_none_or(|old: (f64, std::cmp::Reverse<u32>, u64)| key < old) {
                best = Some(key);
            }
        }
        let Some((_, std::cmp::Reverse(n), b)) = best else {
            break;
        };
        f = ((f << 2) | b) & MASK;
        r = (r >> 2) | ((3 - b) << 60);
        seen.insert(f);
        out.push(b"ACGT"[b as usize]);
        previous = 0.9 * previous + 0.1 * n as f64;
    }
    out
}

pub(in super::super) fn extend(graph: &Graph, seed: &[u8], target: u32) -> Option<Vec<u8>> {
    if target == 0 || seed.len() != 31 {
        return None;
    }
    let right = directional(graph, seed, target);
    let left = directional(graph, &rc(seed), target);
    let mut out = rc(left.get(31..)?);
    out.extend(right);
    (out.len() >= 500 && out.len() <= 25000).then_some(out)
}
