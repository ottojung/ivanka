use super::{storage, visit_hits, Layout};
use std::collections::HashMap;
mod build;
mod offset;
use offset::Offset;
use storage::{HitArena, HitIter};

#[derive(Default)]
pub(super) struct Bucket<O> {
    pub(super) start: O,
    pub(super) len: O,
}
#[derive(Default)]
pub(crate) struct Arena<O> {
    pub(super) buckets: HashMap<u64, Bucket<O>>,
    pub(super) hits: HitArena,
}
impl<O: Offset> Arena<O> {
    pub(super) fn get(&self, key: &u64) -> Option<HitIter<'_>> {
        let b = self.buckets.get(key)?;
        Some(self.hits.bucket(b.start.value(), b.len.value()))
    }
    pub(super) fn len(&self) -> usize {
        self.buckets.len()
    }
}

#[cfg(test)]
mod tests;
