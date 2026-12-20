use super::{next_anchor, repeats, CycleTracker, CYCLE_MATCH};

impl CycleTracker {
    /// The ordinary ascending scan: compare each anchor with its earliest
    /// scanned occurrence, as a full rescan would.
    pub(super) fn scan_from(
        &mut self,
        seq: &[u8],
        k: usize,
        encode: fn(&[u8]) -> Option<u64>,
        from: usize,
    ) -> Option<usize> {
        let mut previous = None;
        for i in from..=seq.len() - CYCLE_MATCH {
            previous = next_anchor(seq, i, k, previous, encode);
            let Some(anchor) = previous else { continue };
            let list = self.seen.entry(anchor).or_default();
            if let Some(&j) = list.first() {
                if repeats(seq, (j + self.shift) as usize, i, k, encode) {
                    return Some(i + CYCLE_MATCH);
                }
            }
            list.push(i as i64 - self.shift);
        }
        self.scanned = seq.len() - CYCLE_MATCH + 1;
        None
    }
}
