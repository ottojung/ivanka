use super::{Bucket, Hit, ReadIndex};

impl ReadIndex {
    pub(in crate::assembler::reads) fn iter(&self) -> impl Iterator<Item = (u64, &[Hit])> {
        self.buckets
            .keys()
            .map(|key| (*key, self.get(key).unwrap()))
    }
}

impl FromIterator<(u64, Vec<Hit>)> for ReadIndex {
    fn from_iter<T: IntoIterator<Item = (u64, Vec<Hit>)>>(iter: T) -> Self {
        let mut index = Self::default();
        for (key, hits) in iter {
            let start = index.hits.len();
            let len = hits.len();
            index.hits.extend(hits);
            assert!(index.buckets.insert(key, Bucket { start, len }).is_none());
        }
        index
    }
}

#[test]
fn packed_hit_retains_full_id_and_position_ranges() {
    assert_eq!(std::mem::size_of::<Hit>(), 6);
    let hits = [
        Hit { read: 0, pos: 0 },
        Hit {
            read: u32::MAX,
            pos: u16::MAX,
        },
        Hit {
            read: 0x1234_abcd,
            pos: 0x9abc,
        },
    ];
    let index: ReadIndex = [(17, hits.to_vec())].into_iter().collect();
    let got: Vec<_> = index
        .get(&17)
        .unwrap()
        .iter()
        .map(|h| (h.read, h.pos))
        .collect();
    assert_eq!(got, [(0, 0), (u32::MAX, u16::MAX), (0x1234_abcd, 0x9abc)]);
}
