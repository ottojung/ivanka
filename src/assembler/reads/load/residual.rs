use super::{build_index, seed_counts, Reads};

impl Reads {
    /// Rebuild index and seed counts for an in-memory residual read set.
    /// Only the opt-in residual-extension prototype constructs reads this way.
    pub(crate) fn from_indexed_seqs(seqs: Vec<Vec<u8>>) -> Self {
        let seed_counts = seed_counts::collect(&seqs, false);
        let max_read_len = seqs.iter().map(Vec::len).max().unwrap_or(0);
        let index = build_index(&seqs);
        Self {
            seqs,
            index,
            seed_counts,
            max_read_len,
            overhang_cache: Default::default(),
            overlength_rejections: Default::default(),
        }
    }
}
