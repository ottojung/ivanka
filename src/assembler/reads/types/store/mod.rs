//! Compact immutable oriented reads. No read is split between slabs; exact
//! slices retain original IDs and bytes. The low 16 bits store the already
//! validated read length, and the remaining bits address a fixed-size slab.
const SLAB: usize = 1 << 20;

#[derive(Default)]
pub(crate) struct ReadStore {
    slabs: Vec<Vec<u8>>,
    spans: Vec<u64>,
}

impl ReadStore {
    pub(crate) fn push(&mut self, read: &[u8]) {
        assert!(read.len() <= u16::MAX as usize);
        if self
            .slabs
            .last()
            .is_none_or(|s| s.len() == SLAB || s.len() + read.len() > SLAB)
        {
            self.slabs.push(Vec::with_capacity(SLAB));
        }
        let i = self.slabs.len() - 1;
        let slab = self.slabs.last_mut().expect("allocated slab");
        let offset = i
            .checked_mul(SLAB)
            .and_then(|n| n.checked_add(slab.len()))
            .expect("read arena offset overflow") as u64;
        assert!(offset <= u64::MAX >> 16);
        self.spans.push((offset << 16) | read.len() as u64);
        slab.extend_from_slice(read);
    }

    pub(crate) fn get(&self, i: usize) -> Option<&[u8]> {
        let span = *self.spans.get(i)?;
        let start = (span >> 16) as usize;
        let len = (span & 0xffff) as usize;
        self.slabs
            .get(start / SLAB)?
            .get(start % SLAB..start % SLAB + len)
    }

    pub(crate) fn len(&self) -> usize {
        self.spans.len()
    }
    pub(crate) fn is_empty(&self) -> bool {
        self.spans.is_empty()
    }
}
mod iteration;
#[cfg(test)]
mod tests;
