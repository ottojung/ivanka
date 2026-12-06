use super::{encode, Index, K};

impl Index<'_> {
    // With three nonoverlapping perfect seeds, every ungapped placement
    // with at most two substitutions has at least one indexed seed.
    pub(super) fn positions(&self, read: &[u8]) -> Vec<(usize, u8)> {
        let seeds = (read.len() / K).min(3);
        if seeds == 0 {
            return Vec::new();
        }
        let limit = (seeds - 1) as u8;
        let mut loci = Vec::new();
        for offset in (0..seeds).map(|i| i * K) {
            let Some(key) = encode(&read[offset..offset + K]) else {
                continue;
            };
            for &p in self.locations.get(&key).into_iter().flatten() {
                if let Some(start) = p.checked_sub(offset) {
                    if start + read.len() <= self.sequence.len() {
                        loci.push(start);
                    }
                }
            }
        }
        loci.sort_unstable();
        loci.dedup();
        loci.into_iter()
            .filter_map(|p| {
                let n = self.sequence[p..p + read.len()]
                    .iter()
                    .zip(read)
                    .filter(|(a, b)| a != b)
                    .take(limit as usize + 1)
                    .count() as u8;
                (n <= limit).then_some((p, n))
            })
            .collect()
    }
}
