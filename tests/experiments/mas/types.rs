use super::seq::Dedup;

/// Extension thresholds. The defaults reproduce the sealed prototype's
/// original counting: every pair record is one independent witness.
#[derive(Clone, Debug)]
pub(crate) struct Params {
    pub(crate) min_overlap: usize,
    pub(crate) min_cover: usize,
    pub(crate) min_ratio: usize,
    pub(crate) min_pairs: usize,
    pub(crate) max_insert: usize,
    pub(crate) max_step: usize,
    pub(crate) max_total: usize,
    pub(crate) dedup: Dedup,
}

impl Default for Params {
    fn default() -> Self {
        Self {
            min_overlap: 25,
            min_cover: 4,
            min_ratio: 2,
            min_pairs: 3,
            max_insert: 1000,
            max_step: 100,
            max_total: 10_000,
            dedup: Dedup::None,
        }
    }
}

/// Largest witness counts seen at any accepted step of one contig.
#[derive(Clone, Debug)]
pub(crate) struct Record {
    pub(crate) right_added: usize,
    pub(crate) left_added: usize,
    pub(crate) support: usize,
    pub(crate) support_seqs: usize,
    pub(crate) support_anchors: usize,
    pub(crate) cycle_stopped: bool,
}
