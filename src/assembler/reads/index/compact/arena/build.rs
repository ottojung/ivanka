use super::{visit_hits, Arena, Hit, Offset};

impl<O: Offset> Arena<O> {
    pub(in super::super) fn build(seqs: &[Vec<u8>]) -> Option<Self> {
        let mut arena = Self::default();
        let mut valid = true;
        visit_hits(seqs, |key, _| {
            if valid {
                let b = arena.buckets.entry(key).or_default();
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
        for b in arena.buckets.values_mut() {
            b.start = O::encode(total)?;
            total = total.checked_add(b.len.value())?;
            b.len = O::default();
        }
        O::encode(total)?;
        arena.hits = vec![Hit::new(0, 0); total];
        visit_hits(seqs, |key, hit| {
            let b = arena.buckets.get_mut(&key).expect("counted key");
            let len = b.len.value();
            arena.hits[b.start.value() + len] = hit;
            b.len = O::encode(len + 1).expect("counted bucket length");
        });
        Some(arena)
    }
}

#[cfg(test)]
mod tests;
