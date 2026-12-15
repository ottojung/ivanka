mod support;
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

pub(crate) struct Reads {
    // Each read and its reverse complement have different index IDs.
    pub(crate) seqs: Vec<Vec<u8>>,
    pub(crate) index: super::index::ReadIndex,
    pub(crate) seed_counts: HashMap<u64, u32>,
    pub(crate) max_read_len: usize,
    pub(crate) overlength_rejections: Cell<usize>,
    pub(crate) overhang_cache: OverhangCache,
    // Dense original-molecule id per loaded pair; empty when any pair lacked
    // one agreeing UB:Z token on both mates.
    #[cfg_attr(not(feature = "umi-molecule-experiment"), allow(dead_code))]
    pub(crate) molecules: Vec<u32>,
    // Representative UB:Z token per dense molecule id, indexed by that id.
    #[cfg_attr(
        not(feature = "umi-extension-umi-collapse-experiment"),
        allow(dead_code)
    )]
    pub(crate) molecule_umis: Vec<String>,
}
