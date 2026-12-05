use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;
// Store the full u32 read ID and u16 position in six bytes.  Unlike
// repr(packed), the split ID has ordinary aligned fields and cannot
// produce an unaligned reference. No ID or position bits are discarded.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Hit {
    read: [u16; 2],
    pos: u16,
}

impl Hit {
    pub(crate) fn new(read: u32, pos: u16) -> Self {
        Self {
            read: [read as u16, (read >> 16) as u16],
            pos,
        }
    }

    pub(crate) fn read(self) -> u32 {
        u32::from(self.read[0]) | (u32::from(self.read[1]) << 16)
    }

    pub(crate) fn pos(self) -> u16 {
        self.pos
    }
}

pub(crate) type ReadOverhangs = (Vec<Vec<u8>>, Vec<u32>);
pub(crate) type OverhangCache = RefCell<HashMap<Vec<u8>, Rc<ReadOverhangs>>>;

pub(crate) struct Reads {
    // Each read and its reverse complement have different index IDs.
    pub(crate) seqs: Vec<Vec<u8>>,
    pub(crate) index: super::index::ReadIndex,
    pub(crate) seed_counts: HashMap<u64, u32>,
    pub(crate) max_read_len: usize,
    pub(crate) overlength_rejections: Cell<usize>,
    pub(crate) overhang_cache: OverhangCache,
}

#[cfg(test)]
mod tests {
    use super::Hit;

    #[test]
    fn compact_hit_preserves_full_width() {
        assert_eq!(std::mem::size_of::<Hit>(), 6);
        for id in [0, 1, 65535, 65536, 1 << 31, u32::MAX] {
            for pos in [0, 1, 255, 256, u16::MAX] {
                let hit = Hit::new(id, pos);
                assert_eq!((hit.read(), hit.pos()), (id, pos));
            }
        }
    }
}
