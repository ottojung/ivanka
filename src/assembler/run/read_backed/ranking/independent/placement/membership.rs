//! Component membership, not unique position or inferred phase.
use super::{encode, HashMap, Index, K};
mod overlap;

impl Index<'_> {
    fn supports_read(&self, read: &[u8]) -> bool {
        if read.len() < 2 * K {
            return false;
        }
        let last = read.len() - K;
        let mut origins = HashMap::<isize, (usize, usize)>::new();
        for offset in (0..=last).step_by(K).chain(std::iter::once(last)) {
            let Some(key) = encode(&read[offset..offset + K]) else {
                continue;
            };
            for &position in self.locations.get(&key).into_iter().flatten() {
                let start = position as isize - offset as isize;
                let ends = origins.entry(start).or_insert((offset, offset));
                ends.0 = ends.0.min(offset);
                ends.1 = ends.1.max(offset);
            }
        }
        origins
            .into_iter()
            .any(|(start, (lo, hi))| hi - lo >= K && overlap::matches(self.sequence, read, start))
    }

    pub(in super::super) fn member_pair(&self, pair: &[Vec<u8>]) -> bool {
        pair.iter().any(|read| self.supports_read(read))
    }
}

#[cfg(test)]
mod tests;
