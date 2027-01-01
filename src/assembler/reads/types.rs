use super::dna::FastMap;
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;
#[derive(Clone, Copy, Debug)]
pub(crate) struct Hit {
    pub(crate) read: u32,
    pub(crate) pos: u16,
}

/// A nonempty suffix of an original oriented read, already exact-matched.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct Overhang {
    pub(crate) read: u32,
    pub(crate) start: u16,
}
pub(crate) type ReadOverhangs = Vec<Overhang>;
pub(crate) type OverhangCache = RefCell<HashMap<Vec<u8>, Rc<ReadOverhangs>>>;

/// Sampled seed k-mer counts and the occurrences a seed needs.
pub(crate) struct SeedCounts {
    pub(crate) counts: FastMap<u64, u32>,
    pub(crate) floor: u32,
    /// Sampled count of the k-mer at the 90th percentile of those kept: a
    /// depth proxy, about 1.2 times the depth of a 30-fold sample.
    pub(crate) typical: u32,
}

/// A seed k-mer normally needs this many sampled occurrences.
pub(crate) const SOLID: u32 = 15;

/// Below this typical count (about 130-fold) a sample is shallow.
pub(crate) const SHALLOW: u32 = 45;

impl SeedCounts {
    /// A whole sample too thin for any SOLID k-mer, whose floor was lowered.
    pub(crate) fn thin(&self) -> bool {
        self.floor < SOLID
    }

    /// A sample whose typical seed k-mer is sampled fewer than three times
    /// SOLID. Its depth survives the release of the counts after extension.
    pub(crate) fn shallow(&self) -> bool {
        self.typical > 0 && self.typical < SHALLOW
    }
}

impl Default for SeedCounts {
    fn default() -> Self {
        Self {
            counts: FastMap::default(),
            floor: SOLID,
            typical: 0,
        }
    }
}

pub(crate) struct Reads {
    // Each read and its reverse complement have different index IDs.
    pub(crate) seqs: Vec<Vec<u8>>,
    pub(crate) index: super::index::ReadIndex,
    pub(crate) seed_counts: SeedCounts,
    pub(crate) max_read_len: usize,
    pub(crate) overlength_rejections: Cell<usize>,
    pub(crate) overhang_cache: OverhangCache,
}
