use super::{visit_hits, Hit};
use std::collections::HashMap;
mod build;
mod offset;
use offset::Offset;

#[derive(Default)]
pub(super) struct Bucket<O> {
    pub(super) start: O,
    pub(super) len: O,
}

#[derive(Default)]
pub(crate) struct Arena<O> {
    pub(super) buckets: HashMap<u64, Bucket<O>>,
    pub(super) hits: Vec<Hit>,
}

impl<O: Offset> Arena<O> {
    pub(super) fn get(&self, key: &u64) -> Option<&[Hit]> {
        let b = self.buckets.get(key)?;
        Some(&self.hits[b.start.value()..b.start.value() + b.len.value()])
    }

    pub(super) fn len(&self) -> usize {
        self.buckets.len()
    }
}
