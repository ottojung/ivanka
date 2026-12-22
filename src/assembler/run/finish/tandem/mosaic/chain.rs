use super::anchor::Anchor;
use super::K;

/// A collinear run of exact matches in one orientation, with half-open
/// coordinates on both sequences.
#[derive(Clone, Copy)]
pub(super) struct Chain {
    pub(super) reverse: bool,
    pub(super) a0: usize,
    pub(super) a1: usize,
    pub(super) b0: usize,
    pub(super) b1: usize,
}

/// One indel can shift the diagonal, so a step may move back a little as
/// long as the chain as a whole stays monotone.
const GAP: usize = 1_000;
/// A homologous block advances both coordinates; only an indel may shift
/// the diagonal, so a large jump in the reference is a different block.
const DRIFT: usize = 100;
const MIN_ANCHORS: usize = 8;
const MIN_SPAN: usize = 200;

pub(super) fn best(anchors: &mut [Anchor], reverse: bool) -> Option<Chain> {
    anchors.sort_unstable();
    let mut best: Option<Chain> = None;
    let mut start = 0;
    let mut last = 0;
    for end in 1..=anchors.len() {
        let joins = end < anchors.len()
            && anchors[end].i - anchors[last].i <= GAP
            && anchors[end].j.abs_diff(anchors[last].j) <= DRIFT
            && anchors[end].j > anchors[start].j;
        if joins {
            last = end;
            continue;
        }
        let (first, final_) = (anchors[start], anchors[last]);
        let span = final_.i - first.i;
        if end - start >= MIN_ANCHORS
            && span >= MIN_SPAN
            && best.is_none_or(|chain| span > chain.a1 - chain.a0)
        {
            best = Some(Chain {
                reverse,
                a0: first.i,
                a1: final_.i + K,
                b0: first.j,
                b1: final_.j + K,
            });
        }
        start = end;
        last = end;
    }
    best
}
