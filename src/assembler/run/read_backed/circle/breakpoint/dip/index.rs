use super::K;
use std::collections::HashMap;

pub(super) struct Index<'a> {
    pub(super) sequence: &'a [u8],
    pub(super) locations: HashMap<u64, Vec<usize>>,
}

impl<'a> Index<'a> {
    pub(super) fn new(sequence: &'a [u8]) -> Self {
        let mut locations: HashMap<u64, Vec<usize>> = HashMap::new();
        for (position, kmer) in sequence.windows(K).enumerate() {
            if let Some(key) = super::encode(kmer) {
                locations.entry(key).or_default().push(position);
            }
        }
        Self {
            sequence,
            locations,
        }
    }
}
