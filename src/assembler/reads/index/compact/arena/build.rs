use super::{visit_hits, Arena, HitArena, Layout, Offset};

impl<O: Offset> Arena<O> {
    pub(in super::super) fn build(seqs: &[Vec<u8>], layout: Layout) -> Option<Self> {
        let mut a = Self::default();
        let mut valid = true;
        // One traversal records each hit with the dense bucket id it counted
        // into, so the fill below is an array update instead of a second read
        // scan and hash lookup. Ids are assigned on first sight of a key.
        let mut buffered: Vec<(usize, super::Hit)> = Vec::new();
        visit_hits(seqs, |key, hit| {
            if valid {
                let next = a.buckets.len();
                let b = a.buckets.entry(key).or_insert_with(|| super::Bucket {
                    id: next,
                    ..Default::default()
                });
                match b.len.value().checked_add(1).and_then(O::encode) {
                    Some(n) => {
                        b.len = n;
                        buffered.push((b.id, hit));
                    }
                    None => valid = false,
                }
            }
        });
        if !valid {
            return None;
        }
        let mut total = 0usize;
        let mut cursor = vec![0usize; a.buckets.len()];
        for b in a.buckets.values_mut() {
            b.start = O::encode(total)?;
            total = total.checked_add(b.len.value())?;
            cursor[b.id] = b.start.value();
            b.len = O::default();
        }
        O::encode(total)?;
        a.hits = HitArena::new(total, layout);
        // The buffer preserves traversal order per bucket, and no hash
        // iteration order affects the order within one bucket.
        for (id, hit) in buffered {
            a.hits.set(cursor[id], hit);
            cursor[id] += 1;
        }
        for b in a.buckets.values_mut() {
            b.len = O::encode(cursor[b.id] - b.start.value()).expect("counted bucket length");
        }
        Some(a)
    }
}
