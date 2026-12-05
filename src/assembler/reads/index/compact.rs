use super::{visit_hits, Hit};
mod arena;
use arena::Arena;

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
    pub(crate) fn get(&self, key: &u64) -> Option<&[Hit]> {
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
    // Realistic libraries fit narrow offsets. Rebuild with native-width
    // offsets on overflow, retaining the exact old representable range.
    if let Some(a) = Arena::<u32>::build(seqs) {
        ReadIndex::Narrow(a)
    } else {
        ReadIndex::Wide(Arena::<usize>::build(seqs).expect("read index size overflow"))
    }
}

#[cfg(test)]
mod tests;
