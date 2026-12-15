use super::{build_index, seed_counts, Reads};

impl Reads {
    /// Rebuild index and seed counts for an in-memory residual read set.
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
            molecules: Vec::new(),
            molecule_umis: Vec::new(),
            overlength_rejections: Default::default(),
        }
    }
}
