use super::{next_anchor, repeats, CycleTracker, FastMap, CYCLE_MATCH};

impl CycleTracker {
    /// Equivalent to a full rescan after `n` bases were prepended. Positions
    /// in the old body were already compared with their earliest occurrence
    /// and found no repeat; only an anchor that now also occurs in the new
    /// prefix has an earlier occurrence there, so only those are compared again.
    pub(super) fn prepend(
        &mut self,
        seq: &[u8],
        k: usize,
        encode: fn(&[u8]) -> Option<u64>,
        n: usize,
    ) -> Option<usize> {
        let old_end = n + self.scanned;
        self.shift += n as i64;
        // 1. The prefix itself, in scan order, before any old position.
        let mut prefix: Vec<(u64, usize)> = Vec::new();
        let mut earliest: FastMap<u64, usize> = FastMap::default();
        let mut previous = None;
        for i in 0..n.min(seq.len() - CYCLE_MATCH + 1) {
            previous = next_anchor(seq, i, k, previous, encode);
            let Some(anchor) = previous else { continue };
            if let Some(&j) = earliest.get(&anchor) {
                if repeats(seq, j, i, k, encode) {
                    return Some(i + CYCLE_MATCH);
                }
            } else {
                earliest.insert(anchor, i);
            }
            prefix.push((anchor, i));
        }
        // 2. Old positions whose earliest occurrence moved into the prefix.
        let hit = earliest
            .iter()
            .flat_map(|(anchor, &j)| {
                let old = self.seen.get(anchor).map(Vec::as_slice).unwrap_or(&[]);
                old.iter()
                    .map(|&p| (p + self.shift) as usize)
                    .filter(move |&p| repeats(seq, j, p, k, encode))
                    .take(1)
            })
            .min();
        if let Some(p) = hit {
            return Some(p + CYCLE_MATCH);
        }
        // 3. Record the prefix ahead of the old positions, then continue right.
        for (anchor, i) in prefix.into_iter().rev() {
            self.seen
                .entry(anchor)
                .or_default()
                .insert(0, i as i64 - self.shift);
        }
        self.scan_from(seq, k, encode, old_end)
    }
}
