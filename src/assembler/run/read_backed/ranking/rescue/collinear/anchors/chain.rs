// Maximum increasing chain of unique exact anchors, with deterministic ties.
pub(super) fn longest(points: &[(usize, usize)]) -> Vec<(usize, usize)> {
    let mut tails: Vec<(usize, usize)> = Vec::new();
    let mut prev = Vec::with_capacity(points.len());
    for (i, &(_, y)) in points.iter().enumerate() {
        let p = tails.partition_point(|&(v, _)| v < y);
        prev.push(if p == 0 { None } else { Some(tails[p - 1].1) });
        if p == tails.len() {
            tails.push((y, i));
        } else {
            tails[p] = (y, i);
        }
    }
    let mut out = Vec::new();
    let mut i = tails.last().map(|&(_, i)| i);
    while let Some(j) = i {
        out.push(points[j]);
        i = prev[j];
    }
    out.reverse();
    out
}
