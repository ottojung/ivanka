use super::{Overhang, Reads};

impl Reads {
    // Descriptors are produced only by exact matches against immutable reads.
    pub(crate) fn overhang_view(&self, hits: &[Overhang]) -> (Vec<&[u8]>, Vec<u32>) {
        hits.iter()
            .map(|h| (&self.seqs[h.read as usize][h.start as usize..], h.read / 2))
            .unzip()
    }

    pub(crate) fn overhangs_with_ids(&self, contig: &[u8]) -> (Vec<Vec<u8>>, Vec<u32>) {
        let hits = self.overhang_hits(contig);
        let (suffixes, ids) = self.overhang_view(&hits);
        (suffixes.into_iter().map(<[u8]>::to_vec).collect(), ids)
    }
}
