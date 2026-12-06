// Increasing, bounded-gap anchors avoid jumping over an entire extra cycle.
pub(super) fn longest(points: &[(usize, usize)]) -> Option<Vec<(usize, usize)>> {
    let mut state = Vec::<(usize, Option<usize>, usize)>::new();
    let mut best = None;
    for (i, &(x, y)) in points.iter().enumerate() {
        let mut v = (1, None, i);
        for j in (0..i).rev() {
            let (a, b) = points[j];
            let dx = x - a;
            if dx > 700 {
                break;
            }
            let Some(dy) = y.checked_sub(b) else {
                continue;
            };
            if dy == 0 || dy > 700 || dx.abs_diff(dy) > 60 + dx.min(dy) / 10 {
                continue;
            }
            if state[j].0 + 1 > v.0 {
                v = (state[j].0 + 1, Some(j), state[j].2);
            }
        }
        state.push(v);
        let key = (v.0, y - points[v.2].1, std::cmp::Reverse(i));
        if best.is_none_or(|old| key > old) {
            best = Some(key);
        }
    }
    let mut i = Some(best?.2 .0);
    let mut path = Vec::new();
    while let Some(j) = i {
        path.push(points[j]);
        i = state[j].1;
    }
    path.reverse();
    Some(path)
}
