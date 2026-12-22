use super::{anchor, chain, index, rc, Chain};

/// Best collinear exact-match chain between one contig pair, tried on both
/// orientations of the second contig.
pub(super) fn best(contig: &[u8], other: &[u8]) -> Option<Chain> {
    let mut best: Option<Chain> = None;
    for reverse in [false, true] {
        let reference = if reverse { rc(other) } else { other.to_vec() };
        let positions = index::build(&reference);
        let mut anchors = Vec::new();
        if anchor::collect(contig, &positions, &mut anchors).is_none() {
            continue;
        }
        let Some(found) = chain::best(&mut anchors, reverse) else {
            continue;
        };
        if best.is_none_or(|old| found.a1 - found.a0 > old.a1 - old.a0) {
            best = Some(found);
        }
    }
    best
}
