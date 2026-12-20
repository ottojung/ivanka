use super::{visit_hits, FastMap, Hit, K};
mod arena;
mod storage;
use arena::Arena;
pub(crate) use storage::HitIter;
use storage::Layout;

pub(crate) enum ReadIndex {
    Narrow(Arena<u32>),
    Wide(Arena<usize>),
}

impl Default for ReadIndex {
    fn default() -> Self {
        Self::Narrow(Arena::default())
    }
}

impl ReadIndex {
    pub(crate) fn get(&self, key: &u64) -> Option<HitIter<'_>> {
        match self {
            Self::Narrow(a) => a.get(key),
            Self::Wide(a) => a.get(key),
        }
    }

    pub(crate) fn len(&self) -> usize {
        match self {
            Self::Narrow(a) => a.len(),
            Self::Wide(a) => a.len(),
        }
    }
}

pub(in crate::assembler::reads) fn build_index(seqs: &[Vec<u8>]) -> ReadIndex {
    let layout = Layout::for_reads(seqs, K);
    if let Some(a) = Arena::<u32>::build(seqs, layout) {
        ReadIndex::Narrow(a)
    } else {
        ReadIndex::Wide(Arena::<usize>::build(seqs, layout).expect("read index size overflow"))
    }
}

#[cfg(test)]
mod tests;
