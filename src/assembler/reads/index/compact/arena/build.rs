use super::{visit_hits, Arena, HitArena, Layout, Offset};

impl<O: Offset> Arena<O> {
    pub(in super::super) fn build(seqs: &[Vec<u8>], layout: Layout) -> Option<Self> {
        let mut a = Self::default();
        let mut valid = true;
        visit_hits(seqs, |key, _| {
            if valid {
                let b = a.buckets.entry(key).or_default();
                match b.len.value().checked_add(1).and_then(O::encode) {
                    Some(n) => b.len = n,
                    None => valid = false,
                }
            }
        });
        if !valid {
            return None;
        }
        let mut total = 0usize;
        for b in a.buckets.values_mut() {
            // A compact singleton needs no arena slot: its offset field will
            // hold the packed hit directly. MAX cannot be the start of a
            // nonempty allocated range when total fits in O.
            if matches!(layout, Layout::Compact(_)) && b.len.value() == 1 {
                b.start = O::encode(O::MAX)?;
            } else {
                b.start = O::encode(total)?;
                total = total.checked_add(b.len.value())?;
            }
            b.len = O::default();
        }
        O::encode(total)?;
        a.hits = HitArena::new(total, layout);
        // Same original traversal as the prior arena. No hash iteration
        // order ever affects the order within one bucket.
        visit_hits(seqs, |key, hit| {
            let b = a.buckets.get_mut(&key).expect("counted key");
            let len = b.len.value();
            if b.start.value() == O::MAX && len == 0 {
                match a.hits.inline_word(hit).and_then(O::encode) {
                    Some(word) => b.start = word,
                    None => valid = false,
                }
            } else {
                a.hits.set(b.start.value() + len, hit);
                b.len = O::encode(len + 1).expect("counted bucket length");
            }
        });
        valid.then_some(a)
    }
}
