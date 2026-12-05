use super::{Arena, Hit, ReadIndex};

impl ReadIndex {
    pub(in crate::assembler::reads) fn iter(&self) -> impl Iterator<Item = (u64, &[Hit])> {
        let keys: Vec<u64> = match self {
            Self::Narrow(a) => a.buckets.keys().copied().collect(),
            Self::Wide(a) => a.buckets.keys().copied().collect(),
        };
        keys.into_iter().map(|k| (k, self.get(&k).unwrap()))
    }
}

impl FromIterator<(u64, Vec<Hit>)> for ReadIndex {
    fn from_iter<T: IntoIterator<Item = (u64, Vec<Hit>)>>(iter: T) -> Self {
        let mut a = Arena::<u32>::default();
        for (key, hits) in iter {
            let start = u32::try_from(a.hits.len()).unwrap();
            let len = u32::try_from(hits.len()).unwrap();
            a.hits.extend(hits);
            let std::collections::hash_map::Entry::Vacant(entry) = a.buckets.entry(key) else {
                panic!("duplicate test bucket");
            };
            let b = entry.insert(Default::default());
            b.start = start;
            b.len = len;
        }
        Self::Narrow(a)
    }
}
