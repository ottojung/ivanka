use super::code_hash::CodeMap;
use super::Index;

/// Combined unique-k-mer index over a group of contigs. `heads` maps a k-mer
/// to a slice of `flat`, whose entries pack `(contig index, position)`.
pub(super) struct Combined {
    heads: CodeMap<u64, u64>,
    flat: Vec<u32>,
}

impl Combined {
    pub(super) fn new(seqs: &[&[u8]]) -> Self {
        let mut entries: Vec<(u64, u32)> = Vec::new();
        for (sid, seq) in seqs.iter().enumerate() {
            // GROUP_KMERS bounds a contig below 2^24, so the position fits.
            for (&k, &pos) in Index::new(seq).pos.iter() {
                entries.push((k, ((sid as u32) << 24) | pos));
            }
        }
        entries.sort_unstable();
        let mut heads = CodeMap::default();
        let mut flat = Vec::with_capacity(entries.len());
        let mut start = 0;
        while start < entries.len() {
            let k = entries[start].0;
            let mut end = start;
            while end < entries.len() && entries[end].0 == k {
                flat.push(entries[end].1);
                end += 1;
            }
            // The run length is at most the contig count, far below 2^16;
            // the start uses the high bits and may exceed 2^16.
            heads.insert(k, ((start as u64) << 16) | (end - start) as u64);
            start = end;
        }
        Self { heads, flat }
    }

    /// Every `(contig, position)` occurrence of one k-mer.
    #[inline]
    pub(super) fn get(&self, k: u64) -> &[u32] {
        let Some(&head) = self.heads.get(&k) else {
            return &[];
        };
        let start = (head >> 16) as usize;
        &self.flat[start..start + (head & 0xffff) as usize]
    }
}
