use super::{encode, Reads};

/// What a contig swap asks of the reads: the indexed hits of one 31-mer
/// window, each as (read, start of that window in the read), and a read's
/// bases. Each read and its reverse complement are indexed separately, so a
/// window finds the reads of either strand in the window's orientation.
pub(crate) trait ReadHits {
    fn hits(&self, word: &[u8]) -> Vec<(u32, u16)>;
    fn read(&self, id: u32) -> &[u8];
}

impl ReadHits for Reads {
    fn hits(&self, word: &[u8]) -> Vec<(u32, u16)> {
        encode(word)
            .and_then(|key| self.index.get(&key))
            .map_or_else(Vec::new, |hits| {
                hits.map(|hit| (hit.read, hit.pos)).collect()
            })
    }

    fn read(&self, id: u32) -> &[u8] {
        &self.seqs[id as usize]
    }
}

/// No reads at all: selection without read evidence never swaps.
#[cfg(test)]
impl ReadHits for () {
    fn hits(&self, _: &[u8]) -> Vec<(u32, u16)> {
        Vec::new()
    }

    fn read(&self, _: u32) -> &[u8] {
        &[]
    }
}
