use super::{storage::HitArena, Arena, Hit, HitIter, Layout, ReadIndex};

impl ReadIndex {
    pub(in crate::assembler::reads) fn iter(&self) -> impl Iterator<Item = (u64, HitIter<'_>)> {
        let keys: Vec<u64> = match self {
            Self::Narrow(a) => a.buckets.keys().copied().collect(),
            Self::Wide(a) => a.buckets.keys().copied().collect(),
        };
        keys.into_iter().map(|k| (k, self.get(&k).unwrap()))
    }
}
impl FromIterator<(u64, Vec<Hit>)> for ReadIndex {
    fn from_iter<T: IntoIterator<Item = (u64, Vec<Hit>)>>(iter: T) -> Self {
        let rows: Vec<_> = iter.into_iter().collect();
        let total = rows.iter().map(|(_, h)| h.len()).sum();
        let mut a = Arena::<usize>::default();
        a.hits = HitArena::new(total, Layout::Wide);
        let mut start = 0;
        for (k, hits) in rows {
            let len = hits.len();
            let std::collections::hash_map::Entry::Vacant(e) = a.buckets.entry(k) else {
                panic!("duplicate test bucket");
            };
            let b = e.insert(Default::default());
            b.start = start;
            b.len = len;
            for hit in hits {
                a.hits.set(start, hit);
                start += 1;
            }
        }
        Self::Wide(a)
    }
}
