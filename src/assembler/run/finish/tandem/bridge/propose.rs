/// One observed bridge: after `left` come `gap` bases, then `right` (or its
/// reverse complement).
#[derive(Clone, Debug, PartialEq, Eq)]
pub(super) struct Proposal {
    pub(super) left: usize,
    pub(super) right: usize,
    pub(super) flipped: bool,
    pub(super) gap: Vec<u8>,
    pub(super) support: usize,
}

/// Rank by support, then by the shorter observed gap, then deterministically
/// by contig order and orientation.
pub(super) fn rank(mut proposals: Vec<Proposal>) -> Vec<Proposal> {
    proposals.sort_by(|a, b| {
        b.support
            .cmp(&a.support)
            .then(a.gap.len().cmp(&b.gap.len()))
            .then(a.left.cmp(&b.left))
            .then(a.right.cmp(&b.right))
            .then(a.flipped.cmp(&b.flipped))
            .then(a.gap.cmp(&b.gap))
    });
    proposals
}
