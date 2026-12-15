pub(super) fn find(parent: &mut [usize], mut index: usize) -> usize {
    while parent[index] != index {
        parent[index] = parent[parent[index]];
        index = parent[index];
    }
    index
}

pub(super) fn union(parent: &mut [usize], left: usize, right: usize) {
    let (a, b) = (find(parent, left), find(parent, right));
    if a != b {
        let (keep, drop) = (a.min(b), a.max(b));
        parent[drop] = keep;
    }
}

pub(super) fn hamming(left: &str, right: &str) -> usize {
    if left.len() != right.len() {
        return usize::MAX;
    }
    left.bytes()
        .zip(right.bytes())
        .filter(|(a, b)| a != b)
        .count()
}
